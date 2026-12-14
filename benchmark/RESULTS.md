# Praman benchmark results

Generated: 2026-12-14T16:23:33Z  
Python: 3.14.3  
Corpus: Praman demo corpus (India, 2026) (3 cases)  
Gate: **PASS**

| Dimension | Result | Fixtures |
|---|---:|---:|
| Extraction F1 | 100.00% | 20 |
| Verification case accuracy | 100.00% | 9 |
| Support accuracy | 100.00% | 12 |
| Tamper rejection | 100.00% | 10 |
| Ambiguity detection | 100.00% | 1 |

The fixtures are committed in `benchmark/cases.json`. They are hand-written
known-answer cases for the deterministic path, not a random sample of Indian
judgments. A passing gate means the mechanism behaves as specified on these
fixtures; it does not mean Praman is a complete citator.

## Reproduce

```bash
python benchmark/run_benchmark.py
```

`benchmark/results.json` contains the machine-readable result, including the
failure list. The benchmark uses only the Python standard library.

## Known probes (not gated)

These inputs are deliberately hard. They are recorded so the headline numbers
are not read as general accuracy; they are the roadmap, not a pass.

| Probe | Kind | Detected | Why it is here |
|---|---|---:|---|
| `paraphrase` | support | False | Semantically supported by the holding, but shares little vocabulary with it. |
| `citation-line-break` | extraction | False | Reporter split across a line break. |
| `ocr-year` | extraction | False | OCR substituted the letter O for zero. |

