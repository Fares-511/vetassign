"""Deterministic academic citation and reference-list formatter."""

from __future__ import annotations

import re
from typing import Dict, List, Tuple

from app.models.schemas import Citation, CitationMode, GeneratedSection

CITE_TOKEN_RE = re.compile(r"\[CITE:([0-9,\s]+)\]")
NUMBERED_CITE_RE = re.compile(r"\s*\[(?:\d+(?:\s*[-–,]\s*\d+)*)\]")
# Strip parenthetical author-year citations like (Smith, 2021), (Carter 2022), or (Ali et al., 2023; Khan & Roy, 2020)
AUTHOR_YEAR_PAREN_RE = re.compile(
    r"\s*\((?:[A-Z][A-Za-z'\-]+(?:\s+(?:et\s+al\.?|&|and)\s+[A-Z][A-Za-z'\-]+|\s+et\s+al\.?)?(?:,\s*|\s+)(?:19|20)\d{2}[a-z]?(?:\s*;\s*[A-Z][A-Za-z'\-]+(?:\s+(?:et\s+al\.?|&|and)\s+[A-Z][A-Za-z'\-]+|\s+et\s+al\.?)?(?:,\s*|\s+)(?:19|20)\d{2}[a-z]?)*)\)"
)


def _first_surname(author_name: str) -> str:
    parts = author_name.strip().split()
    if not parts:
        return "Anonymous"
    # PubMed authors are formatted "Surname Initials" (e.g. "Smith JA")
    if len(parts) >= 2 and len(parts[-1]) <= 3 and parts[-1].isupper():
        return " ".join(parts[:-1])
    return parts[0].rstrip(",")


def _apa_in_text_label(citation: Citation) -> str:
    year_str = str(citation.year) if citation.year else "n.d."
    authors = citation.authors
    if not authors:
        short_title = " ".join(citation.title.split()[:3])
        return f'("{short_title}", {year_str})'
    if len(authors) == 1:
        return f"({_first_surname(authors[0])}, {year_str})"
    if len(authors) == 2:
        return f"({_first_surname(authors[0])} & {_first_surname(authors[1])}, {year_str})"
    return f"({_first_surname(authors[0])} et al., {year_str})"


def _format_apa_authors(authors: list[str]) -> str:
    if not authors:
        return "Unknown Author."
    formatted: list[str] = []
    for raw in authors[:20]:
        parts = raw.strip().split()
        if len(parts) >= 2 and len(parts[-1]) <= 4 and parts[-1].isalpha():
            surname = " ".join(parts[:-1])
            initials = ". ".join(list(parts[-1].upper())) + "."
            formatted.append(f"{surname}, {initials}")
        else:
            formatted.append(raw.strip())

    if len(formatted) == 1:
        return formatted[0]
    if len(formatted) <= 20:
        return ", ".join(formatted[:-1]) + ", & " + formatted[-1]
    return ", ".join(formatted[:19]) + ", ... " + formatted[-1]


def format_apa_reference(citation: Citation) -> str:
    """Format a verified Citation in APA 7th edition style."""
    authors_str = _format_apa_authors(citation.authors)
    year_str = f"({citation.year})" if citation.year else "(n.d.)"
    title_str = citation.title.rstrip(".") + "."
    journal_part = citation.journal.strip()
    vol_issue = ""
    if citation.volume:
        vol_issue = f", {citation.volume}"
        if citation.issue:
            vol_issue += f"({citation.issue})"
    pages_part = f", {citation.pages}" if citation.pages else ""
    source_tail = f"https://doi.org/{citation.doi}" if citation.doi else citation.url
    return f"{authors_str} {year_str}. {title_str} {journal_part}{vol_issue}{pages_part}. {source_tail}".strip()


def format_vancouver_reference(citation: Citation, number: int) -> str:
    """Format a verified Citation in numbered Vancouver biomedical style."""
    authors = citation.authors[:6]
    if len(citation.authors) > 6:
        authors_str = ", ".join(authors) + ", et al."
    elif authors:
        authors_str = ", ".join(authors) + "."
    else:
        authors_str = "Anonymous."

    title_str = citation.title.rstrip(".") + "."
    year_str = str(citation.year) if citation.year else "n.d."
    vol_issue = citation.volume
    if citation.issue:
        vol_issue += f"({citation.issue})"
    pages_str = f":{citation.pages}" if citation.pages else ""
    pub_block = f"{citation.journal}. {year_str}"
    if vol_issue or pages_str:
        pub_block += f";{vol_issue}{pages_str}"
    pub_block += "."

    ids: list[str] = []
    if citation.doi:
        ids.append(f"doi:{citation.doi}")
    if citation.pmid:
        ids.append(f"PMID: {citation.pmid}")
    elif not citation.doi:
        ids.append(citation.url)

    return f"{number}. {authors_str} {title_str} {pub_block} {' '.join(ids)}".strip()


def _cleanup_punctuation(text: str) -> str:
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"\s+([.,;:!?])", r"\1", text)
    return text.strip()


class CitationFormatter:
    """Enforces references_only, apa_in_text, or vancouver_in_text deterministically."""

    @staticmethod
    def apply_mode(
        sections: list[GeneratedSection],
        citations: list[Citation],
        mode: CitationMode,
    ) -> Tuple[list[GeneratedSection], List[str]]:
        selected = [c for c in citations if c.selected]
        if not selected:
            selected = list(citations)

        by_index: Dict[int, Citation] = {c.index: c for c in selected}

        # Track order of appearance for Vancouver numbering
        vancouver_order: list[int] = []

        def _extract_valid_indices(match: re.Match[str]) -> list[int]:
            nums = [int(n.strip()) for n in match.group(1).split(",") if n.strip().isdigit()]
            return [n for n in nums if n in by_index]

        if mode == "vancouver_in_text":
            for sec in sections:
                all_paras = list(sec.paragraphs)
                for sub in sec.subsections:
                    all_paras.extend(sub.paragraphs)
                for p in all_paras:
                    for m in CITE_TOKEN_RE.finditer(p):
                        for idx in _extract_valid_indices(m):
                            if idx not in vancouver_order:
                                vancouver_order.append(idx)
            # Include any remaining selected citations at the end of References
            for c in selected:
                if c.index not in vancouver_order:
                    vancouver_order.append(c.index)
            vancouver_map = {orig_idx: pos for pos, orig_idx in enumerate(vancouver_order, start=1)}
        else:
            vancouver_map = {}

        def _transform_paragraph(paragraph: str) -> str:
            text = paragraph

            if mode == "references_only":
                text = CITE_TOKEN_RE.sub("", text)
                text = NUMBERED_CITE_RE.sub("", text)
                text = AUTHOR_YEAR_PAREN_RE.sub("", text)
                return _cleanup_punctuation(text)

            if mode == "apa_in_text":
                def replace_apa(m: re.Match[str]) -> str:
                    valid_ids = _extract_valid_indices(m)
                    if not valid_ids:
                        return ""
                    if len(valid_ids) == 1:
                        return _apa_in_text_label(by_index[valid_ids[0]])
                    inner = "; ".join(
                        _apa_in_text_label(by_index[i]).strip("()") for i in valid_ids
                    )
                    return f"({inner})"

                text = NUMBERED_CITE_RE.sub("", text)
                text = CITE_TOKEN_RE.sub(replace_apa, text)
                return _cleanup_punctuation(text)

            # vancouver_in_text
            def replace_van(m: re.Match[str]) -> str:
                valid_ids = _extract_valid_indices(m)
                if not valid_ids:
                    return ""
                nums = sorted({vancouver_map[i] for i in valid_ids if i in vancouver_map})
                return "[" + ", ".join(str(n) for n in nums) + "]"

            text = AUTHOR_YEAR_PAREN_RE.sub("", text)
            text = NUMBERED_CITE_RE.sub("", text)
            text = CITE_TOKEN_RE.sub(replace_van, text)
            # Merge adjacent [1] [2] -> [1, 2]
            text = re.sub(r"\[(\d+)\]\s*\[(\d+)\]", r"[\1, \2]", text)
            return _cleanup_punctuation(text)

        updated_sections: list[GeneratedSection] = []
        for sec in sections:
            new_paras = [_transform_paragraph(p) for p in sec.paragraphs if _transform_paragraph(p)]
            new_subs = []
            for sub in sec.subsections:
                sub_paras = [
                    _transform_paragraph(p) for p in sub.paragraphs if _transform_paragraph(p)
                ]
                if sub_paras:
                    new_subs.append(sub.model_copy(update={"paragraphs": sub_paras}))

            wc = sum(len(p.split()) for p in new_paras) + sum(
                len(p.split()) for s in new_subs for p in s.paragraphs
            )
            updated_sections.append(
                sec.model_copy(
                    update={"paragraphs": new_paras, "subsections": new_subs, "word_count": wc}
                )
            )

        if mode == "vancouver_in_text":
            formatted_refs = [
                format_vancouver_reference(by_index[orig_idx], pos)
                for pos, orig_idx in enumerate(vancouver_order, start=1)
                if orig_idx in by_index
            ]
        else:
            # APA alphabetical reference list (used for both apa_in_text and references_only)
            sorted_cits = sorted(
                selected,
                key=lambda c: (
                    _first_surname(c.authors[0]).lower() if c.authors else c.title.lower(),
                    c.year or 9999,
                ),
            )
            formatted_refs = [format_apa_reference(c) for c in sorted_cits]

        return updated_sections, formatted_refs
