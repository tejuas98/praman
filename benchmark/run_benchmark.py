#!/usr/bin/env python3
"""Run Praman's committed adversarial benchmark.

The benchmark is deliberately small, labeled and reproducible. It measures the
deterministic mechanism (extraction, lookup, support triage, receipt integrity)
against hand-written fixtures. It does not claim general legal accuracy.

Usage::

    python benchmark/run_benchmark.py

Writes benchmark/results.json and benchmark/RESULTS.md, and exits non-zero if a
threshold in benchmark/thresholds.json is missed.
"""

from __future__ import annotations

import copy
import json
import platform
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from praman.citations import extract_citations  # noqa: E402
from praman.corpus import Corpus  # noqa: E402
from praman.models import CaseRecord  # noqa: E402
from praman.receipt import build_receipt, verify_receipt  # noqa: E402
from praman.verify import support_evidence, verify_draft  # noqa: E402

CASES_PATH = ROOT / "benchmark" / "cases.json"
THRESHOLDS_PATH = ROOT / "benchmark" / "thresholds.json"
RESULTS_JSON = ROOT / "benchmark" / "results.json"
RESULTS_MD = ROOT / "benchmark" / "RESULTS.md"
CORPUS_PATH = ROOT / "corpus" / "index.json"


def _ratio(numerator: int, denominator: int) -> float:
    return round(numerator / denominator, 4) if denominator else 1.0


def _summary_status(expected: list[str]) -> str:
    if not expected:
        return "EMPTY"
    return "FAIL" if any(status != "verified" for status in expected) else "PASS"


def run_extraction(fixtures: dict) -> dict:
    tp = fp = fn = 0
    cases = 0
    passed = 0
    failures: list[dict] = []

    for group in ("positive", "negative"):
        for case in fixtures["extraction"][group]:
            cases += 1
            expected = Counter(case["expected"])
            actual = Counter(citation.raw for citation in extract_citations(case["text"]))
            tp += sum((expected & actual).values())
            fp += sum((actual - expected).values())
            fn += sum((expected - actual).values())
            ok = expected == actual
            passed += int(ok)
            if not ok:
                failures.append(
                    {
                        "id": case["id"],
                        "group": group,
                        "expected": sorted(expected.elements()),
                        "actual": sorted(actual.elements()),
                    }
                )

    precision = _ratio(tp, tp + fp)
    recall = _ratio(tp, tp + fn)
    f1 = _ratio(2 * precision * recall, precision + recall) if precision + recall else 0.0
    return {
        "cases": cases,
        "case_accuracy": _ratio(passed, cases),
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": fn,
        "precision": precision,
        "recall": recall,
        "f1": round(f1, 4),
        "failures": failures,
    }


def run_verification(fixtures: dict, corpus: Corpus) -> dict:
    cases = 0
    passed = 0
    summary_passed = 0
    status_total = 0
    status_correct = 0
    false_accepts = 0
    false_rejects = 0
    failures: list[dict] = []

    for case in fixtures["verification"]:
        cases += 1
        checks, summary = verify_draft(case["text"], corpus)
        expected = list(case["expected_statuses"])
        actual = [check.status for check in checks]
        ok = actual == expected
        passed += int(ok)
        expected_summary = _summary_status(expected)
        summary_ok = summary.status == expected_summary
        summary_passed += int(summary_ok)

        for index in range(max(len(expected), len(actual))):
            expected_status = expected[index] if index < len(expected) else None
            actual_status = actual[index] if index < len(actual) else None
            status_total += 1
            status_correct += int(expected_status == actual_status)
            if expected_status != "verified" and actual_status == "verified":
                false_accepts += 1
            if expected_status == "verified" and actual_status != "verified":
                false_rejects += 1

        if not ok or not summary_ok:
            failures.append(
                {
                    "id": case["id"],
                    "expected_statuses": expected,
                    "actual_statuses": actual,
                    "expected_summary": expected_summary,
                    "actual_summary": summary.status,
                }
            )

    return {
        "cases": cases,
        "case_accuracy": _ratio(passed, cases),
        "summary_accuracy": _ratio(summary_passed, cases),
        "status_accuracy": _ratio(status_correct, status_total),
        "false_accepts": false_accepts,
        "false_rejects": false_rejects,
        "failures": failures,
    }


def run_support(fixtures: dict, corpus: Corpus, min_support: float = 0.18) -> dict:
    by_id = {case.id: case for case in corpus.cases}
    cases = 0
    correct = 0
    false_supported = 0
    false_weak = 0
    failures: list[dict] = []

    for case in fixtures["support"]:
        cases += 1
        holding = by_id[case["case_id"]].holding
        score, shared = support_evidence(case["sentence"], holding)
        actual = "supported" if score >= min_support else "weak"
        ok = actual == case["expected"]
        correct += int(ok)
        if case["expected"] == "weak" and actual == "supported":
            false_supported += 1
        if case["expected"] == "supported" and actual == "weak":
            false_weak += 1
        if not ok:
            failures.append(
                {
                    "id": case["id"],
                    "expected": case["expected"],
                    "actual": actual,
                    "score": round(score, 4),
                    "shared_terms": shared,
                }
            )

    return {
        "cases": cases,
        "min_support_score": min_support,
        "accuracy": _ratio(correct, cases),
        "false_supported": false_supported,
        "false_weak": false_weak,
        "failures": failures,
    }


def _apply_mutation(receipt: dict, mutation: dict) -> dict:
    data = copy.deepcopy(receipt)
    target = data
    path = mutation["path"]
    for key in path[:-1]:
        target = target[key]
    if mutation.get("delete"):
        del target[path[-1]]
    else:
        target[path[-1]] = copy.deepcopy(mutation["value"])
    return data


def run_tamper(fixtures: dict, corpus: Corpus) -> dict:
    draft_text = (ROOT / fixtures["tamper"]["base_draft"]).read_text(encoding="utf-8")
    checks, summary = verify_draft(draft_text, corpus)
    receipt = build_receipt(
        draft_path=fixtures["tamper"]["base_draft"],
        draft_text=draft_text,
        corpus=corpus,
        checks=checks,
        summary=summary,
        min_support=0.18,
    )
    baseline_valid = verify_receipt(receipt)["valid"]

    mutations = 0
    rejected = 0
    failures: list[dict] = []
    for mutation in fixtures["tamper"]["mutations"]:
        mutations += 1
        result = verify_receipt(_apply_mutation(receipt, mutation))
        did_reject = not result["valid"]
        rejected += int(did_reject)
        if not did_reject:
            failures.append({"id": mutation["id"], "result": result})

    structural = [("empty-object", {}), ("missing-integrity", {"schema": "praman.receipt.v1"})]
    for name, payload in structural:
        mutations += 1
        result = verify_receipt(payload)
        did_reject = not result["valid"]
        rejected += int(did_reject)
        if not did_reject:
            failures.append({"id": name, "result": result})

    return {
        "baseline_valid": baseline_valid,
        "mutations": mutations,
        "rejected": rejected,
        "rejection_rate": _ratio(rejected, mutations),
        "failures": failures,
    }


def run_ambiguity(fixtures: dict, corpus: Corpus) -> dict:
    base = next(case for case in corpus.cases if case.id == fixtures["ambiguity"]["case_id"])
    duplicate = CaseRecord(
        id="duplicate-fixture",
        title="Duplicate citation fixture",
        court="Test Court",
        year=base.year,
        citations=(base.primary_citation,),
        holding="A deliberately different holding for the ambiguity fixture.",
    )
    ambiguous_corpus = Corpus("ambiguity fixture", [base, duplicate])
    checks, _ = verify_draft(fixtures["ambiguity"]["text"], ambiguous_corpus)
    actual = checks[0].status if checks else "missing"
    expected = fixtures["ambiguity"]["expected_status"]
    return {
        "cases": 1,
        "expected": expected,
        "actual": actual,
        "detection_rate": 1.0 if actual == expected else 0.0,
    }


def run_determinism(fixtures: dict, corpus: Corpus) -> dict:
    text = fixtures["verification"][0]["text"]
    first, _ = verify_draft(text, corpus)
    second, _ = verify_draft(text, corpus)
    identical = [check.to_dict() for check in first] == [check.to_dict() for check in second]
    return {"runs": 2, "identical_verdicts": identical}


def run_probes(fixtures: dict, corpus: Corpus) -> list[dict]:
    """Report known limitations without gating them.

    These are deliberately hard inputs. Recording them prevents the headline
    numbers from being read as general accuracy.
    """
    by_id = {case.id: case for case in corpus.cases}
    results: list[dict] = []
    for probe in fixtures.get("probes", []):
        if probe["kind"] == "support":
            score, shared = support_evidence(probe["sentence"], by_id[probe["case_id"]].holding)
            actual = "supported" if score >= 0.18 else "weak"
        else:
            actual = [citation.raw for citation in extract_citations(probe["text"])]
        results.append(
            {
                "id": probe["id"],
                "kind": probe["kind"],
                "expected": probe["expected"],
                "actual": actual,
                "detected": actual == probe["expected"],
                "note": probe["note"],
            }
        )
    return results


def evaluate_gate(results: dict, thresholds: dict) -> list[str]:
    failures: list[str] = []
    checks = [
        ("extraction_f1", results["extraction"]["f1"]),
        ("verification_case_accuracy", results["verification"]["case_accuracy"]),
        ("support_accuracy", results["support"]["accuracy"]),
        ("tamper_rejection_rate", results["tamper"]["rejection_rate"]),
        ("ambiguity_detection_rate", results["ambiguity"]["detection_rate"]),
    ]
    for name, actual in checks:
        required = thresholds[name]
        if actual < required:
            failures.append(f"{name}: {actual} < {required}")
    if thresholds.get("require_deterministic_verdicts") and not results["determinism"]["identical_verdicts"]:
        failures.append("determinism: verdicts differ between runs")
    if not results["tamper"]["baseline_valid"]:
        failures.append("tamper: baseline receipt did not validate")
    return failures


def _markdown(results: dict, failures: list[str]) -> str:
    rows = [
        ("Extraction F1", results["extraction"]["f1"], results["extraction"]["cases"]),
        ("Verification case accuracy", results["verification"]["case_accuracy"], results["verification"]["cases"]),
        ("Support accuracy", results["support"]["accuracy"], results["support"]["cases"]),
        ("Tamper rejection", results["tamper"]["rejection_rate"], results["tamper"]["mutations"]),
        ("Ambiguity detection", results["ambiguity"]["detection_rate"], results["ambiguity"]["cases"]),
    ]
    table = "\n".join(f"| {name} | {value:.2%} | {count} |" for name, value, count in rows)
    probe_rows = "\n".join(
        f"| `{probe['id']}` | {probe['kind']} | {probe['detected']} | {probe['note']} |"
        for probe in results.get("probes", [])
    )
    detail = []
    if results["extraction"]["failures"]:
        detail.append("### Extraction failures\n")
        detail.append("```json\n" + json.dumps(results["extraction"]["failures"], indent=2) + "\n```\n")
    if results["verification"]["failures"]:
        detail.append("### Verification failures\n")
        detail.append("```json\n" + json.dumps(results["verification"]["failures"], indent=2) + "\n```\n")
    if results["support"]["failures"]:
        detail.append("### Support failures\n")
        detail.append("```json\n" + json.dumps(results["support"]["failures"], indent=2) + "\n```\n")
    if results["tamper"]["failures"]:
        detail.append("### Tamper failures\n")
        detail.append("```json\n" + json.dumps(results["tamper"]["failures"], indent=2) + "\n```\n")
    gate = "**PASS**" if not failures else "**FAIL**\n\n" + "\n".join(f"- {item}" for item in failures)
    return f"""# Praman benchmark results

Generated: {results['generated_at']}  
Python: {results['python']}  
Corpus: {results['corpus']['name']} ({results['corpus']['cases']} cases)  
Gate: {gate}

| Dimension | Result | Fixtures |
|---|---:|---:|
{table}

The fixtures are committed in `benchmark/cases.json`. They are hand-written
known-answer cases for the deterministic path, not a random sample of Indian
judgments. A passing gate means the mechanism behaves as specified on these
fixtures; it does not mean Praman is a complete citator.

## Reproduce

```bash
python benchmark/run_benchmark.py
```

`benchmark/results.json` contains the machine-readable result, including the
failure list. The benchmark uses only the Python standard library.

## Known probes (not gated)

These inputs are deliberately hard. They are recorded so the headline numbers
are not read as general accuracy; they are the roadmap, not a pass.

| Probe | Kind | Detected | Why it is here |
|---|---|---:|---|
{probe_rows}

{''.join(detail)}"""


def main() -> int:
    fixtures = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    thresholds = json.loads(THRESHOLDS_PATH.read_text(encoding="utf-8"))
    corpus = Corpus.load(CORPUS_PATH)

    results = {
        "benchmark_version": fixtures["version"],
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "python": platform.python_version(),
        "corpus": {"name": corpus.name, "cases": len(corpus)},
        "extraction": run_extraction(fixtures),
        "verification": run_verification(fixtures, corpus),
        "support": run_support(fixtures, corpus),
        "tamper": run_tamper(fixtures, corpus),
        "ambiguity": run_ambiguity(fixtures, corpus),
        "determinism": run_determinism(fixtures, corpus),
        "probes": run_probes(fixtures, corpus),
    }
    gate_failures = evaluate_gate(results, thresholds)
    results["gate"] = {"passed": not gate_failures, "failures": gate_failures}

    RESULTS_JSON.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    RESULTS_MD.write_text(_markdown(results, gate_failures), encoding="utf-8")

    print("Praman benchmark")
    print(
        f"  extraction F1:              {results['extraction']['f1']:.2%}"
        f"  ({results['extraction']['cases']} cases)"
    )
    print(
        f"  verification accuracy:      {results['verification']['case_accuracy']:.2%}"
        f"  ({results['verification']['cases']} cases)"
    )
    print(
        f"  support accuracy:           {results['support']['accuracy']:.2%}"
        f"  ({results['support']['cases']} cases)"
    )
    print(
        f"  tamper rejection:           {results['tamper']['rejection_rate']:.2%}"
        f"  ({results['tamper']['mutations']} mutations)"
    )
    print(
        f"  ambiguity detection:        {results['ambiguity']['detection_rate']:.2%}"
        f"  ({results['ambiguity']['cases']} case)"
    )
    print(f"  deterministic verdicts:     {results['determinism']['identical_verdicts']}")
    print(f"  known limits:               {len(results['probes'])} probes (not gated)")
    print(f"  gate:                       {'PASS' if not gate_failures else 'FAIL'}")
    for failure in gate_failures:
        print(f"  - {failure}")
    print(f"  results:                    {RESULTS_JSON.relative_to(ROOT)}")
    return 0 if not gate_failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
