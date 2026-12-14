from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class CaseRecord:
    """A single case in the local verification corpus."""

    id: str
    title: str
    court: str
    year: int
    citations: tuple[str, ...]
    holding: str
    source_url: str = ""

    @property
    def primary_citation(self) -> str:
        return self.citations[0] if self.citations else self.id


@dataclass
class Citation:
    """A citation found in a draft, plus the sentence that contains it."""

    raw: str
    normalized: str
    start: int
    end: int
    sentence: str


@dataclass
class Check:
    """The verification result for one citation occurrence."""

    citation: Citation
    status: str  # verified | not_found | ambiguous
    case: CaseRecord | None = None
    metadata_match: bool = False
    support_score: float = 0.0
    support_overlap: int = 0
    support_status: str = "not_checked"  # supported | weak | not_checked
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "citation": self.citation.raw,
            "normalized": self.citation.normalized,
            "status": self.status,
            "sentence": self.citation.sentence,
            "case": (
                {
                    "id": self.case.id,
                    "title": self.case.title,
                    "court": self.case.court,
                    "year": self.case.year,
                    "citation": self.case.primary_citation,
                    "source_url": self.case.source_url,
                }
                if self.case
                else None
            ),
            "metadata_match": self.metadata_match,
            "support": {
                "score": round(self.support_score, 4),
                "shared_terms": self.support_overlap,
                "status": self.support_status,
            },
            "notes": self.notes,
        }
