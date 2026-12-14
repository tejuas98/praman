# Build log

This is the working log for Praman. The first commit is the prototype in one
pass; the entries below are the things that changed after it ran against real
inputs.

## 14 December 2026

### Prototype

Built the first CLI: citation extraction, corpus lookup, lexical support
scoring, JSON and HTML receipts, and a SHA-256 hash over the canonical receipt
payload. The demo draft has three real citations and one synthetic citation,
so the output shows a pass, a fail, and a weak-support warning in one run.

Added an MCP server with four tools (`praman_verify_draft`,
`praman_verify_citation`, `praman_list_cases`, `praman_verify_receipt`) and
tested it against both the `mcp` 1.x `FastMCP` API and the 2.x `MCPServer` API.

Added an offline bridge for Irys Stateful Swarms. It reads a swarm output file,
writes a receipt, and emits a `*.blackboard-entries.json` file that can be
passed to `irys_add_entries`.

### Bug: a court name counted as proposition support

The first support scorer divided the number of shared content words by the
number of content words in the cited sentence. That made a single shared name
look like meaningful support.

Two examples from the benchmark:

- `The Bombay High Court held that cricket matches should start at 9 am.`
  scored `0.25` against the Bombay High Court holding because `Bombay` was the
  only shared term.
- `CESTAT increased the customs duty by 20 percent.` scored `0.20` against the
  CESTAT circular because `CESTAT` was the only shared term.

Both sentences are unrelated to the cited text. A lawyer would not want either
one marked as supported.

Fix: `support_evidence()` now requires at least two shared content terms before
it returns a non-zero score. The score is the same ratio as before, but a pair
with one shared term returns `0.0`. Both examples now return `0.0` and the
receipt marks them weak. This trades some recall for precision, which is the
right direction for a triage flag: a weak sentence gets read, a false
"supported" can be missed.

Added `test_single_shared_entity_is_not_support`.

### Bug: MANU citations were not extracted

The extractor handled SCC, SCR, SCC OnLine, INSC, AIR and High Court neutral
citations, but not Manupatra citations such as `MANU/SC/1234/2026`. Added the
pattern and a normalization rule (`2026|MANU|SC|1234`), plus extraction and
normalization tests.

### Benchmark

Added `benchmark/cases.json`, a hand-written set of known-answer fixtures, and
`benchmark/run_benchmark.py`, which writes `benchmark/results.json` and
`benchmark/RESULTS.md`. The gate covers:

- 20 citation extraction fixtures, including 8 negative cases;
- 9 verification fixtures, including a synthetic citation, a near-miss number,
  a wrong court, a wrong year and a wrong reporter;
- 12 support fixtures, including the two single-term traps above;
- 10 receipt mutations, including payload edits and structural corruption;
- 1 ambiguity fixture built from a duplicate citation;
- a two-run determinism check.

The benchmark also records three probes that v1 fails: a semantic paraphrase,
a citation split across a line break, and an OCR'd year (`2O26`). Those are
reported separately and are not part of the gate. They are the reason the
README says the support score is a triage signal and not entailment.

### What is still missing

- The corpus has three records. It proves the receipt format and the checks,
  not coverage of Indian case law.
- Support scoring is lexical. It will miss paraphrases and can still be fooled
  by shared topic vocabulary.
- Citation extraction does not yet normalize PDF line breaks or OCR errors.
- There is no first-party GitHub Actions workflow in the repo yet. The local
  `gh` token does not have the `workflow` scope, so a pushed workflow file is
  rejected. The README includes a sample workflow that users can add to their
  own repositories.
- There is no Docker image yet.

### Demo video

The first cut was a motion-graphics explainer with a synthetic voice. It showed
the claims but not the tool running. I replaced it with a screen recording of the
actual CLI, then extended that recording after comparing it with the Innodata
finalists, whose demos were three to nine minutes and showed the failure cases,
not just the happy path.

The current cut is 87 seconds, in five segments: the failing draft and exit code
1, a valid receipt hash, the same receipt after one field is edited (invalid,
exit code 1), the clean draft and exit code 0, the MCP tool called over the stdio
transport, and the benchmark gate. The commands and output are real; the exit
codes are the ones the CLI returns. The title cards and caption strips are
static, and there is no voice-over.

Adding the receipt check also exposed a gap: `verify_receipt` existed as a
library function and an MCP tool, but not as a CLI command. There is now a
`praman verify-receipt` command and two tests, so the tamper check in the video
is a command a reviewer can run.

The research video was retired for the same reason. It had been rendered from
the six-page deck and still showed the old cover badge and `01/06` numbering.
Challenge 01 is carried by the nine-page PDF instead of a synthetic-voice cut.

I also fixed the site cover card, which showed `PASS` beside a not-found
citation and weak support. It now shows `FAIL`, and the hash is labelled as the
draft hash rather than the receipt hash.

### Browser demo

Comparing with the Innodata finalists exposed a gap: twelve of thirteen had a
live endpoint. Praman had a video and a repo. A hosted server would add an
attack surface and an API bill I cannot maintain for a judging window, so I
tried a different route: compile the existing Python package to WebAssembly
with Pyodide and run the real verifier in the page.

`docs/try.html` loads Pyodide from jsDelivr, installs the wheel built from this
tree, reads `docs/corpus.json`, and calls `verify_draft` and `build_receipt` in
the browser. The draft never leaves the tab. The default sample returns four
citations, three verified, one not found, one weak support and `FAIL`; the
clean sample returns `PASS`. A button changes one case title and calls
`verify_receipt`, which returns invalid and shows the claimed and computed
hashes. That is the same function the CLI and MCP server use.

The first check looked broken: a headless Chrome screenshot showed
"Loading the Praman wheel…" forever. The runtime was still fetching; Chrome's
virtual-time budget does not wait for real network and WebAssembly work. Driving
the page through the DevTools protocol and waiting for the status text showed it
had worked all along. The lesson is not to trust a screenshot taken with a
timeout as a failure signal.

The wheel and corpus are committed next to `try.html` so the page has no build
step at deploy time. `make browser` regenerates both, and
`docs/evidence/browser-demo-*.png` records the passing and tampered states. This
is still not a hosted API: it is a client-side demo with a three-case corpus.
The README says so.
