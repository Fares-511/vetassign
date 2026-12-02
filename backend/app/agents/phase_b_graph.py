"""Phase B LangGraph pipeline: Writer -> Reviewer & Formatter -> Document Builder."""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Awaitable, Callable, Optional

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from app.agents.state import PhaseBState
from app.config import Settings
from app.domain.departments import department_registry
from app.models.schemas import (
    AssignmentRequest,
    Citation,
    ComparisonTable,
    CuratedImage,
    GeneratedSection,
    GeneratedSubsection,
    JobRecord,
    OutlineSection,
)
from app.services.citation_formatter import CitationFormatter
from app.services.document_builder import DocumentBuilder
from app.services.llm_factory import LLMConfigurationError, LLMFactory
from app.services.pdf_builder import PDFBuilder

logger = logging.getLogger(__name__)

EmitFn = Callable[[str, str, str, int, Optional[dict[str, Any]]], Awaitable[None]]


class _SubsectionLLM(BaseModel):
    heading: str
    paragraphs: list[str] = Field(default_factory=list)


class _SectionWriteLLM(BaseModel):
    paragraphs: list[str] = Field(default_factory=list)
    subsections: list[_SubsectionLLM] = Field(default_factory=list)


class _TableLLM(BaseModel):
    title: str
    headers: list[str] = Field(default_factory=list)
    rows: list[list[str]] = Field(default_factory=list)
    footnote: Optional[str] = None


def _build_citations_context(citations: list[Citation]) -> str:
    if not citations:
        return "No external citations selected."
    lines: list[str] = []
    for c in citations:
        auth = ", ".join(c.authors[:3]) + (" et al." if len(c.authors) > 3 else "")
        abstract_snippet = (c.abstract or "Abstract unavailable; rely on verified title and journal scope.")[:650]
        lines.append(
            f"[CITE:{c.index}] {auth} ({c.year or 'n.d.'}) — \"{c.title}\" | {c.journal} "
            f"| PMID:{c.pmid or 'N/A'} | DOI:{c.doi or 'N/A'}\n"
            f"   Findings/Abstract: {abstract_snippet}"
        )
    return "\n\n".join(lines)


async def write_single_section(
    llm_factory: LLMFactory,
    req: AssignmentRequest,
    section_spec: OutlineSection,
    citations: list[Citation],
    instruction: Optional[str] = None,
) -> GeneratedSection:
    """Write one academic veterinary section strictly grounded in verified citations."""
    dept = department_registry.get(req.department)
    active_cits = [c for c in citations if c.selected] or list(citations)
    cit_context = _build_citations_context(active_cits)

    extra_note = f"\nUser Revision Instruction: {instruction}\n" if instruction else ""
    citation_instruction = (
        "Insert citation markers in the exact format [CITE:k] (using ONLY the integer IDs listed below) "
        "at the end of claims supported by that reference. Do NOT write author-year or [1] markers manually; "
        "only use [CITE:k] tokens."
    )

    system_prompt = (
        "You are an academic Professor of Veterinary Medicine authoring a rigorous university assignment. "
        "Write in formal veterinary academic English. Ground claims strictly in the provided verified "
        "PubMed/Europe PMC abstracts and established veterinary textbook principles. "
        "Return ONLY valid JSON."
    )
    user_prompt = f"""
Assignment Title: {req.title}
Department: {dept.name_en}
Department Style Focus: {dept.scientific_writing_focus}
Target Species: {", ".join(req.species)}

Section to Write: {section_spec.title}
Section Scope: {section_spec.description}
Target Length: ~{section_spec.target_words} words (write 2 to 4 substantive academic paragraphs, plus 1-2 brief subsections only if helpful).
{extra_note}
{citation_instruction}

Verified References Available:
{cit_context}

Return JSON with this exact schema:
{{
  "paragraphs": ["Detailed academic paragraph 1...", "Detailed academic paragraph 2..."],
  "subsections": [
    {{"heading": "Optional H2 Subheading", "paragraphs": ["Sub-paragraph..."]}}
  ]
}}
"""
    raw_out: _SectionWriteLLM = await llm_factory.ainvoke_json(
        system_prompt, user_prompt, schema_model=_SectionWriteLLM, temperature=0.35
    )

    paragraphs = [p.strip() for p in raw_out.paragraphs if p and p.strip()]
    subsections = [
        GeneratedSubsection(
            heading=sub.heading.strip(),
            paragraphs=[sp.strip() for sp in sub.paragraphs if sp and sp.strip()],
        )
        for sub in raw_out.subsections
        if sub.heading.strip() and any(sp.strip() for sp in sub.paragraphs)
    ]

    if not paragraphs and subsections:
        paragraphs = subsections[0].paragraphs
        subsections = subsections[1:]
    if not paragraphs:
        paragraphs = [
            f"This section examines {section_spec.title} within the context of {req.title} "
            f"across {', '.join(req.species)}."
        ]

    wc = sum(len(p.split()) for p in paragraphs) + sum(
        len(p.split()) for s in subsections for p in s.paragraphs
    )
    return GeneratedSection(
        id=section_spec.id,
        title=section_spec.title,
        paragraphs=paragraphs,
        subsections=subsections,
        word_count=wc,
        is_intro=section_spec.is_intro,
        is_principles=section_spec.is_principles,
    )


async def generate_department_comparison_table(
    llm_factory: LLMFactory,
    req: AssignmentRequest,
    outline: list[OutlineSection],
    citations: list[Citation],
) -> ComparisonTable:
    """Generate structured department-specific multi-species/clinical comparison table."""
    dept = department_registry.get(req.department)
    spec = dept.auto_table
    active_cits = [c for c in citations if c.selected] or list(citations)
    cit_context = _build_citations_context(active_cits[:6])

    # Determine valid placement section ID from approved outline
    section_ids = [s.id for s in outline]
    placement_id = spec.placement_section_id
    if placement_id not in section_ids:
        # Try fuzzy title match, else attach to penultimate or last non-intro section
        lower_target = placement_id.replace("_", " ")
        matched = next((s.id for s in outline if lower_target in s.title.lower()), None)
        if matched:
            placement_id = matched
        else:
            non_intro = [s.id for s in outline if not s.is_intro]
            placement_id = non_intro[-1] if non_intro else (section_ids[-1] if section_ids else "body")

    system_prompt = (
        "You are a veterinary academic data architect. Generate a structured, accurate, "
        "print-ready comparison table for a Veterinary Medicine assignment. Return ONLY valid JSON."
    )
    user_prompt = f"""
Assignment Title: {req.title}
Department: {dept.name_en}
Target Species: {", ".join(req.species)}
Required Table Type: {spec.title_template}
Suggested Columns: {spec.suggested_columns}
Table Guidance: {spec.guidance}

Reference Evidence:
{cit_context}

Rules:
1. Tailor columns cleanly to the target species and topic (4 or 5 concise columns).
2. Provide 4 to 6 dense, accurate veterinary rows (each row MUST have the exact same length as headers).
3. Keep each cell crisp (6 to 22 words) so it renders cleanly in Word and PDF tables.
4. Do NOT include [CITE:...] tokens inside table cells.

Return JSON:
{{
  "title": "Concise descriptive table title",
  "headers": ["Col 1", "Col 2", "Col 3", "Col 4"],
  "rows": [["...", "...", "...", "..."]],
  "footnote": "Brief explanatory veterinary footnote (or null)"
}}
"""
    tbl_out: _TableLLM = await llm_factory.ainvoke_json(
        system_prompt, user_prompt, schema_model=_TableLLM, temperature=0.2
    )

    headers = [h.strip() for h in tbl_out.headers if h.strip()] or spec.suggested_columns
    ncols = len(headers)
    norm_rows: list[list[str]] = []
    for row in tbl_out.rows:
        cleaned = [str(cell).strip() for cell in row[:ncols]]
        while len(cleaned) < ncols:
            cleaned.append("—")
        if any(cleaned):
            norm_rows.append(cleaned)

    return ComparisonTable(
        id=f"tbl_{dept.id}",
        title=tbl_out.title.strip() or spec.title_template,
        placement_section_id=placement_id,
        headers=headers,
        rows=norm_rows,
        footnote=tbl_out.footnote.strip() if tbl_out.footnote else None,
    )


def build_phase_b_graph(
    llm_factory: LLMFactory,
    document_builder: DocumentBuilder,
    pdf_builder: PDFBuilder,
    settings: Settings,
    emit: EmitFn,
):
    """Compile the Phase B StateGraph (Write -> Review/Format -> Build Files)."""

    async def writer_node(state: PhaseBState) -> PhaseBState:
        job_id = state["job_id"]
        req = state["request"]
        outline = state.get("outline", [])
        citations = state.get("citations", [])

        written_sections: list[GeneratedSection] = []
        total = max(len(outline), 1)

        for idx, sec_spec in enumerate(outline, start=1):
            progress = 10 + int((idx / float(total)) * 55)
            await emit(
                job_id,
                "progress",
                f"Writing section {idx} of {total}: {sec_spec.title}...",
                "writer",
                progress,
                {"section_index": idx, "section_total": total, "section_title": sec_spec.title},
            )
            generated = await write_single_section(llm_factory, req, sec_spec, citations)
            written_sections.append(generated)

        await emit(
            job_id,
            "progress",
            "Building comparative summary table...",
            "table",
            72,
        )
        tables: list[ComparisonTable] = []
        try:
            comp_table = await generate_department_comparison_table(
                llm_factory, req, outline, citations
            )
            if comp_table.rows:
                tables.append(comp_table)
        except LLMConfigurationError:
            raise
        except Exception as exc:
            logger.warning("Comparison table generation skipped due to error: %s", exc)

        return {"raw_sections": written_sections, "sections": written_sections, "tables": tables}

    async def reviewer_and_formatter_node(state: PhaseBState) -> PhaseBState:
        job_id = state["job_id"]
        req = state["request"]
        sections = state.get("sections", [])
        citations = state.get("citations", [])
        images = state.get("images", [])
        tables = state.get("tables", [])

        await emit(
            job_id,
            "progress",
            "Formatting references, figures, and page layout...",
            "reviewer",
            82,
        )

        formatted_sections, formatted_refs = CitationFormatter.apply_mode(
            sections, citations, req.formatting.citation_mode
        )

        # Normalize figure numbering across included images and validate section mappings
        valid_sec_ids = {s.id for s in formatted_sections}
        fallback_sec_id = next(
            (s.id for s in formatted_sections if not s.is_intro),
            formatted_sections[0].id if formatted_sections else "",
        )
        normalized_images: list[CuratedImage] = []
        fig_counter = 1
        for img in images:
            target_sec = img.section_id if img.section_id in valid_sec_ids else fallback_sec_id
            if img.included:
                normalized_images.append(
                    img.model_copy(
                        update={"figure_number": fig_counter, "section_id": target_sec}
                    )
                )
                fig_counter += 1
            else:
                normalized_images.append(img.model_copy(update={"section_id": target_sec}))

        # Validate table placement
        normalized_tables: list[ComparisonTable] = []
        for tbl in tables:
            target_sec = (
                tbl.placement_section_id
                if tbl.placement_section_id in valid_sec_ids
                else fallback_sec_id
            )
            normalized_tables.append(tbl.model_copy(update={"placement_section_id": target_sec}))

        return {
            "sections": formatted_sections,
            "formatted_references": formatted_refs,
            "images": normalized_images,
            "tables": normalized_tables,
        }

    async def document_builder_node(state: PhaseBState) -> PhaseBState:
        job_id = state["job_id"]
        req = state["request"]
        sections = state.get("sections", [])
        tables = state.get("tables", [])
        formatted_refs = state.get("formatted_references", [])
        images = state.get("images", [])
        citations = state.get("citations", [])
        outline = state.get("outline", [])

        await emit(
            job_id,
            "progress",
            "Exporting print-ready Word (.docx) and PDF (.pdf) files...",
            "document_builder",
            92,
        )

        from app.models.schemas import PhaseACheckpoint

        job_dir = settings.jobs_dir / job_id
        job_dir.mkdir(parents=True, exist_ok=True)
        docx_path = job_dir / "assignment.docx"
        pdf_path = job_dir / "assignment.pdf"

        snapshot = JobRecord(
            job_id=job_id,
            status="generating",
            request=req,
            checkpoint=PhaseACheckpoint(
                outline=outline,
                citations=citations,
                images=images,
            ),
            sections=sections,
            tables=tables,
            formatted_references=formatted_refs,
        )

        document_builder.build_docx(snapshot, docx_path)
        pdf_engine_used = pdf_builder.build_pdf(snapshot, pdf_path, docx_path=docx_path)

        await emit(
            job_id,
            "progress",
            "Word (.docx) and PDF (.pdf) files are ready to download.",
            "document_builder",
            98,
            {"pdf_engine_used": pdf_engine_used},
        )
        return {
            "docx_path": str(docx_path),
            "pdf_path": str(pdf_path),
            "pdf_engine_used": pdf_engine_used,
        }

    graph = StateGraph(PhaseBState)
    graph.add_node("writer", writer_node)
    graph.add_node("reviewer", reviewer_and_formatter_node)
    graph.add_node("document_builder", document_builder_node)

    graph.add_edge(START, "writer")
    graph.add_edge("writer", "reviewer")
    graph.add_edge("reviewer", "document_builder")
    graph.add_edge("document_builder", END)

    return graph.compile()
