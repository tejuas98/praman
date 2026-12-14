#!/usr/bin/env python3
"""Verify a Stateful Swarms output and emit a blackboard-ready receipt entry.

Run this after Irys Stateful Swarms writes a memo, brief or analysis:

    python integrations/irys-stateful-swarms/verify_swarm_output.py \
        results/my-task/memo.md

It writes:

    receipts/memo.receipt.json
    receipts/memo.receipt.html
    receipts/memo.blackboard-entries.json

The last file is a JSON array you can pass directly to the ``irys_add_entries``
MCP tool. It records the receipt as a source-grounded observation and opens a
signal for every unresolved citation.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from praman.corpus import Corpus
from praman.receipt import build_receipt, render_html
from praman.verify import verify_draft

DEFAULT_CORPUS = Path(__file__).resolve().parents[2] / "corpus" / "index.json"


def build_blackboard_entries(receipt: dict, draft_path: Path) -> list[dict]:
    summary = receipt["summary"]
    unresolved = [
        check
        for check in receipt["checks"]
        if check["status"] != "verified" or check["support"]["status"] == "weak"
    ]

    content = (
        f"Praman citation receipt {receipt['receipt_id']}: "
        f"{summary['citations']} citations, {summary['verified']} verified, "
        f"{summary['not_found']} not found, {summary['weak_support']} weak support. "
        f"Status: {summary['status']}."
    )
    questions = []
    for check in unresolved:
        reason = (
            "not found in the verification corpus"
            if check["status"] != "verified"
            else "weak proposition support"
        )
        questions.append(
            f"Resolve {reason} for {check['citation']} before filing "
            f"(draft: {draft_path.name})."
        )

    return [
        {
            "type": "observation",
            "content": content,
            "source": {
                "document": draft_path.name,
                "section": "Citations",
                "evidence": (
                    f"draft sha256={receipt['draft']['sha256']}; "
                    f"receipt sha256={receipt['integrity']['hash']}"
                ),
            },
            "confidence": 0.95 if summary["status"] == "PASS" else 0.75,
            "tags": ["praman", "citation-receipt", "verification"],
            "opens_questions": questions,
        }
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("draft", type=Path, help="Path to the swarm's output document.")
    parser.add_argument(
        "--corpus",
        type=Path,
        default=DEFAULT_CORPUS,
        help="Path to a Praman corpus index.json.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("receipts"),
        help="Directory for the receipt artifacts.",
    )
    parser.add_argument("--min-support", type=float, default=0.18)
    args = parser.parse_args()

    text = args.draft.read_text(encoding="utf-8")
    corpus = Corpus.load(args.corpus)
    checks, summary = verify_draft(text, corpus, min_support=args.min_support)
    receipt = build_receipt(
        draft_path=str(args.draft),
        draft_text=text,
        corpus=corpus,
        checks=checks,
        summary=summary,
        min_support=args.min_support,
    )

    args.out_dir.mkdir(parents=True, exist_ok=True)
    stem = args.draft.stem
    json_path = args.out_dir / f"{stem}.receipt.json"
    html_path = args.out_dir / f"{stem}.receipt.html"
    entries_path = args.out_dir / f"{stem}.blackboard-entries.json"

    json_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    html_path.write_text(render_html(receipt), encoding="utf-8")
    entries = build_blackboard_entries(receipt, args.draft)
    entries_path.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Praman · {summary.status}")
    print(
        f"{summary.citations} citations · {summary.verified} verified · "
        f"{summary.not_found} not found · {summary.weak_support} weak support"
    )
    print(f"Receipt:  {json_path}")
    print(f"Report:   {html_path}")
    print(f"Entries:  {entries_path}")
    return 0 if summary.status == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
