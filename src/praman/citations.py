from __future__ import annotations

import re
from .models import Citation

_YEAR = r"(?:19|20)\d{2}"
_COURT = (
    r"(?:SC|Bom|Del|Mad|Cal|Ker|All|Kar|Guj|Raj|MP|Pat|Ori|Gau|P&H|"
    r"Tel|AP|Jhar|Chh|Utr|HP|J&K|Man|Tri|Meg|Nag|Sik|Miz|Aru)"
)

_PATTERNS = [
    # MANU/SC/1234/2026 (Manupatra)
    rf"MANU\s*/\s*[A-Z]{{2,4}}\s*/\s*\d{{1,6}}\s*/\s*{_YEAR}",
    # (2026) 3 SCC 123 / [2026] 3 SCR 45
    rf"\(\s*{_YEAR}\s*\)\s*\d+\s*(?:SCC|SCR)\s+\d+",
    rf"\[\s*{_YEAR}\s*\]\s*\d+\s*(?:SCC|SCR)\s+\d+",
    # 2026 SCC OnLine SC 123
    rf"{_YEAR}\s*SCC\s*OnLine\s*{_COURT}\s+\d+",
    # 2026 INSC 668
    rf"{_YEAR}\s+INSC\s+\d+",
    # AIR 2026 SC 123
    rf"AIR\s+{_YEAR}\s+{_COURT}\s+\d+",
    # 2026:BHC-AS:827
    rf"{_YEAR}\s*:\s*[A-Z]{{2,6}}(?:\s*-\s*[A-Z]{{2,6}})?\s*:\s*\d+",
]

CITATION_RE = re.compile("|".join(f"(?:{p})" for p in _PATTERNS), re.IGNORECASE)


def normalize_citation(raw: str) -> str:
    """Return a stable, comparable key for an Indian case citation.

    Examples:
        "(2026) 3 SCC 123"        -> "2026|3|SCC|123"
        "2026 SCC OnLine SC 123"  -> "2026|SCCONLINE|SC|123"
        "2026 INSC 668"           -> "2026|INSC|668"
        "2026:BHC-AS:827"         -> "2026|BHC|AS|827"
        "MANU/SC/1234/2026"       -> "2026|MANU|SC|1234"
    """
    manu = re.fullmatch(
        rf"\s*MANU\s*/\s*([A-Z]{{2,4}})\s*/\s*(\d{{1,6}})\s*/\s*({_YEAR})\s*",
        raw,
        re.IGNORECASE,
    )
    if manu:
        return f"{manu.group(3)}|MANU|{manu.group(1).upper()}|{manu.group(2)}"
    s = raw.strip().upper()
    s = s.replace("(", " ").replace(")", " ").replace("[", " ").replace("]", " ")
    s = s.replace(":", " ").replace("-", " ").replace("/", " ")
    s = re.sub(r"\s+", " ", s).strip()
    # Keep reporter names together so "SCC OnLine" is one token.
    s = re.sub(r"\bSCC\s+ONLINE\b", "SCCONLINE", s)
    s = re.sub(r"\s+", " ", s).strip()
    return "|".join(s.split(" "))


_ABBREVIATIONS = {
    "v", "vs", "no", "ltd", "co", "mr", "mrs", "ms", "dr", "hon", "ble",
    "sc", "scc", "inc", "corp", "govt", "etc", "pp", "para", "sec", "art",
}


def _sentence_around(text: str, start: int, end: int) -> str:
    """Return the paragraph containing the citation.

    Legal drafts often use abbreviations ("v.", "Ltd.", "No.") that defeat naive
    sentence splitting. The paragraph is therefore the safer unit for a
    human-readable receipt. Very long paragraphs are trimmed to the sentence
    containing the citation.
    """
    para_start = text.rfind("\n\n", 0, start)
    para_start = 0 if para_start == -1 else para_start + 2
    para_end = text.find("\n\n", end)
    para_end = len(text) if para_end == -1 else para_end
    paragraph = text[para_start:para_end].strip()
    if len(paragraph) <= 800:
        return re.sub(r"\s+", " ", paragraph)

    # Long paragraph: find sentence boundaries, skipping common abbreviations.
    boundaries = [0]
    for match in re.finditer(r"[.!?](?=\s+(?:[A-Z(]|$))", paragraph):
        before = paragraph[max(0, match.start() - 15) : match.start() + 1]
        word = re.search(r"([A-Za-z]+)\.$", before)
        if word and word.group(1).lower() in _ABBREVIATIONS:
            continue
        boundaries.append(match.end())
    boundaries.append(len(paragraph))
    for left, right in zip(boundaries, boundaries[1:]):
        if left <= start - para_start <= right:
            return re.sub(r"\s+", " ", paragraph[left:right].strip())
    return re.sub(r"\s+", " ", paragraph[:800])


def extract_citations(text: str) -> list[Citation]:
    """Extract Indian case citations with their surrounding sentence."""
    out: list[Citation] = []
    seen: set[tuple[str, int]] = set()
    for match in CITATION_RE.finditer(text):
        raw = match.group(0).strip()
        key = (raw, match.start())
        if key in seen:
            continue
        seen.add(key)
        out.append(
            Citation(
                raw=raw,
                normalized=normalize_citation(raw),
                start=match.start(),
                end=match.end(),
                sentence=_sentence_around(text, match.start(), match.end()),
            )
        )
    return out
