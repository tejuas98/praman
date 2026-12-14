from __future__ import annotations

import re
from dataclasses import dataclass

from .citations import extract_citations
from .corpus import Corpus
from .models import Check

_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "but", "by", "for",
    "from", "has", "have", "he", "her", "his", "in", "is", "it", "its",
    "of", "on", "or", "that", "the", "their", "there", "these", "this",
    "to", "was", "were", "which", "who", "will", "with", "would", "also",
    "can", "could", "may", "might", "must", "not", "shall", "should",
    "under", "over", "into", "than", "then", "such", "any", "all", "been",
    "advocate", "court", "judgment", "judgement", "case", "held", "observed",
    "para", "paragraph", "honble", "hon", "ble", "supreme", "high",
}


def _content_tokens(text: str) -> set[str]:
    words = re.findall(r"[a-z]{3,}", text.lower())
    return {w for w in words if w not in _STOPWORDS}


def support_score(sentence: str, holding: str) -> float:
    """Heuristic lexical support score in [0, 1].

    This is deliberately simple and explainable: it measures how much of the
    cited sentence's content vocabulary appears in the case's holding summary.
    It is a triage signal, not a substitute for a lawyer reading the judgment.
    """
    if not sentence or not holding:
        return 0.0
    a = _content_tokens(sentence)
    b = _content_tokens(holding)
    if not a or not b:
        return 0.0
    return len(a & b) / len(a)


@dataclass
class VerificationSummary:
    citations: int
    verified: int
    not_found: int
    ambiguous: int
    weak_support: int
    status: str

    def to_dict(self) -> dict:
        return {
            "citations": self.citations,
            "verified": self.verified,
            "not_found": self.not_found,
            "ambiguous": self.ambiguous,
            "weak_support": self.weak_support,
            "status": self.status,
        }


def verify_draft(text: str, corpus: Corpus, min_support: float = 0.18) -> tuple[list[Check], VerificationSummary]:
    checks: list[Check] = []
    for citation in extract_citations(text):
        case, ambiguous = corpus.lookup(citation.normalized)
        if ambiguous:
            checks.append(Check(citation=citation, status="ambiguous", notes=["Citation maps to more than one case."]))
            continue
        if case is None:
            checks.append(
                Check(
                    citation=citation,
                    status="not_found",
                    notes=["No matching case in the verification corpus."],
                )
            )
            continue

        score = support_score(citation.sentence, case.holding)
        support_status = "supported" if score >= min_support else "weak"
        notes: list[str] = []
        if support_status == "weak":
            notes.append("The cited sentence shares little vocabulary with the case holding. Read the cited paragraph before filing.")
        checks.append(
            Check(
                citation=citation,
                status="verified",
                case=case,
                metadata_match=True,
                support_score=score,
                support_status=support_status,
                notes=notes,
            )
        )

    verified = sum(1 for c in checks if c.status == "verified")
    not_found = sum(1 for c in checks if c.status == "not_found")
    ambiguous = sum(1 for c in checks if c.status == "ambiguous")
    weak = sum(1 for c in checks if c.support_status == "weak")
    status = "PASS" if checks and not_found == 0 and ambiguous == 0 else "FAIL"
    if not checks:
        status = "EMPTY"
    return checks, VerificationSummary(
        citations=len(checks),
        verified=verified,
        not_found=not_found,
        ambiguous=ambiguous,
        weak_support=weak,
        status=status,
    )
