"""Pydantic v2 domain, workflow, and API schemas for VetAssign AI."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field

DepartmentId = Literal[
    "meat_hygiene",
    "theriogenology",
    "infectious_diseases",
    "pathology_parasitology",
]
CoverTemplateId = Literal["classic_formal", "modern_bordered", "clean_minimal"]
CitationMode = Literal["references_only", "apa_in_text", "vancouver_in_text"]
JobStatus = Literal[
    "pending",
    "planning",
    "awaiting_review",
    "generating",
    "completed",
    "failed",
]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class CoverPageConfig(BaseModel):
    """University cover page metadata and selected layout template."""

    university_name: str = Field(default="Cairo University", min_length=2, max_length=160)
    faculty_name: str = Field(
        default="Faculty of Veterinary Medicine", min_length=2, max_length=160
    )
    department_name: str = Field(default="Department of Food Hygiene & Control", max_length=160)
    supervisor_name: str = Field(default="", max_length=160)
    student_name: str = Field(default="Veterinary Medicine Student", min_length=2, max_length=160)
    academic_year: str = Field(default="4th Year (BVSc)", max_length=80)
    section_program: str = Field(default="General", max_length=80)
    submission_date: str = Field(default="2026-11-21", max_length=40)
    template: CoverTemplateId = "classic_formal"
    logo_id: Optional[str] = None


class FormattingConfig(BaseModel):
    """Academic typography, page break, citation, and figure controls."""

    line_spacing: Literal[1.15, 1.5] = 1.5
    separate_intro_principles_pages: bool = True
    citation_mode: CitationMode = "references_only"
    num_images: int = Field(default=4, ge=0, le=6)


class AssignmentRequest(BaseModel):
    """Validated student input payload initiating Phase A."""

    title: str = Field(..., min_length=4, max_length=300)
    department: DepartmentId
    species: list[str] = Field(default_factory=lambda: ["Ruminants / Cattle"], min_length=1)
    page_count: int = Field(default=8, ge=5, le=15)
    cover: CoverPageConfig = Field(default_factory=CoverPageConfig)
    formatting: FormattingConfig = Field(default_factory=FormattingConfig)


class OutlineSection(BaseModel):
    """Editable assignment section outline item."""

    id: str
    title: str = Field(..., min_length=2, max_length=160)
    description: str = Field(default="", max_length=600)
    target_words: int = Field(default=320, ge=80, le=2000)
    image_query: Optional[str] = None
    is_intro: bool = False
    is_principles: bool = False


class Citation(BaseModel):
    """Verified peer-reviewed citation fetched live from PubMed or Europe PMC."""

    id: str
    index: int = Field(..., ge=1)
    pmid: Optional[str] = None
    doi: Optional[str] = None
    title: str
    authors: list[str] = Field(default_factory=list)
    journal: str = "Veterinary Research Journal"
    year: Optional[int] = None
    volume: str = ""
    issue: str = ""
    pages: str = ""
    abstract: str = ""
    url: str
    source: Literal["pubmed", "europe_pmc"]
    selected: bool = True


class ImageCandidate(BaseModel):
    """Validated real scientific image fetched from Open-i (NLM) or Wikimedia Commons."""

    id: str
    url: str
    thumb_url: str
    local_path: Optional[str] = None
    public_url: Optional[str] = None
    title: str
    original_caption: str = ""
    source: Literal["open_i", "wikimedia"]
    attribution: str
    license: str = "Open Educational / CC"
    width: int = 0
    height: int = 0
    pmid: Optional[str] = None


class CuratedImage(BaseModel):
    """Section-mapped scientific image slot with backup candidates for swapping."""

    id: str
    section_id: str
    figure_number: int = Field(..., ge=1)
    caption: str
    selected: ImageCandidate
    backups: list[ImageCandidate] = Field(default_factory=list)
    included: bool = True


class ComparisonTable(BaseModel):
    """Structured multi-species or clinical comparison table."""

    id: str
    title: str
    placement_section_id: str
    headers: list[str] = Field(default_factory=list)
    rows: list[list[str]] = Field(default_factory=list)
    footnote: Optional[str] = None


class GeneratedSubsection(BaseModel):
    """Optional H2 subsection inside a generated H1 section."""

    heading: str
    paragraphs: list[str] = Field(default_factory=list)


class GeneratedSection(BaseModel):
    """Written academic veterinary section."""

    id: str
    title: str
    paragraphs: list[str] = Field(default_factory=list)
    subsections: list[GeneratedSubsection] = Field(default_factory=list)
    word_count: int = 0
    is_intro: bool = False
    is_principles: bool = False


class PhaseACheckpoint(BaseModel):
    """Human-in-the-loop review artifact between Phase A and Phase B."""

    outline: list[OutlineSection] = Field(default_factory=list)
    pubmed_queries: list[str] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    images: list[CuratedImage] = Field(default_factory=list)
    global_image_pool: list[ImageCandidate] = Field(default_factory=list)


class GenerateAssignmentPayload(BaseModel):
    """Approved/edited Step 3 payload sent to trigger Phase B."""

    outline: list[OutlineSection] = Field(..., min_length=1)
    citations: list[Citation] = Field(default_factory=list)
    images: list[CuratedImage] = Field(default_factory=list)
    cover: Optional[CoverPageConfig] = None
    formatting: Optional[FormattingConfig] = None


class RegenerateSectionPayload(BaseModel):
    """Request to regenerate a single section and rebuild Word/PDF."""

    section_id: str
    instruction: Optional[str] = Field(default=None, max_length=600)


class SwapImagePayload(BaseModel):
    """Request to swap a curated section image with a backup or fresh search."""

    section_id: str
    image_id: Optional[str] = None
    custom_query: Optional[str] = Field(default=None, max_length=250)


class JobRecord(BaseModel):
    """Persistent assignment job record stored in SQLite."""

    job_id: str
    status: JobStatus = "pending"
    request: AssignmentRequest
    checkpoint: Optional[PhaseACheckpoint] = None
    sections: list[GeneratedSection] = Field(default_factory=list)
    raw_sections: list[GeneratedSection] = Field(default_factory=list)
    tables: list[ComparisonTable] = Field(default_factory=list)
    formatted_references: list[str] = Field(default_factory=list)
    docx_path: Optional[str] = None
    pdf_path: Optional[str] = None
    pdf_engine_used: Optional[str] = None
    error_message: Optional[str] = None
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)


class PlanResponse(BaseModel):
    """Response from POST /api/assignments/plan."""

    job_id: str
    status: JobStatus
    stream_url: str
    checkpoint: Optional[PhaseACheckpoint] = None


class GenerateResponse(BaseModel):
    """Response from POST /api/assignments/{job_id}/generate."""

    job_id: str
    status: JobStatus
    stream_url: str
    job: Optional[JobRecord] = None


class LogoUploadResponse(BaseModel):
    """Response after validating and saving a university/faculty logo."""

    logo_id: str
    preview_url: str
    width: int
    height: int


class SwapImageResponse(BaseModel):
    """Response after swapping an image slot."""

    image: CuratedImage
    rebuilt_documents: bool = False


class RegenerateSectionResponse(BaseModel):
    """Response after regenerating one section and rebuilding exports."""

    section: GeneratedSection
    formatted_references: list[str]
    docx_url: str
    pdf_url: str
    pdf_engine_used: Optional[str] = None
