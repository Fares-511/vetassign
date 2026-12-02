"""Orchestrator managing background Phase A/B LangGraph runs, single-section edits, and image swaps."""

from __future__ import annotations

import asyncio
import logging
import re
import uuid
from pathlib import Path
from typing import Optional

from app.agents.phase_a_graph import build_phase_a_graph
from app.agents.phase_b_graph import build_phase_b_graph, write_single_section
from app.config import Settings, get_settings
from app.db.repository import JobRepository
from app.models.schemas import (
    AssignmentRequest,
    CuratedImage,
    GenerateAssignmentPayload,
    GeneratedSection,
    JobRecord,
    OutlineSection,
    PhaseACheckpoint,
    SwapImagePayload,
)
from app.services.citation_formatter import CitationFormatter
from app.services.document_builder import DocumentBuilder
from app.services.event_bus import JobEventBus
from app.services.image_client import ScientificImageClient
from app.services.llm_factory import LLMFactory
from app.services.pdf_builder import PDFBuilder
from app.services.pubmed_client import LiteratureResearchClient

logger = logging.getLogger(__name__)


class AssignmentOrchestrator:
    """Coordinates LangGraph Phase A/B execution, SQLite persistence, and document rebuilds."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        repository: Optional[JobRepository] = None,
        event_bus: Optional[JobEventBus] = None,
        llm_factory: Optional[LLMFactory] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.repository = repository or JobRepository(self.settings.db_path)
        self.event_bus = event_bus or JobEventBus(self.repository)
        self.llm_factory = llm_factory or LLMFactory(self.settings)
        self.literature_client = LiteratureResearchClient(self.settings)
        self.image_client = ScientificImageClient(self.settings)
        self.document_builder = DocumentBuilder(logos_dir=self.settings.logos_dir)
        self.pdf_builder = PDFBuilder(self.settings)
        self._tasks: set[asyncio.Task[None]] = set()

    async def init(self) -> None:
        await self.repository.init_db()

    def launch_phase_a(self, job_id: str, request: AssignmentRequest) -> asyncio.Task[None]:
        task = asyncio.create_task(self.run_phase_a(job_id, request))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return task

    def launch_phase_b(self, job_id: str, payload: GenerateAssignmentPayload) -> asyncio.Task[None]:
        task = asyncio.create_task(self.run_phase_b(job_id, payload))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return task

    async def create_job(self, request: AssignmentRequest) -> JobRecord:
        job_id = f"vet_{uuid.uuid4().hex[:12]}"
        return await self.repository.create_job(job_id, request, status="planning")

    async def run_phase_a(self, job_id: str, request: AssignmentRequest) -> PhaseACheckpoint:
        await self.repository.update_status(job_id, "planning")
        try:
            graph = build_phase_a_graph(
                llm_factory=self.llm_factory,
                literature_client=self.literature_client,
                image_client=self.image_client,
                emit=self.event_bus.emit,
            )
            result = await graph.ainvoke({"job_id": job_id, "request": request})
            checkpoint = PhaseACheckpoint(
                outline=result.get("outline", []),
                pubmed_queries=result.get("pubmed_queries", []),
                citations=result.get("citations", []),
                images=result.get("images", []),
                global_image_pool=result.get("global_image_pool", []),
            )
            await self.repository.save_checkpoint(job_id, checkpoint, status="awaiting_review")
            await self.event_bus.emit(
                job_id,
                "phase_a_complete",
                "Your paper outline, journal references, and figures are ready for review.",
                "checkpoint",
                100,
                {"checkpoint": checkpoint.model_dump()},
            )
            return checkpoint
        except Exception as exc:
            logger.exception("Phase A failed for job %s", job_id)
            await self.repository.update_status(job_id, "failed", error_message=str(exc))
            await self.event_bus.emit(
                job_id,
                "error",
                str(exc),
                "phase_a_error",
                0,
                {"error": str(exc)},
            )
            raise

    async def run_phase_b(self, job_id: str, payload: GenerateAssignmentPayload) -> JobRecord:
        job = await self.repository.get_job(job_id)
        if not job:
            raise KeyError(f"Job not found: {job_id}")

        req = job.request.model_copy()
        if payload.cover is not None:
            req.cover = payload.cover
        if payload.formatting is not None:
            req.formatting = payload.formatting
        await self.repository.update_request(job_id, req)

        # Persist user-edited Step 3 checkpoint before generating
        existing_pool = job.checkpoint.global_image_pool if job.checkpoint else []
        existing_queries = job.checkpoint.pubmed_queries if job.checkpoint else []
        updated_checkpoint = PhaseACheckpoint(
            outline=payload.outline,
            pubmed_queries=existing_queries,
            citations=payload.citations,
            images=payload.images,
            global_image_pool=existing_pool,
        )
        await self.repository.save_checkpoint(job_id, updated_checkpoint, status="generating")

        try:
            graph = build_phase_b_graph(
                llm_factory=self.llm_factory,
                document_builder=self.document_builder,
                pdf_builder=self.pdf_builder,
                settings=self.settings,
                emit=self.event_bus.emit,
            )
            result = await graph.ainvoke(
                {
                    "job_id": job_id,
                    "request": req,
                    "outline": payload.outline,
                    "citations": payload.citations,
                    "images": payload.images,
                }
            )

            # Sync normalized images back into checkpoint
            final_images = result.get("images", payload.images)
            updated_checkpoint = updated_checkpoint.model_copy(update={"images": final_images})
            await self.repository.save_checkpoint(job_id, updated_checkpoint, status="generating")

            sections = result.get("sections", [])
            raw_sections = result.get("raw_sections", sections)
            tables = result.get("tables", [])
            formatted_refs = result.get("formatted_references", [])
            docx_path = result.get("docx_path")
            pdf_path = result.get("pdf_path")
            pdf_engine = result.get("pdf_engine_used")

            await self.repository.save_result(
                job_id=job_id,
                sections=sections,
                raw_sections=raw_sections,
                tables=tables,
                formatted_references=formatted_refs,
                docx_path=docx_path,
                pdf_path=pdf_path,
                pdf_engine_used=pdf_engine,
                status="completed",
            )
            completed_job = await self.repository.get_job(job_id)
            assert completed_job is not None
            await self.event_bus.emit(
                job_id,
                "phase_b_complete",
                "Your complete paper is ready to preview and download.",
                "completed",
                100,
                {"job": completed_job.model_dump()},
            )
            return completed_job
        except Exception as exc:
            logger.exception("Phase B failed for job %s", job_id)
            await self.repository.update_status(job_id, "failed", error_message=str(exc))
            await self.event_bus.emit(
                job_id,
                "error",
                str(exc),
                "phase_b_error",
                0,
                {"error": str(exc)},
            )
            raise

    async def regenerate_section(
        self, job_id: str, section_id: str, instruction: Optional[str] = None
    ) -> tuple[GeneratedSection, JobRecord]:
        """Rewrite a single section, re-apply citation formatting, and rebuild Word + PDF."""
        job = await self.repository.get_job(job_id)
        if not job or not job.checkpoint:
            raise KeyError(f"Job or checkpoint not found: {job_id}")

        target_sec = next((s for s in job.sections if s.id == section_id), None)
        if target_sec is None:
            raise KeyError(f"Section '{section_id}' not found in job '{job_id}'")

        outline_spec = next(
            (o for o in job.checkpoint.outline if o.id == section_id),
            OutlineSection(
                id=target_sec.id,
                title=target_sec.title,
                description=f"Academic veterinary coverage of {target_sec.title}.",
                target_words=max(240, target_sec.word_count),
                is_intro=target_sec.is_intro,
                is_principles=target_sec.is_principles,
            ),
        )

        await self.event_bus.emit(
            job_id,
            "progress",
            f"Regenerating section '{outline_spec.title}'...",
            "regenerate_section",
            50,
        )

        # Keep raw [CITE:k] output for newly generated section, while preserving existing sections
        new_section = await write_single_section(
            self.llm_factory,
            job.request,
            outline_spec,
            job.checkpoint.citations,
            instruction=instruction,
        )

        # Apply citation mode cleanly across the canonical [CITE:k]-tagged raw sections
        base_raw = job.raw_sections if job.raw_sections else job.sections
        updated_raw_sections = [
            new_section if s.id == section_id else s for s in base_raw
        ]
        formatted_sections, formatted_refs = CitationFormatter.apply_mode(
            updated_raw_sections,
            job.checkpoint.citations,
            job.request.formatting.citation_mode,
        )

        job_dir = self.settings.jobs_dir / job_id
        job_dir.mkdir(parents=True, exist_ok=True)
        docx_path = Path(job.docx_path) if job.docx_path else (job_dir / "assignment.docx")
        pdf_path = Path(job.pdf_path) if job.pdf_path else (job_dir / "assignment.pdf")

        rebuilt_job = job.model_copy(
            update={
                "sections": formatted_sections,
                "raw_sections": updated_raw_sections,
                "formatted_references": formatted_refs,
            }
        )
        self.document_builder.build_docx(rebuilt_job, docx_path)
        pdf_engine = self.pdf_builder.build_pdf(rebuilt_job, pdf_path, docx_path=docx_path)

        await self.repository.save_result(
            job_id=job_id,
            sections=formatted_sections,
            raw_sections=updated_raw_sections,
            tables=job.tables,
            formatted_references=formatted_refs,
            docx_path=str(docx_path),
            pdf_path=str(pdf_path),
            pdf_engine_used=pdf_engine,
            status="completed",
        )
        final_job = await self.repository.get_job(job_id)
        assert final_job is not None
        final_sec = next(s for s in final_job.sections if s.id == section_id)
        return final_sec, final_job

    async def swap_image(
        self, job_id: str, payload: SwapImagePayload
    ) -> tuple[CuratedImage, bool]:
        """Swap a curated section image with a backup candidate or live Open-i/Wikimedia search."""
        job = await self.repository.get_job(job_id)
        if not job or not job.checkpoint:
            raise KeyError(f"Job or checkpoint not found: {job_id}")

        images = list(job.checkpoint.images)
        target_idx = next(
            (
                i
                for i, img in enumerate(images)
                if (payload.image_id and img.id == payload.image_id)
                or (not payload.image_id and img.section_id == payload.section_id)
            ),
            None,
        )
        if target_idx is None:
            raise KeyError(f"Curated image slot not found for section '{payload.section_id}'")

        slot = images[target_idx]
        exclude_urls = {slot.selected.url} | {b.url for b in slot.backups}

        if payload.custom_query and payload.custom_query.strip():
            fresh = await self.image_client.search_fresh_candidates(
                job_id=job_id,
                query=payload.custom_query.strip(),
                exclude_urls=exclude_urls,
                max_valid=4,
            )
            if not fresh:
                raise ValueError(f"No valid scientific images found for query '{payload.custom_query}'")
            new_selected = fresh[0]
            new_backups = [slot.selected, *fresh[1:], *slot.backups][:5]
        elif slot.backups:
            new_selected = slot.backups[0]
            new_backups = [*slot.backups[1:], slot.selected]
        else:
            sec_spec = next((s for s in job.checkpoint.outline if s.id == slot.section_id), None)
            fallback_q = (sec_spec.image_query if sec_spec and sec_spec.image_query else job.request.title)
            fresh = await self.image_client.search_fresh_candidates(
                job_id=job_id,
                query=fallback_q,
                exclude_urls=exclude_urls,
                max_valid=4,
            )
            if not fresh:
                raise ValueError("No additional backup scientific images available for this slot.")
            new_selected = fresh[0]
            new_backups = [slot.selected, *fresh[1:]]

        raw_cap = new_selected.original_caption or new_selected.title
        new_cap = raw_cap if len(raw_cap) <= 180 else raw_cap[:177].rsplit(" ", 1)[0] + "..."
        new_cap = re.sub(r"^Figure\s*\d+\s*:\s*", "", new_cap, flags=re.IGNORECASE).strip()

        updated_slot = slot.model_copy(
            update={
                "selected": new_selected,
                "backups": new_backups,
                "caption": new_cap or slot.caption,
            }
        )
        images[target_idx] = updated_slot

        updated_checkpoint = job.checkpoint.model_copy(update={"images": images})
        new_status = job.status if job.status in {"awaiting_review", "completed"} else "awaiting_review"
        await self.repository.save_checkpoint(job_id, updated_checkpoint, status=new_status)

        rebuilt = False
        if job.status == "completed" and job.sections:
            job_dir = self.settings.jobs_dir / job_id
            docx_path = Path(job.docx_path) if job.docx_path else (job_dir / "assignment.docx")
            pdf_path = Path(job.pdf_path) if job.pdf_path else (job_dir / "assignment.pdf")
            refreshed = job.model_copy(update={"checkpoint": updated_checkpoint})
            self.document_builder.build_docx(refreshed, docx_path)
            pdf_engine = self.pdf_builder.build_pdf(refreshed, pdf_path, docx_path=docx_path)
            await self.repository.save_result(
                job_id=job_id,
                sections=job.sections,
                raw_sections=job.raw_sections,
                tables=job.tables,
                formatted_references=job.formatted_references,
                docx_path=str(docx_path),
                pdf_path=str(pdf_path),
                pdf_engine_used=pdf_engine,
                status="completed",
            )
            rebuilt = True

        return updated_slot, rebuilt
