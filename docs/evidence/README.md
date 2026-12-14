# Captured transcripts

These are terminal transcripts from the Praman tree, kept so a reviewer can
compare a local run with the claims in the README and the submission.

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
