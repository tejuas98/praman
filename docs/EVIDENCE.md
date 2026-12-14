# Evidence

This file lists what a reviewer can check without trusting the README.

## 1. Clean install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
praman demo
```

Expected: the demo prints three verified citations, one not found, one weak
support, and `Status: FAIL`. It writes `receipts/demo.receipt.json` and
`receipts/demo.receipt.html`.

`praman check ... --fail-on-unverified` returns exit code 1 on that draft and
exit code 0 on `samples/draft_clean.md`. `praman demo --fail-on-unverified` does
the same for the bundled demo.

A receipt can be checked after it changes hands:

```bash
praman verify-receipt receipts/demo.receipt.json
```

It returns 0 when the canonical payload still matches the stored SHA-256 and 1
after any field is edited. `tests/test_cli.py` covers both paths.

## 2. Tests

```bash
python -m unittest discover -s tests -v
```

25 tests pass with the MCP extra installed. Without the extra, the test module
that imports `mcp` skips as one module and the other 18 tests pass. The suite
includes regression tests for the support-scoring bug, MANU citation extraction,
and receipt tampering.

## 3. Benchmark

```bash
python benchmark/run_benchmark.py
```

It writes `benchmark/results.json` and `benchmark/RESULTS.md`, then exits 0
only if every threshold passes.

Current fixture counts:

| Check | Fixtures | Result |
|---|---:|---:|
| Citation extraction | 20 | 100.00% F1 |
| Verification | 9 | 100.00% case accuracy |
| Support triage | 12 | 100.00% accuracy |
| Receipt tampering | 10 | 100.00% rejected |
| Ambiguous citation | 1 | 100.00% detected |

These are conformance fixtures written with known answers. They are not a
random sample of Indian judgments, and the 100% figures are not field accuracy.

The benchmark records three probes that fail:

- a semantic paraphrase with little lexical overlap;
- a citation split across a line break;
- an OCR'd year (`2O26` instead of `2026`).

See the "Known probes" table in `benchmark/RESULTS.md`.

## 4. The bug the benchmark caught

The first support scorer divided shared terms by the length of the sentence.
A single shared court name could therefore look like support.

| Sentence | Before | After |
|---|---:|---:|
| `The Bombay High Court held that cricket matches should start at 9 am.` | 0.25 | 0.00 |
| `CESTAT increased the customs duty by 20 percent.` | 0.20 | 0.00 |

The fix requires at least two shared content terms before the score is
non-zero. `test_single_shared_entity_is_not_support` locks it in. The tradeoff
is documented: some genuine one-term sentences will now be marked weak, which
is the safer error for a triage flag.

## 5. Tamper test

Build a receipt, edit one field, and recompute:

```bash
python - <<'PY'
import json, sys
sys.path.insert(0, "src")
from praman.receipt import verify_receipt
receipt = json.load(open("receipts/demo.receipt.json"))
print("untouched:", verify_receipt(receipt)["valid"])
receipt["summary"]["verified"] = 99
print("edited:  ", verify_receipt(receipt)["valid"])
PY
```

Expected: `untouched: True`, `edited: False`. Ten committed mutations are
covered by the benchmark, including payload edits and missing-field cases.

## 6. MCP

```bash
pip install -e ".[mcp]"
python -m unittest tests.test_mcp_server -v
```

The server registers four tools. The tests call each one and check that an
untampered receipt validates and a tampered one does not. The compatibility
shim imports `FastMCP` on `mcp` 1.x and `MCPServer` on 2.x.

## 7. Irys Stateful Swarms bridge

```bash
python integrations/irys-stateful-swarms/verify_swarm_output.py \
    samples/draft_with_fake_citation.md \
    --out-dir /tmp/praman-integration
```

Expected: a JSON receipt, an HTML report, and a `*.blackboard-entries.json`
file. The bridge is optional and has no runtime dependency on the Irys
repository.

## 8. Demo video

<https://tejuas98.github.io/praman/praman-demo-v4.mp4> — 87 seconds, 1440×902,
H.264, silent. Five real terminal runs: the failing draft and exit code 1, a
valid receipt hash, the same receipt after a one-field edit (invalid, exit code
1), the clean draft and exit code 0, the receipt tool called over the MCP stdio
transport, and the benchmark gate.

The recording was made with VHS from a real terminal run. There is no synthetic
voice and no mock terminal; the commands, output and exit codes are the ones in
the video. The earlier narrated cut, the six-page research video and the
38-second clip have been removed from the site.

## 9. Browser demo

<https://tejuas98.github.io/praman/try.html> runs the same package through
Pyodide, with no server in the loop. Open it, wait for `Ready`, and check:

1. The default failing sample: 4 citations, 3 verified, 1 not found, 1 weak
   support, `FAIL`.
2. `Clean sample`: 2 citations, 2 verified, `PASS`.
3. `Change one title`: the receipt hash banner turns `INVALID` and shows the
   claimed and computed SHA-256 prefixes.

`docs/evidence/browser-demo-valid.png` and
`docs/evidence/browser-demo-tampered.png` are screenshots of steps 1 and 3.
The page installs the wheel in `docs/`, reads `docs/corpus.json`, and never
sends the draft anywhere. `make browser` rebuilds the wheel and corpus from
this tree.

This is a client-side demo, not a hosted API. The first load downloads about
10 MB of Python runtime, and the corpus still has three records.

## 10. Captured transcripts

`docs/evidence/` has terminal transcripts from this tree:

- `clean-install.log` — a fresh clone without the MCP extra: demo, receipt
  check, 19 tests (one module skip), benchmark.
- `clean-install-mcp.log` — the MCP extra installed: the stdio example and 25
  tests.
- `demo.log` — the demo and its exit code.
- `tests-mcp.log` — the full suite with the MCP extra.
- `benchmark.log` — the benchmark gate and fixture counts.
- `receipt-tamper.log` — a valid receipt, one edited field, and exit code 1.

They are text, not screenshots, so a reviewer can diff them against a local run.

## 11. What is not claimed

- Praman is not a complete citator. The bundled corpus has three records.
- A verified citation is not proof that the cited paragraph supports the
  proposition. The support score is a lexical triage signal.
- Praman is not legal advice.
- The Irys integration is optional. Praman does not claim a hard dependency on
  Irys Stateful Swarms.
- The benchmark's 100% figures are conformance results, not an estimate of
  accuracy on real Indian case law.
