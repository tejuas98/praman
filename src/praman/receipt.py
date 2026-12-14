from __future__ import annotations

import hashlib
import html
import json
from datetime import datetime, timezone
from pathlib import Path

from .corpus import Corpus
from .models import Check
from .verify import VerificationSummary


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _canonical_payload(receipt: dict) -> dict:
    return {key: value for key, value in receipt.items() if key != "integrity"}


def verify_receipt(receipt: dict) -> dict:
    """Recompute a receipt's integrity hash without trusting the stored value."""
    if not isinstance(receipt, dict) or "integrity" not in receipt:
        return {"valid": False, "error": "Not a Praman receipt: missing integrity field."}
    claimed = str(receipt.get("integrity", {}).get("hash", ""))
    canonical = json.dumps(
        _canonical_payload(receipt), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    computed = _sha256(canonical)
    return {
        "valid": claimed == computed,
        "receipt_id": receipt.get("receipt_id"),
        "claimed_hash": claimed,
        "computed_hash": computed,
        "summary": receipt.get("summary"),
    }


def build_receipt(
    *,
    draft_path: str,
    draft_text: str,
    corpus: Corpus,
    checks: list[Check],
    summary: VerificationSummary,
    min_support: float,
) -> dict:
    generated_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    draft_hash = _sha256(draft_text)
    receipt_id = "pr-" + _sha256(draft_hash + generated_at)[:12]

    payload = {
        "schema": "praman.receipt.v1",
        "receipt_id": receipt_id,
        "generated_at": generated_at,
        "draft": {
            "path": str(draft_path),
            "sha256": draft_hash,
        },
        "corpus": {
            "name": corpus.name,
            "cases": len(corpus),
        },
        "policy": {
            "min_support_score": min_support,
            "min_support_shared_terms": 2,
            "support_method": "lexical-overlap-v1",
        },
        "summary": summary.to_dict(),
        "checks": [check.to_dict() for check in checks],
        "limits": [
            "This receipt verifies existence and metadata against the supplied corpus.",
            "Proposition support is a lexical triage signal, not a legal opinion.",
            "A verified citation is not a guarantee that the cited paragraph supports the proposition.",
        ],
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    payload["integrity"] = {
        "algorithm": "sha256",
        "hash": _sha256(canonical),
        "scope": "canonical receipt payload (excluding this field)",
    }
    return payload


def write_json(receipt: dict, path: str | Path) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out


_STATUS_LABEL = {
    "verified": "VERIFIED",
    "not_found": "NOT FOUND",
    "ambiguous": "AMBIGUOUS",
}
_SUPPORT_LABEL = {
    "supported": "supported",
    "weak": "weak support",
    "not_checked": "not checked",
}


def render_html(receipt: dict) -> str:
    summary = receipt["summary"]
    status = summary["status"]
    status_class = "pass" if status == "PASS" else "fail" if status == "FAIL" else "empty"

    rows = []
    for check in receipt["checks"]:
        citation = html.escape(check["citation"])
        case = check.get("case")
        case_line = ""
        if case:
            case_line = f"{html.escape(case['title'])} · {html.escape(case['court'])} ({case['year']})"
        support = check["support"]
        weak_class = " weak" if support["status"] == "weak" else ""
        weak_badge = '<span class="badge weak">WEAK SUPPORT</span>' if support["status"] == "weak" else ""
        rows.append(
            f"""
            <article class="check {html.escape(check['status'])}{weak_class}">
              <div class="check-head">
                <span class="badge {html.escape(check['status'])}">{_STATUS_LABEL.get(check['status'], check['status'])}</span>
                {weak_badge}
                <code>{citation}</code>
              </div>
              <div class="case">{case_line or "No matching case in the corpus."}</div>
              <div class="sentence">“{html.escape(check['sentence'])}”</div>
              <div class="meta">
                <span>Support: <strong>{_SUPPORT_LABEL.get(support['status'], support['status'])}</strong> ({support['score']:.2f}; {support.get('shared_terms', 0)} shared terms)</span>
              </div>
              {''.join(f'<p class="note">{html.escape(n)}</p>' for n in check.get('notes', []))}
            </article>
            """
        )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Praman receipt {html.escape(receipt['receipt_id'])}</title>
<style>
  :root {{ --ink:#1d1a17; --muted:#6b625a; --paper:#f7f3ea; --line:#d9d0c3; --pass:#176b45; --fail:#a3322a; --warn:#8a5a00; --accent:#581edf; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; padding:48px 20px; background:var(--paper); color:var(--ink); font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif; }}
  main {{ max-width:860px; margin:0 auto; }}
  .top {{ display:flex; justify-content:space-between; gap:24px; align-items:flex-start; border-bottom:2px solid var(--ink); padding-bottom:22px; }}
  .brand {{ font-family:Georgia,"Times New Roman",serif; font-size:30px; letter-spacing:-.02em; }}
  .brand span {{ color:var(--accent); }}
  .kicker {{ text-transform:uppercase; letter-spacing:.14em; font-size:11px; color:var(--muted); margin-bottom:6px; }}
  .status {{ font-size:13px; font-weight:700; letter-spacing:.08em; padding:8px 12px; border:1px solid currentColor; border-radius:999px; white-space:nowrap; }}
  .status.pass {{ color:var(--pass); }} .status.fail {{ color:var(--fail); }} .status.empty {{ color:var(--warn); }}
  .summary {{ display:grid; grid-template-columns:repeat(5,1fr); gap:12px; margin:26px 0 8px; }}
  .stat {{ background:#fff; border:1px solid var(--line); border-radius:12px; padding:14px; }}
  .stat b {{ display:block; font-size:24px; line-height:1.1; }}
  .stat span {{ font-size:11px; text-transform:uppercase; letter-spacing:.09em; color:var(--muted); }}
  h2 {{ font-family:Georgia,"Times New Roman",serif; font-size:22px; margin:34px 0 14px; }}
  .check {{ background:#fff; border:1px solid var(--line); border-left:5px solid var(--line); border-radius:12px; padding:18px 20px; margin:14px 0; }}
  .check.verified {{ border-left-color:var(--pass); }}
  .check.verified.weak {{ border-left-color:var(--warn); }}
  .check.not_found {{ border-left-color:var(--fail); }}
  .check.ambiguous {{ border-left-color:var(--warn); }}
  .check-head {{ display:flex; gap:12px; align-items:center; flex-wrap:wrap; }}
  .badge {{ font-size:10px; font-weight:800; letter-spacing:.1em; padding:4px 8px; border-radius:5px; }}
  .badge.verified {{ background:#e4f3eb; color:var(--pass); }}
  .badge.not_found {{ background:#fbe9e7; color:var(--fail); }}
  .badge.ambiguous {{ background:#fbf1dc; color:var(--warn); }}
  .badge.weak {{ background:#fbf1dc; color:var(--warn); }}
  code {{ font:13px/1.4 ui-monospace,SFMono-Regular,Menlo,monospace; background:var(--paper); padding:4px 7px; border-radius:5px; }}
  .case {{ margin-top:8px; font-weight:600; }}
  .sentence {{ margin-top:6px; color:var(--muted); }}
  .meta {{ margin-top:9px; font-size:12px; color:var(--muted); }}
  .note {{ margin:8px 0 0; font-size:12px; color:var(--warn); }}
  .integrity {{ margin-top:30px; padding:16px; background:#fff; border:1px dashed var(--line); border-radius:10px; font-size:12px; color:var(--muted); overflow-wrap:anywhere; }}
  .limits {{ margin-top:18px; font-size:12px; color:var(--muted); }}
  @media (max-width:640px) {{ .summary {{ grid-template-columns:repeat(2,1fr); }} .top {{ flex-direction:column; }} }}
  @media print {{ body {{ padding:0; }} .check, .stat {{ break-inside:avoid; }} }}
</style>
</head>
<body>
<main>
  <div class="top">
    <div>
      <div class="kicker">Citation verification receipt</div>
      <div class="brand">praman<span>.</span></div>
      <div class="kicker" style="margin-top:8px">{html.escape(receipt['receipt_id'])} · {html.escape(receipt['generated_at'])}</div>
    </div>
    <div class="status {status_class}">{status}</div>
  </div>

  <div class="summary">
    <div class="stat"><b>{summary['citations']}</b><span>Citations</span></div>
    <div class="stat"><b>{summary['verified']}</b><span>Verified</span></div>
    <div class="stat"><b>{summary['not_found']}</b><span>Not found</span></div>
    <div class="stat"><b>{summary['weak_support']}</b><span>Weak support</span></div>
    <div class="stat"><b>{summary['ambiguous']}</b><span>Ambiguous</span></div>
  </div>

  <h2>Checks</h2>
  {''.join(rows) if rows else '<p>No citations were found in this draft.</p>'}

  <div class="integrity">
    <strong>Integrity.</strong> SHA-256 of the draft: <code>{html.escape(receipt['draft']['sha256'])}</code><br>
    Receipt hash: <code>{html.escape(receipt['integrity']['hash'])}</code>
  </div>
  <div class="limits">
    <strong>What this is not.</strong> A verified citation is not a guarantee that the cited paragraph supports the proposition.
    Proposition support is a lexical triage signal. Read the cited paragraph before filing. This receipt is not legal advice.
  </div>
</main>
</body>
</html>
"""
