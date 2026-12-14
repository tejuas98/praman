# Praman

**Citation receipts for AI-assisted legal drafting.**

Praman checks every case citation in a legal draft, verifies it against a judgment corpus, flags weak proposition support, and issues a tamper-evident receipt. It is the proof layer between an AI draft and a court filing.

```text
✓ VERIFIED   2026 INSC 668      Pooja Ramesh Singh v. Jammu & Kashmir Bank Ltd.
✗ NOT FOUND  (2099) 9 SCC 481   No matching case in the verification corpus.
✓ VERIFIED   2026:BHC-AS:827    Deepak v. Heart & Soul Entertainment Ltd.
```

> **Praman** (प्रमाण) means proof or evidence. The name is the product: not another legal chatbot, but a receipt for the citations a chatbot produces.

![Praman citation receipt](docs/receipt-screenshot.png)

**Demo:** [79-second walkthrough](https://tejuas98.github.io/praman/) · **Research:** [The Proof Gap (PDF)](https://tejuas98.github.io/praman/The-Proof-Gap.pdf) · **Site:** [tejuas98.github.io/praman](https://tejuas98.github.io/praman/)

---

## Why now

India's courts have moved from *"AI can draft"* to *"prove every citation."*

- **2 July 2026** — In *Pooja Ramesh Singh v. Jammu & Kashmir Bank Ltd.*, 2026 INSC 668, the Supreme Court adopted a zero-tolerance approach to unverified AI-generated precedents and said that citing judgments without independent verification by an advocate amounts to professional misconduct.
- **September 2026** — The Supreme Court set aside a **₹425.27 crore** customs penalty order built on AI-generated fake citations, observing that AI may assist adjudication but can never substitute it.
- **30 November 2026** — CESTAT issued Circular **F. No. 01(05)/Circular/CESTAT/2026**, requiring independent verification of every judgment cited in AI-assisted written submissions, synopses, paper books and lists of authorities — including citations, case numbers, dates, propositions, quotations, paragraph references and subsequent judicial status.
- **December 2026** — India's courts carry **more than 5.64 crore pending cases**. The pressure to use AI is real. So is the liability.

Legal AI tools have solved generation. They have not solved **proof**. That is the gap Praman fills.

---

## What it does

1. **Extracts** Indian case citations from a Markdown or text draft — SCC, SCR, INSC, AIR, SCC OnLine and High Court neutral citations.
2. **Verifies existence and metadata** against a local corpus or the Indian Kanoon API.
3. **Scores proposition support** between the citing sentence and the case holding summary, and flags weak matches for human review.
4. **Issues a receipt** — a JSON record with a SHA-256 hash of the draft, a per-citation verdict, and a human-readable HTML report.

The receipt is designed to be attached to a matter file, pasted into a review note, or used as a CI gate: if a citation cannot be verified, the build fails.

---

## Quickstart

Requires Python 3.10+. No third-party dependencies for the offline demo.

```bash
git clone https://github.com/tejuas98/praman.git
cd praman
python3 -m venv .venv
source .venv/bin/activate
pip install -e .

praman demo
```

The demo reads `samples/draft_with_fake_citation.md`, checks it against `corpus/index.json`, writes `receipts/demo.receipt.json` and `receipts/demo.receipt.html`, and exits non-zero if `--fail-on-unverified` is set.

Check your own draft:

```bash
praman check path/to/draft.md \
  --corpus corpus/index.json \
  --out receipts/draft.receipt.json \
  --html receipts/draft.receipt.html \
  --fail-on-unverified
```

Example output:

```text
Praman · citation receipt
Draft:  samples/draft_with_fake_citation.md
Corpus: Praman demo corpus (India, 2026) (3 cases)

✓ VERIFIED   2026 INSC 668
  Pooja Ramesh Singh v. Jammu & Kashmir Bank Ltd. & Anr. · Supreme Court of India (2026)
  support: supported (0.68)

✓ VERIFIED   2026:BHC-AS:827
  Deepak s/o Shivkumar Bahry v. Heart & Soul Entertainment Ltd. · Bombay High Court (2026)
  support: supported (0.62)

✗ NOT FOUND  (2099) 9 SCC 481
  note: No matching case in the verification corpus.

✓ VERIFIED   2026 INSC 668
  support: weak (0.00)
  note: The cited sentence shares little vocabulary with the case holding. Read the cited paragraph before filing.

Summary: 4 citations · 3 verified · 1 not found · 1 weak support
Status:  FAIL
Receipt: receipts/demo.receipt.json
Report:  receipts/demo.receipt.html
```

---

## How it works

```text
draft.md
   │
   ├── extract citations (regex, Indian reporter formats)
   ├── normalize (year | reporter | court | number)
   ├── look up in corpus / Indian Kanoon
   ├── score proposition support (lexical overlap v1)
   └── write JSON receipt + HTML report
```

The core is deliberately small and inspectable. There is no hidden model call in the verification path. The support score is a **triage signal**, not a legal conclusion: it tells a reviewer where to look first.

### Receipt schema

```json
{
  "schema": "praman.receipt.v1",
  "receipt_id": "pr-...",
  "draft": { "path": "...", "sha256": "..." },
  "corpus": { "name": "...", "cases": 3 },
  "summary": {
    "citations": 4,
    "verified": 3,
    "not_found": 1,
    "weak_support": 1,
    "status": "FAIL"
  },
  "checks": [
    {
      "citation": "2026 INSC 668",
      "status": "verified",
      "case": { "title": "...", "court": "...", "year": 2026 },
      "metadata_match": true,
      "support": { "score": 0.68, "status": "supported" }
    }
  ],
  "integrity": { "algorithm": "sha256", "hash": "..." }
}
```

The `integrity.hash` is the SHA-256 of the canonical receipt payload. It makes the receipt tamper-evident. It is **not** a cryptographic signature or a legal seal.

---

## Corpus format

`corpus/index.json` is intentionally simple:

```json
{
  "name": "My matter corpus",
  "cases": [
    {
      "id": "2026-INSC-668",
      "title": "Pooja Ramesh Singh v. Jammu & Kashmir Bank Ltd. & Anr.",
      "court": "Supreme Court of India",
      "year": 2026,
      "citations": ["2026 INSC 668", "Civil Appeal No. 11950 of 2025"],
      "holding": "Short, human-written summary of the relevant holding.",
      "source_url": "https://..."
    }
  ]
}
```

For a production deployment, populate the corpus from your judgment database, a matter-specific set of authorities, or the Indian Kanoon API.

---

## Optional: Indian Kanoon API

Praman ships a minimal client for the [Indian Kanoon API](https://api.indiankanoon.org/documentation/). It is optional; the demo runs offline.

```bash
export INDIAN_KANOON_API_TOKEN="your-token"
praman lookup "2026 INSC 668"
```

Indian Kanoon offers ₹500 of free API credit at signup and free monthly credit for verified non-commercial use. Attribution is required by its terms. Praman does not bundle or redistribute Indian Kanoon content.

---

## Use it as a CI gate

```yaml
# .github/workflows/citations.yml
name: citation-check
on: [pull_request]
jobs:
  praman:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install -e .
      - run: praman check drafts/memo.md --corpus corpus/index.json --fail-on-unverified
```

This is the "tests for citations" idea: a legal draft should not merge with an unverified authority.

---

## Use it from any agent (MCP)

Praman ships an optional Model Context Protocol server, so Claude Code, Codex or
any MCP-capable agent can request a citation receipt as a tool call. It supports
both the `mcp` 1.x `FastMCP` API and the 2.x `MCPServer` API.

```bash
pip install -e ".[mcp]"
praman-mcp
```

Register it with Claude Code:

```bash
claude mcp add praman -- praman-mcp
```

Tools:

| Tool | What it does |
|---|---|
| `praman_verify_draft` | Verify every citation in a draft and return a receipt. |
| `praman_verify_citation` | Verify one citation, optionally against a proposition. |
| `praman_list_cases` | List the cases in the verification corpus. |
| `praman_verify_receipt` | Recompute a receipt's SHA-256 integrity hash. |

### Works with Irys Stateful Swarms

Praman is designed to sit **after** a stateful swarm. Irys's `irys-state` server
holds the source-grounded analysis; Praman verifies the citations in the draft
that comes out of it and returns a receipt that can go back onto the blackboard
as an entry.

```bash
# Irys blackboard state
claude mcp add blackboard -- npx @iqidis/blackboard-mcp

# Praman citation receipts
claude mcp add praman -- praman-mcp
```

There is also an offline bridge in
[`integrations/irys-stateful-swarms/`](integrations/irys-stateful-swarms/):

```bash
python integrations/irys-stateful-swarms/verify_swarm_output.py \
    results/my-task/memo.md
```

It writes the receipt plus a `*.blackboard-entries.json` file that can be passed
directly to `irys_add_entries`. The integration is optional; Praman has no
runtime dependency on the Irys repository.

---

## Design principles

- **Proof, not prose.** The output is a checkable artifact, not another summary.
- **Human in the loop.** A verified citation is not a guarantee that the cited paragraph supports the proposition. Praman flags; a lawyer decides.
- **Small surface area.** The verification path is deterministic and dependency-free. Optional adapters are isolated.
- **Attribution by default.** Every case record carries a source URL.

## Limits

- The bundled corpus is a **demo** with three records. It is not a substitute for a complete judgment database.
- Proposition support is **lexical overlap v1**. It will miss paraphrases and can be fooled by shared vocabulary. A lawyer must read the cited paragraph.
- Citation extraction is tuned for common Indian reporter formats. It does not yet parse every state reporter or unreported order.
- Praman is **not legal advice** and does not create an advocate-client relationship.

## Roadmap

- [ ] DOCX and PDF ingestion with paragraph-level citation mapping
- [ ] Indian Kanoon bulk verification with rate-limit-aware caching
- [ ] LLM-assisted proposition entailment, with a deterministic fallback
- [ ] Matter-level receipt ledger (append-only, hash-chained)
- [ ] Irys Long-Context API adapter for matter-wide consistency checks
- [x] MCP server so any agent can request a citation receipt

## Why Irys

Irys describes its platform as *"finished, verifiable work"* with *"checks before it goes out."* Praman is a concrete implementation of that sentence for the highest-stakes sentence in legal work: the citation. It can sit beside Irys as a verification layer, not compete with it.

Praman also ships `praman-mcp`, so the same agent that writes the draft can request a citation receipt as a tool call. The `integrations/irys-stateful-swarms/` bridge turns a Stateful Swarms output into a receipt plus a blackboard-ready entry.

---

## License

MIT. See [LICENSE](LICENSE).

## Author

Built by **Tejas Kashinath Jaware** for the **IRYS Presents Prove & Build** Olympiad, December 2026.

`#ProveItWithIRYS`
