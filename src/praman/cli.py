from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .corpus import Corpus
from .receipt import build_receipt, render_html, verify_receipt, write_json
from .sources.indiankanoon import IndianKanoonClient, IndianKanoonError
from .verify import verify_draft

CHECK = "✓"
CROSS = "✗"
WARN = "!"


def _status_line(status: str, raw: str) -> str:
    if status == "verified":
        icon, label = CHECK, "VERIFIED"
    elif status == "not_found":
        icon, label = CROSS, "NOT FOUND"
    else:
        icon, label = WARN, "AMBIGUOUS"
    return f"{icon} {label:10s} {raw}"


def _print_report(receipt: dict, receipt_path: Path | None, html_path: Path | None) -> None:
    print("Praman · citation receipt")
    print(f"Draft:  {receipt['draft']['path']}")
    print(f"Corpus: {receipt['corpus']['name']} ({receipt['corpus']['cases']} cases)")
    print()
    for check in receipt["checks"]:
        print(_status_line(check["status"], check["citation"]))
        case = check.get("case")
        if case:
            print(f"  {case['title']} · {case['court']} ({case['year']})")
            print(f"  support: {check['support']['status']} ({check['support']['score']:.2f})")
        for note in check.get("notes", []):
            print(f"  note: {note}")
        print()
    summary = receipt["summary"]
    print(
        f"Summary: {summary['citations']} citations · {summary['verified']} verified · "
        f"{summary['not_found']} not found · {summary['weak_support']} weak support"
    )
    print(f"Status:  {summary['status']}")
    if receipt_path:
        print(f"Receipt: {receipt_path}")
    if html_path:
        print(f"Report:  {html_path}")


def cmd_check(args: argparse.Namespace) -> int:
    draft_path = Path(args.draft)
    if not draft_path.exists():
        print(f"error: draft not found: {draft_path}", file=sys.stderr)
        return 2
    corpus_path = Path(args.corpus)
    if not corpus_path.exists():
        print(f"error: corpus not found: {corpus_path}", file=sys.stderr)
        return 2

    text = draft_path.read_text(encoding="utf-8")
    corpus = Corpus.load(corpus_path)
    checks, summary = verify_draft(text, corpus, min_support=args.min_support)
    receipt = build_receipt(
        draft_path=str(draft_path),
        draft_text=text,
        corpus=corpus,
        checks=checks,
        summary=summary,
        min_support=args.min_support,
    )

    out_path = Path(args.out) if args.out else Path("receipts") / f"{draft_path.stem}.receipt.json"
    write_json(receipt, out_path)
    html_path = None
    if args.html:
        html_path = Path(args.html)
        html_path.parent.mkdir(parents=True, exist_ok=True)
        html_path.write_text(render_html(receipt), encoding="utf-8")

    _print_report(receipt, out_path, html_path)
    if args.fail_on_unverified and summary.status == "FAIL":
        return 1
    return 0


def cmd_verify_receipt(args: argparse.Namespace) -> int:
    path = Path(args.receipt)
    if not path.exists():
        print(f"error: receipt not found: {path}", file=sys.stderr)
        return 2
    try:
        receipt = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"error: invalid JSON: {exc}", file=sys.stderr)
        return 2

    result = verify_receipt(receipt)
    if "error" in result:
        print(f"Integrity: INVALID\n  {result['error']}")
        return 1

    summary = result.get("summary") or {}
    print(f"Receipt: {result.get('receipt_id')}")
    print(f"Status:  {summary.get('status', 'UNKNOWN')}")
    print(
        f"Summary: {summary.get('citations', 0)} citations · "
        f"{summary.get('verified', 0)} verified · "
        f"{summary.get('not_found', 0)} not found · "
        f"{summary.get('weak_support', 0)} weak support"
    )
    if result["valid"]:
        print(f"Integrity: VALID\nHash:    {result['computed_hash']}")
        return 0
    print("Integrity: INVALID")
    print(f"Claimed:  {result['claimed_hash']}")
    print(f"Computed: {result['computed_hash']}")
    return 1


def cmd_lookup(args: argparse.Namespace) -> int:
    client = IndianKanoonClient()
    try:
        payload = client.search(args.query, page=args.page)
    except IndianKanoonError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    lines = client.format_results(payload, limit=args.limit)
    if not lines:
        print("No results.")
        return 0
    for line in lines:
        print(line)
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    root = Path.cwd()
    sample = root / "samples" / "draft_with_fake_citation.md"
    corpus = root / "corpus" / "index.json"
    if not sample.exists() or not corpus.exists():
        print("error: run `praman demo` from the repository root.", file=sys.stderr)
        return 2
    return cmd_check(
        argparse.Namespace(
            draft="samples/draft_with_fake_citation.md",
            corpus="corpus/index.json",
            out="receipts/demo.receipt.json",
            html="receipts/demo.receipt.html",
            min_support=0.18,
            fail_on_unverified=args.fail_on_unverified,
        )
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="praman",
        description="Citation receipts for AI-assisted legal drafting.",
    )
    parser.add_argument("--version", action="version", version=f"praman {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="Verify every citation in a draft and write a receipt.")
    check.add_argument("draft", help="Path to a .md or .txt draft.")
    check.add_argument("--corpus", default="corpus/index.json", help="Path to the corpus index.json.")
    check.add_argument("--out", default=None, help="Path for the JSON receipt.")
    check.add_argument("--html", default=None, help="Optional path for a human-readable HTML report.")
    check.add_argument("--min-support", type=float, default=0.18, help="Minimum lexical support score (0-1).")
    check.add_argument(
        "--fail-on-unverified",
        action="store_true",
        help="Exit 1 if any citation is not found or ambiguous. Useful in CI.",
    )
    check.set_defaults(func=cmd_check)

    verify_receipt_parser = sub.add_parser(
        "verify-receipt", help="Recompute a receipt's SHA-256 integrity hash."
    )
    verify_receipt_parser.add_argument("receipt", help="Path to a receipt JSON file.")
    verify_receipt_parser.set_defaults(func=cmd_verify_receipt)

    lookup = sub.add_parser("lookup", help="Look up a citation with the optional Indian Kanoon API.")
    lookup.add_argument("query")
    lookup.add_argument("--page", type=int, default=0)
    lookup.add_argument("--limit", type=int, default=5)
    lookup.set_defaults(func=cmd_lookup)

    demo = sub.add_parser("demo", help="Run the bundled demo.")
    demo.add_argument(
        "--fail-on-unverified",
        action="store_true",
        help="Exit 1 if the bundled failing draft is not clean. Useful as a smoke test.",
    )
    demo.set_defaults(func=cmd_demo)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
