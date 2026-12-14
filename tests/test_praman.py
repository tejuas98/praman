from __future__ import annotations

import json
import unittest
from pathlib import Path

from praman.citations import extract_citations, normalize_citation
from praman.corpus import Corpus
from praman.receipt import build_receipt, verify_receipt
from praman.verify import support_evidence, support_score, verify_draft

ROOT = Path(__file__).resolve().parents[1]


class CitationTests(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(normalize_citation("(2026) 3 SCC 123"), "2026|3|SCC|123")
        self.assertEqual(normalize_citation("2026 SCC OnLine SC 123"), "2026|SCCONLINE|SC|123")
        self.assertEqual(normalize_citation("2026 INSC 668"), "2026|INSC|668")
        self.assertEqual(normalize_citation("2026:BHC-AS:827"), "2026|BHC|AS|827")
        self.assertEqual(normalize_citation("MANU/SC/1234/2026"), "2026|MANU|SC|1234")

    def test_manu_extraction(self):
        citations = extract_citations("See MANU/SC/1234/2026.")
        self.assertEqual([citation.raw for citation in citations], ["MANU/SC/1234/2026"])

    def test_extract(self):
        text = (ROOT / "samples" / "draft_with_fake_citation.md").read_text(encoding="utf-8")
        citations = extract_citations(text)
        raw = [c.raw for c in citations]
        self.assertIn("2026 INSC 668", raw)
        self.assertIn("2026:BHC-AS:827", raw)
        self.assertIn("(2099) 9 SCC 481", raw)
        self.assertEqual(len(citations), 4)


class VerificationTests(unittest.TestCase):
    def setUp(self):
        self.corpus = Corpus.load(ROOT / "corpus" / "index.json")
        self.text = (ROOT / "samples" / "draft_with_fake_citation.md").read_text(encoding="utf-8")

    def test_corpus_loads(self):
        self.assertEqual(len(self.corpus), 3)

    def test_verify_summary(self):
        checks, summary = verify_draft(self.text, self.corpus)
        self.assertEqual(summary.citations, 4)
        self.assertEqual(summary.verified, 3)
        self.assertEqual(summary.not_found, 1)
        self.assertEqual(summary.status, "FAIL")
        self.assertEqual(summary.weak_support, 1)

    def test_support_score(self):
        self.assertGreater(
            support_score(
                "The Supreme Court adopted a zero-tolerance approach to unverified AI-generated judicial precedents.",
                self.corpus.cases[0].holding,
            ),
            0.3,
        )
        self.assertLess(
            support_score("AI may replace judges entirely by 2030.", self.corpus.cases[0].holding),
            0.1,
        )

    def test_single_shared_entity_is_not_support(self):
        score, shared = support_evidence(
            "The Bombay High Court held that cricket matches should start at 9 am.",
            self.corpus.cases[1].holding,
        )
        self.assertEqual(score, 0.0)
        self.assertEqual(shared, 1)

    def test_receipt_integrity_check(self):
        checks, summary = verify_draft(self.text, self.corpus)
        receipt = build_receipt(
            draft_path="samples/draft_with_fake_citation.md",
            draft_text=self.text,
            corpus=self.corpus,
            checks=checks,
            summary=summary,
            min_support=0.18,
        )
        self.assertTrue(verify_receipt(receipt)["valid"])
        receipt["summary"]["verified"] = 99
        self.assertFalse(verify_receipt(receipt)["valid"])

    def test_receipt_integrity(self):
        checks, summary = verify_draft(self.text, self.corpus)
        receipt = build_receipt(
            draft_path="samples/draft_with_fake_citation.md",
            draft_text=self.text,
            corpus=self.corpus,
            checks=checks,
            summary=summary,
            min_support=0.18,
        )
        payload = {k: v for k, v in receipt.items() if k != "integrity"}
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        import hashlib

        self.assertEqual(
            receipt["integrity"]["hash"],
            hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
        )


if __name__ == "__main__":
    unittest.main()
