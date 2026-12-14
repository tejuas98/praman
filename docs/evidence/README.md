# Captured evidence

These are terminal transcripts and browser screenshots from the Praman tree,
kept so a reviewer can compare a local run with the claims in the README and
the submission.

| File | Command | Result |
|---|---|---|
| `clean-install.log` | fresh clone, `pip install -e .`, demo, receipt, tests, benchmark | demo `FAIL` exit 1; 19 tests, 1 skip; gate `PASS` |
| `clean-install-mcp.log` | `pip install -e ".[mcp]"`, stdio example, tests | example `VALID`; 25 tests pass |
| `demo.log` | `praman demo --fail-on-unverified` | `Status: FAIL`, exit 1 |
| `tests-mcp.log` | `python -m unittest discover -s tests -v` with the MCP extra | 25 tests pass |
| `benchmark.log` | `python3 benchmark/run_benchmark.py` | gate `PASS`, fixture counts printed |
| `receipt-tamper.log` | `praman verify-receipt`, edit one title, verify again | valid, then invalid with exit 1 |

They were captured on macOS with Python 3.14. Run the commands from the
repository root after `pip install -e ".[mcp]"`. Without the MCP extra, the MCP
test module skips and the other 18 tests pass.

The clean-install logs were captured at commit `be0982f` and re-run at
`4dafb63` with the same results. Commits after `be0982f` changed docs, the
Makefile and the browser demo, not the verifier.

## Browser demo

| File | State |
|---|---|
| `browser-demo-valid.png` | `try.html`, failing sample: 4 citations, 3 verified, 1 not found, 1 weak, receipt hash valid |
| `browser-demo-tampered.png` | after `Change one title`: receipt hash invalid, claimed and computed SHA-256 prefixes shown |

Both are from the committed page and the wheel built by `make browser`. The
page runs the package in Pyodide; no server is involved.
