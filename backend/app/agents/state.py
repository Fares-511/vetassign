"""LangGraph workflow state definitions for Phase A and Phase B."""

from __future__ import annotations

from typing import Optional, TypedDict

from app.models.schemas import (
    AssignmentRequest,
    Citation,
    ComparisonTable,
    CuratedImage,
    GeneratedSection,
    ImageCandidate,
    OutlineSection,
)


class PhaseAState(TypedDict, total=False):
    """State passed across Phase A nodes (planner -> researcher -> visuals_curator)."""

    job_id: str
    request: AssignmentRequest
    outline: list[OutlineSection]
    pubmed_queries: list[str]
    citations: list[Citation]
    images: list[CuratedImage]
    global_image_pool: list[ImageCandidate]


class PhaseBState(TypedDict, total=False):
    """State passed across Phase B nodes (writer -> reviewer_and_formatter -> document_builder)."""

    job_id: str
    request: AssignmentRequest
    outline: list[OutlineSection]
    citations: list[Citation]
    images: list[CuratedImage]
    raw_sections: list[GeneratedSection]
    sections: list[GeneratedSection]
    tables: list[ComparisonTable]
    formatted_references: list[str]
    docx_path: Optional[str]
    pdf_path: Optional[str]
    pdf_engine_used: Optional[str]
