from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_benchmark():
    path = ROOT / "benchmark" / "run_benchmark.py"
    spec = importlib.util.spec_from_file_location("praman_benchmark", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class BenchmarkGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.benchmark = _load_benchmark()
        cls.fixtures = json.loads((ROOT / "benchmark" / "cases.json").read_text(encoding="utf-8"))
        cls.thresholds = json.loads(
            (ROOT / "benchmark" / "thresholds.json").read_text(encoding="utf-8")
        )
        cls.corpus = cls.benchmark.Corpus.load(ROOT / "corpus" / "index.json")
        cls.results = {
            "extraction": cls.benchmark.run_extraction(cls.fixtures),
            "verification": cls.benchmark.run_verification(cls.fixtures, cls.corpus),
            "support": cls.benchmark.run_support(cls.fixtures, cls.corpus),
            "tamper": cls.benchmark.run_tamper(cls.fixtures, cls.corpus),
            "ambiguity": cls.benchmark.run_ambiguity(cls.fixtures, cls.corpus),
            "determinism": cls.benchmark.run_determinism(cls.fixtures, cls.corpus),
        }

    def test_gate_passes(self):
        failures = self.benchmark.evaluate_gate(self.results, self.thresholds)
        self.assertEqual(failures, [])

    def test_no_verification_false_accepts(self):
        self.assertEqual(self.results["verification"]["false_accepts"], 0)

    def test_no_support_false_positives(self):
        self.assertEqual(self.results["support"]["false_supported"], 0)

    def test_tampering_is_rejected(self):
        self.assertTrue(self.results["tamper"]["baseline_valid"])
        self.assertEqual(self.results["tamper"]["rejection_rate"], 1.0)

    def test_probes_are_recorded(self):
        probes = self.benchmark.run_probes(self.fixtures, self.corpus)
        self.assertEqual({probe["id"] for probe in probes}, {"paraphrase", "citation-line-break", "ocr-year"})


if __name__ == "__main__":
    unittest.main()
