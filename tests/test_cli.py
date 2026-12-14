from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from praman.cli import main

ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def _run(self, draft: str, out_dir: str) -> int:
        with redirect_stdout(io.StringIO()):
            return main(
                [
                    "check",
                    str(ROOT / "samples" / draft),
                    "--corpus",
                    str(ROOT / "corpus" / "index.json"),
                    "--out",
                    str(Path(out_dir) / "receipt.json"),
                    "--fail-on-unverified",
                ]
            )

    def test_clean_draft_exits_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self._run("draft_clean.md", tmp), 0)
            self.assertTrue((Path(tmp) / "receipt.json").exists())

    def test_fake_citation_exits_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self._run("draft_with_fake_citation.md", tmp), 1)
            self.assertTrue((Path(tmp) / "receipt.json").exists())


if __name__ == "__main__":
    unittest.main()
