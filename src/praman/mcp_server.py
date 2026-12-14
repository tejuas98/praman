"""MCP server: citation receipts for any agent.

This server exposes Praman's deterministic verification path as Model Context
Protocol tools. It is designed to sit beside Irys's ``irys-state`` blackboard
server: the blackboard holds source-grounded analysis, and Praman verifies the
citations in the draft that comes out of it.

Run it with::

    pip install -e ".[mcp]"
    praman-mcp

Or register it in Claude Code / Codex::

    claude mcp add praman -- praman-mcp
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

try:
    from mcp.server.fastmcp import FastMCP as _MCPServer
except ImportError:  # mcp 2.x renamed FastMCP to MCPServer
    from mcp.server.mcpserver import MCPServer as _MCPServer

from .corpus import Corpus
from .receipt import build_receipt
from .verify import verify_draft

DEFAULT_CORPUS = Path(__file__).resolve().parents[2] / "corpus" / "index.json"

_INSTRUCTIONS = """\
Praman issues citation receipts for AI-assisted legal drafting. Use it after an \
agent drafts or edits a legal document and before the document is filed or sent.

The core question is not "does the prose read well?" It is "does every citation \
exist, does its metadata match, and does the cited case support the sentence it \
is attached to?" Praman answers that question per citation and returns a \
tamper-evident receipt.

Recommended workflow:
1. Call praman_list_cases to see what the verification corpus contains.
2. Call praman_verify_draft with the full draft text.
3. Read the summary and the per-citation checks. Treat NOT FOUND as a blocker.
   Treat WEAK support as a review flag, not a legal conclusion.
4. If a receipt was stored or forwarded, call praman_verify_receipt to confirm
   its SHA-256 integrity hash still matches.
5. Attach the receipt to the matter file or to an Irys blackboard entry.

A receipt is evidence of verification, not legal advice. Proposition support is \
a lexical triage signal; a lawyer must read the cited paragraph.
"""

mcp = _MCPServer("praman", instructions=_INSTRUCTIONS)


def _resolve_corpus(corpus_path: str | None) -> Path:
    path = Path(corpus_path).expanduser() if corpus_path else DEFAULT_CORPUS
    if not path.is_file():
        raise FileNotFoundError(f"Corpus not found: {path}")
    return path


def _receipt_for_text(
    draft_text: str,
    *,
    corpus_path: str | None = None,
    min_support: float = 0.18,
    draft_path: str = "<mcp:draft>",
) -> dict:
    """Build a receipt for arbitrary draft text. Shared by CLI-adjacent tests."""
    if not draft_text.strip():
        raise ValueError("draft_text is empty")
    corpus = Corpus.load(_resolve_corpus(corpus_path))
    checks, summary = verify_draft(draft_text, corpus, min_support=min_support)
    return build_receipt(
        draft_path=draft_path,
        draft_text=draft_text,
        corpus=corpus,
        checks=checks,
        summary=summary,
        min_support=min_support,
    )


def _integrity_check(receipt_json: str) -> dict:
    """Recompute a receipt's integrity hash without trusting the stored value."""
    try:
        data = json.loads(receipt_json)
    except json.JSONDecodeError as exc:
        return {"valid": False, "error": f"Invalid JSON: {exc}"}
    if not isinstance(data, dict) or "integrity" not in data:
        return {"valid": False, "error": "Not a Praman receipt: missing integrity field."}

    claimed = str(data.get("integrity", {}).get("hash", ""))
    payload = {key: value for key, value in data.items() if key != "integrity"}
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    computed = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return {
        "valid": claimed == computed,
        "receipt_id": data.get("receipt_id"),
        "claimed_hash": claimed,
        "computed_hash": computed,
        "summary": data.get("summary"),
    }


@mcp.tool()
def praman_verify_draft(
    draft_text: str,
    corpus_path: str | None = None,
    min_support: float = 0.18,
) -> str:
    """Verify every Indian case citation in a draft and return a citation receipt.

    Use this on the full text of a memo, brief, opinion or AI-generated draft.
    The receipt is JSON and includes per-citation verdicts, support scores, and
    a SHA-256 integrity hash.

    Args:
        draft_text: The complete draft text to verify.
        corpus_path: Optional path to a corpus ``index.json``. Defaults to the
            bundled demo corpus.
        min_support: Minimum lexical support score (0-1) for a citation to be
            treated as supported. Defaults to 0.18.
    """
    try:
        receipt = _receipt_for_text(
            draft_text,
            corpus_path=corpus_path,
            min_support=min_support,
        )
    except (FileNotFoundError, ValueError) as exc:
        return json.dumps({"error": str(exc)})
    return json.dumps(receipt, ensure_ascii=False, indent=2)


@mcp.tool()
def praman_verify_citation(
    citation: str,
    proposition: str = "",
    corpus_path: str | None = None,
    min_support: float = 0.18,
) -> str:
    """Verify one citation, optionally checking whether it supports a proposition.

    Args:
        citation: The citation as written, e.g. ``2026 INSC 668``.
        proposition: The sentence the citation is attached to. If omitted, only
            existence and metadata are checked.
        corpus_path: Optional path to a corpus ``index.json``.
        min_support: Minimum lexical support score (0-1).
    """
    sentence = proposition.strip() or f"See {citation}."
    if citation.lower() not in sentence.lower():
        sentence = f"{sentence} ({citation})"
    try:
        receipt = _receipt_for_text(
            sentence,
            corpus_path=corpus_path,
            min_support=min_support,
            draft_path="<mcp:citation>",
        )
    except (FileNotFoundError, ValueError) as exc:
        return json.dumps({"error": str(exc)})

    checks = receipt.get("checks", [])
    if not checks:
        return json.dumps(
            {
                "citation": citation,
                "status": "unrecognized",
                "note": "The citation did not match a supported Indian reporter format.",
            }
        )
    return json.dumps(
        {
            "citation": citation,
            "summary": receipt["summary"],
            "check": checks[0],
            "receipt_id": receipt["receipt_id"],
        },
        ensure_ascii=False,
        indent=2,
    )


@mcp.tool()
def praman_list_cases(corpus_path: str | None = None) -> str:
    """List the cases available in the verification corpus.

    Args:
        corpus_path: Optional path to a corpus ``index.json``.
    """
    try:
        corpus = Corpus.load(_resolve_corpus(corpus_path))
    except FileNotFoundError as exc:
        return json.dumps({"error": str(exc)})
    return json.dumps(
        {
            "corpus": corpus.name,
            "cases": [
                {
                    "id": case.id,
                    "title": case.title,
                    "court": case.court,
                    "year": case.year,
                    "citations": list(case.citations),
                    "source_url": case.source_url,
                }
                for case in corpus.cases
            ],
        },
        ensure_ascii=False,
        indent=2,
    )


@mcp.tool()
def praman_verify_receipt(receipt_json: str) -> str:
    """Recompute a receipt's SHA-256 integrity hash and report whether it matches.

    Use this when a receipt has travelled through email, a matter file, or an
    Irys blackboard entry and you need to know it has not been altered.

    Args:
        receipt_json: The receipt JSON exactly as issued by Praman.
    """
    return json.dumps(_integrity_check(receipt_json), ensure_ascii=False, indent=2)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
