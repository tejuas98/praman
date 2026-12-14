from __future__ import annotations

import json
from pathlib import Path

from .citations import normalize_citation
from .models import CaseRecord


class Corpus:
    """A small, local case corpus used for deterministic verification."""

    def __init__(self, name: str, cases: list[CaseRecord]):
        self.name = name
        self.cases = cases
        self._by_citation: dict[str, CaseRecord] = {}
        self._duplicates: set[str] = set()
        for case in cases:
            for citation in case.citations:
                key = normalize_citation(citation)
                if key in self._by_citation and self._by_citation[key] != case:
                    self._duplicates.add(key)
                else:
                    self._by_citation[key] = case

    @classmethod
    def load(cls, path: str | Path) -> "Corpus":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        cases = [
            CaseRecord(
                id=item["id"],
                title=item["title"],
                court=item["court"],
                year=int(item["year"]),
                citations=tuple(item.get("citations", [])),
                holding=item.get("holding", ""),
                source_url=item.get("source_url", ""),
            )
            for item in data.get("cases", [])
        ]
        return cls(name=data.get("name", "local corpus"), cases=cases)

    def lookup(self, normalized: str) -> tuple[CaseRecord | None, bool]:
        """Return (case, ambiguous)."""
        return self._by_citation.get(normalized), normalized in self._duplicates

    def __len__(self) -> int:
        return len(self.cases)
