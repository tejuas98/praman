# Praman

Praman (प्रमाण, "proof") checks the case citations in an AI-assisted Indian
legal draft and writes a receipt you can attach to the matter file or use as a
CI gate.

It extracts citations, verifies them against a local judgment corpus, scores
whether the cited sentence looks supported by the case holding, and records the
result in JSON and HTML. The JSON receipt carries a SHA-256 hash of the draft
and a hash of the receipt payload, so an edited receipt no longer validates.

- Repo: <https://github.com/tejuas98/praman>
- Project page: <https://tejuas98.github.io/praman/>
- Live demo: <https://tejuas98.github.io/praman/try.html>
- Research: [The Proof Gap](https://tejuas98.github.io/praman/The-Proof-Gap.pdf)
- Evidence and reviewer commands: [docs/EVIDENCE.md](docs/EVIDENCE.md)
- Build log, including what failed: [docs/BUILD-LOG.md](docs/BUILD-LOG.md)

## Why I built it

In *Pooja Ramesh Singh v. Jammu & Kashmir Bank Ltd.*, 2026 INSC 668, the
Supreme Court treated reliance on unverified AI-generated precedents as
professional misconduct. In September 2026 the Court set aside a ₹425.27 crore
customs penalty order that rested on AI-generated fake citations. On 30
November 2026, CESTAT issued Circular F. No. 01(05)/Circular/CESTAT/2026
requiring independent verification of every judgment cited in AI-assisted
submissions.

A plausible citation can survive a read-through and still fail in court. Legal
AI tools are good at producing the paragraph. Praman checks the part that gets
a lawyer sanctioned.

## What works today

- Citation extraction for SCC, SCR, SCC OnLine, INSC, AIR, High Court neutral
  citations and MANU citations.
- Exact citation lookup against a local JSON corpus, with an ambiguous-citation
  path for duplicate records.
- Lexical support scoring between the citing sentence and the case holding.
  The score is a triage signal, not a legal conclusion.
- JSON and HTML receipts with draft and payload hashes.
- A CLI that exits non-zero on an unverified citation.
- An optional MCP server with four tools.
- An offline bridge from an Irys Stateful Swarms output file to a receipt and a
  blackboard entry.
- A committed benchmark with a pass/fail gate and a separate list of known
  failures.
- A browser demo that runs the same verifier through Pyodide. No server and no
  API key; the draft stays in the tab.

## Try it

No install: <https://tejuas98.github.io/praman/try.html> runs the verifier in
the browser. It downloads a Python runtime once (about 10 MB), then checks are
local. The page builds a receipt and lets you edit one case title to see the
receipt hash fail.

[![Browser demo: 4 citations, 3 verified, 1 not found, 1 weak support, FAIL](docs/browser-demo.png)](https://tejuas98.github.io/praman/try.html)

Or run the CLI. Requires Python 3.10 or newer; the offline demo uses only the
standard library.

```bash
git clone https://github.com/tejuas98/praman.git
cd praman
python3 -m venv .venv
source .venv/bin/activate
pip install -e .

praman demo
```

`praman demo` checks `samples/draft_with_fake_citation.md` against
`corpus/index.json`, writes `receipts/demo.receipt.json` and
`receipts/demo.receipt.html`, and prints the result.

Check your own draft:

```bash
praman check path/to/draft.md \
  --corpus corpus/index.json \
  --out receipts/draft.receipt.json \
  --html receipts/draft.receipt.html \
  --fail-on-unverified
```

The `--fail-on-unverified` flag returns exit code 1 when any citation is not
found or is ambiguous. That is the CI gate.

A receipt can be checked after it leaves the tool:

```bash
praman verify-receipt receipts/draft.receipt.json
```

It recomputes the SHA-256 over the canonical receipt payload and returns exit
code 1 if any field has changed.

Current demo output:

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
  note: The sentence and the holding barely overlap. Read the cited paragraph before filing.

Summary: 4 citations · 3 verified · 1 not found · 1 weak support
Status:  FAIL
Receipt: receipts/demo.receipt.json
Report:  receipts/demo.receipt.html
```

## How it works

```text
draft.md
   |
   +-- extract citations (regex, Indian reporter formats)
   +-- normalize (year | reporter | court | number)
   +-- look up in corpus or Indian Kanoon
   +-- score proposition support (lexical overlap v1)
   +-- write JSON receipt + HTML report
```

The verification path is deterministic. There is no model call between the
draft and the verdict. The support score is lexical overlap between the cited
sentence and a human-written holding summary. It requires at least two shared
content terms before it returns a non-zero score, so a shared court name alone
does not count as support.

A verified citation means the citation exists in the supplied corpus with
matching metadata. It does not mean the cited paragraph supports the sentence
in the draft. That is why every receipt carries a limits section.

## Receipt format

```json
{
  "schema": "praman.receipt.v1",
  "receipt_id": "pr-...",
  "draft": { "path": "...", "sha256": "..." },
  "corpus": { "name": "...", "cases": 3 },
  "policy": {
    "min_support_score": 0.18,
    "min_support_shared_terms": 2,
    "support_method": "lexical-overlap-v1"
  },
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
      "support": { "score": 0.68, "shared_terms": 8, "status": "supported" }
    }
  ],
  "integrity": { "algorithm": "sha256", "hash": "..." }
}
```

`integrity.hash` is the SHA-256 of the canonical receipt payload. It makes a
receipt tamper-evident. It is not a cryptographic signature and it is not a
legal seal. `praman_verify_receipt` recomputes the hash without trusting the
stored value.

## Evidence

`benchmark/RESULTS.md` has the full run. The current fixture set:

| Check | Result | Fixtures |
|---|---:|---:|
| Citation extraction F1 | 100.00% | 20 |
| Verification case accuracy | 100.00% | 9 |
| Support accuracy | 100.00% | 12 |
| Tamper rejection | 100.00% | 10 |
| Ambiguity detection | 100.00% | 1 |

These are hand-written conformance fixtures, not a random sample of Indian
judgments. Passing means the mechanism behaves as specified on these inputs. It
does not mean Praman is a complete citator.

The benchmark also records three probes that v1 fails:

- a semantic paraphrase with little lexical overlap;
- a citation split across a line break;
- an OCR'd year (`2O26` instead of `2026`).

Those failures are in `benchmark/RESULTS.md` and are the reason the roadmap
starts with PDF/DOCX normalization and entailment, not with more marketing.

Run it:

```bash
python benchmark/run_benchmark.py
```

The runner writes `benchmark/results.json`, writes
`benchmark/RESULTS.md`, and exits 1 if a threshold is missed. It uses only the
standard library.

## Tests

```bash
python -m unittest discover -s tests -v
```

The suite covers citation normalization, extraction, verification summaries,
support scoring, receipts, CLI exit codes, the benchmark gate and the MCP
tools. The MCP tests skip cleanly when the optional extra is not installed.

## MCP server

The optional MCP server lets an agent request a citation receipt as a tool
call.

```bash
pip install -e ".[mcp]"
praman-mcp
```

To see a real client start the server over stdio and call two tools:

```bash
python examples/mcp_receipt_demo.py
```

Register it with Claude Code:

```bash
claude mcp add praman -- praman-mcp
```

| Tool | What it does |
|---|---|
| `praman_verify_draft` | Verify every citation in a draft and return a receipt. |
| `praman_verify_citation` | Verify one citation, optionally against a proposition. |
| `praman_list_cases` | List the cases in the verification corpus. |
| `praman_verify_receipt` | Recompute a receipt's SHA-256 integrity hash. |

## Irys Stateful Swarms

Praman can sit after an Irys stateful swarm: the swarm writes the draft, Praman
checks the citations, and the receipt goes back onto the blackboard as an
entry.

```bash
claude mcp add blackboard -- npx @iqidis/blackboard-mcp
claude mcp add praman -- praman-mcp
```

The offline bridge is in `integrations/irys-stateful-swarms/`:

```bash
python integrations/irys-stateful-swarms/verify_swarm_output.py \
    results/my-task/memo.md
```

It writes the receipt plus a `*.blackboard-entries.json` file for
`irys_add_entries`. The integration is optional. Praman does not depend on the
Irys repository at runtime.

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

This is the "tests for citations" idea: a legal draft should not merge with an
unverified authority.

There is no first-party workflow file in this repository yet. The local `gh`
token does not have the `workflow` scope, so GitHub rejects a pushed workflow
file. The sample above is the file I would add.

## Corpus format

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

For a production deployment, populate the corpus from a judgment database, a
matter-specific set of authorities, or the Indian Kanoon API. The bundled
corpus has three records and exists to make the demo runnable offline.

## Indian Kanoon

The optional client is a small wrapper around the Indian Kanoon API.

```bash
export INDIAN_KANOON_API_TOKEN="your-token"
praman lookup "2026 INSC 668"
```

Indian Kanoon offers free API credit at signup and free monthly credit for
verified non-commercial use. Attribution is required by its terms. Praman does
not bundle or redistribute Indian Kanoon content.

## Limits

- The bundled corpus is a demo with three records. It is not a citator.
- Support scoring is lexical overlap v1. It will miss paraphrases and can be
  fooled by shared topic vocabulary. The benchmark records one paraphrase it
  misses.
- Citation extraction is tuned for common Indian reporter formats. It does not
  parse every state reporter, unreported order, PDF line break or OCR error.
- A verified citation is not a guarantee that the cited paragraph supports the
  proposition. A lawyer still has to read the paragraph.
- Praman is not legal advice and does not create an advocate-client
  relationship.

## Repo map

```text
src/praman/                  CLI, extractor, corpus, verifier, receipts, MCP
benchmark/                   fixtures, runner, results, thresholds
corpus/index.json            three-record demo corpus
samples/                     clean and fake-citation drafts
integrations/                Irys Stateful Swarms bridge
docs/BUILD-LOG.md            bugs found and decisions made
docs/index.html              project site
docs/try.html                browser demo (Pyodide, same verifier)
docs/corpus.json             corpus served to the browser demo
docs/praman-*.whl            package wheel loaded by the browser demo
docs/evidence/               captured terminal transcripts
tests/                       unittest suite
```

## Build notes

I built Praman with an AI coding agent (OpenCode with DeepSeek V4.1 Flash) for
the IRYS Presents Prove & Build Olympiad. The AI wrote code and prose; the
verification path stayed deterministic, and every claim in the README has a
fixture, test or source behind it.

The first commit is the prototype in one pass. Later commits are the hardening:
the support-scoring bug, MANU support, the benchmark, the receipt verifier and
the demo. `docs/BUILD-LOG.md` has the details, including the parts that do not
work yet.

## License

MIT. See [LICENSE](LICENSE).

Built by Tejas Kashinath Jaware for the IRYS Presents Prove & Build Olympiad,
December 2026. `#ProveItWithIRYS`
