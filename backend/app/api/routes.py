"""FastAPI HTTP & SSE routes for VetAssign AI."""

from __future__ import annotations

import re
import uuid
from io import BytesIO
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, UnidentifiedImageError
from sse_starlette.sse import EventSourceResponse

from app.domain.departments import SAMPLE_PROMPTS, SPECIES_OPTIONS, department_registry
from app.models.schemas import (
    AssignmentRequest,
    GenerateAssignmentPayload,
    GenerateResponse,
    JobRecord,
    LogoUploadResponse,
    PlanResponse,
    RegenerateSectionPayload,
    RegenerateSectionResponse,
    SwapImagePayload,
    SwapImageResponse,
)

router = APIRouter(prefix="/api", tags=["VetAssign"])


def _get_orchestrator(request: Request):
    return request.app.state.orchestrator


def _safe_filename(raw_title: str, ext: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "_", raw_title).strip("_")[:60] or "VetAssign_Assignment"
    return f"{slug}.{ext}"


@router.get("/health")
async def health_check(request: Request) -> dict:
    settings = request.app.state.settings
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "llm_provider": settings.LLM_PROVIDER,
        "configured_providers": settings.active_providers,
        "has_cloud_llm_key": bool(settings.active_providers),
        "pdf_engine_setting": settings.PDF_ENGINE,
    }


@router.get("/departments")
async def list_departments() -> dict:
    return {
        "departments": [d.model_dump() for d in department_registry.list_all()],
        "species_options": SPECIES_OPTIONS,
        "sample_prompts": [s.model_dump() for s in SAMPLE_PROMPTS],
    }


@router.post("/uploads/logo", response_model=LogoUploadResponse)
async def upload_logo(request: Request, file: UploadFile = File(...)) -> LogoUploadResponse:
    settings = request.app.state.settings
    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Logo file exceeds 5 MB limit.")

    try:
        with Image.open(BytesIO(content)) as verify_im:
            verify_im.verify()
        with Image.open(BytesIO(content)) as im:
            if im.mode not in ("RGBA", "RGB"):
                im = im.convert("RGBA")
            im.thumbnail((800, 800), Image.Resampling.LANCZOS)
            logo_id = f"logo_{uuid.uuid4().hex[:12]}.png"
            out_path = settings.logos_dir / logo_id
            im.save(out_path, format="PNG")
            w, h = im.size
    except (UnidentifiedImageError, OSError, ValueError):
        raise HTTPException(status_code=400, detail="Invalid image file. Upload PNG, JPG, or WEBP.")

    return LogoUploadResponse(
        logo_id=logo_id,
        preview_url=f"/api/assets/logos/{logo_id}",
        width=w,
        height=h,
    )


@router.get("/assets/logos/{filename}")
async def serve_logo(request: Request, filename: str):
    settings = request.app.state.settings
    safe_name = Path(filename).name
    target = (settings.logos_dir / safe_name).resolve()
    if not str(target).startswith(str(settings.logos_dir.resolve())) or not target.is_file():
        raise HTTPException(status_code=404, detail="Logo not found.")
    return FileResponse(target)


@router.get("/assets/jobs/{job_id}/images/{filename}")
async def serve_job_image(request: Request, job_id: str, filename: str):
    settings = request.app.state.settings
    safe_job = Path(job_id).name
    safe_file = Path(filename).name
    job_img_dir = (settings.jobs_dir / safe_job / "images").resolve()
    target = (job_img_dir / safe_file).resolve()
    if not str(target).startswith(str(job_img_dir)) or not target.is_file():
        raise HTTPException(status_code=404, detail="Image not found.")
    return FileResponse(target)


@router.post("/assignments/plan", response_model=PlanResponse)
async def plan_assignment(
    request: Request,
    payload: AssignmentRequest,
    sync: bool = Query(default=False, description="Wait for Phase A completion inline"),
) -> PlanResponse:
    orchestrator = _get_orchestrator(request)
    if not orchestrator.llm_factory.override_client and not orchestrator.settings.active_providers:
        raise HTTPException(
            status_code=503,
            detail="Academic writing service is not configured yet. Please complete server setup in backend/.env.",
        )

    job = await orchestrator.create_job(payload)
    if sync:
        checkpoint = await orchestrator.run_phase_a(job.job_id, payload)
        return PlanResponse(
            job_id=job.job_id,
            status="awaiting_review",
            stream_url=f"/api/assignments/{job.job_id}/stream",
            checkpoint=checkpoint,
        )

    orchestrator.launch_phase_a(job.job_id, payload)
    return PlanResponse(
        job_id=job.job_id,
        status="planning",
        stream_url=f"/api/assignments/{job.job_id}/stream",
    )


@router.get("/assignments/{job_id}", response_model=JobRecord)
async def get_assignment(request: Request, job_id: str) -> JobRecord:
    orchestrator = _get_orchestrator(request)
    job = await orchestrator.repository.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Assignment job '{job_id}' not found.")
    return job


@router.get("/assignments/{job_id}/stream")
async def stream_assignment_events(
    request: Request,
    job_id: str,
    after_id: int = Query(default=0, ge=0),
):
    orchestrator = _get_orchestrator(request)
    job = await orchestrator.repository.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Assignment job '{job_id}' not found.")
    return EventSourceResponse(orchestrator.event_bus.stream(job_id, after_id=after_id))


@router.post("/assignments/{job_id}/generate", response_model=GenerateResponse)
async def generate_assignment(
    request: Request,
    job_id: str,
    payload: GenerateAssignmentPayload,
    sync: bool = Query(default=False, description="Wait for Phase B completion inline"),
) -> GenerateResponse:
    orchestrator = _get_orchestrator(request)
    job = await orchestrator.repository.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Assignment job '{job_id}' not found.")

    if not orchestrator.llm_factory.override_client and not orchestrator.settings.active_providers:
        raise HTTPException(
            status_code=503,
            detail="Academic writing service is not configured yet. Please complete server setup in backend/.env.",
        )

    if sync:
        completed = await orchestrator.run_phase_b(job_id, payload)
        return GenerateResponse(
            job_id=job_id,
            status="completed",
            stream_url=f"/api/assignments/{job_id}/stream",
            job=completed,
        )

    orchestrator.launch_phase_b(job_id, payload)
    return GenerateResponse(
        job_id=job_id,
        status="generating",
        stream_url=f"/api/assignments/{job_id}/stream",
    )


@router.post("/assignments/{job_id}/regenerate-section", response_model=RegenerateSectionResponse)
async def regenerate_section(
    request: Request,
    job_id: str,
    payload: RegenerateSectionPayload,
) -> RegenerateSectionResponse:
    orchestrator = _get_orchestrator(request)
    try:
        updated_sec, updated_job = await orchestrator.regenerate_section(
            job_id=job_id,
            section_id=payload.section_id,
            instruction=payload.instruction,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    return RegenerateSectionResponse(
        section=updated_sec,
        formatted_references=updated_job.formatted_references,
        docx_url=f"/api/assignments/{job_id}/download/docx",
        pdf_url=f"/api/assignments/{job_id}/download/pdf",
        pdf_engine_used=updated_job.pdf_engine_used,
    )


@router.post("/assignments/{job_id}/swap-image", response_model=SwapImageResponse)
async def swap_image(
    request: Request,
    job_id: str,
    payload: SwapImagePayload,
) -> SwapImageResponse:
    orchestrator = _get_orchestrator(request)
    try:
        updated_img, rebuilt = await orchestrator.swap_image(job_id=job_id, payload=payload)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    return SwapImageResponse(image=updated_img, rebuilt_documents=rebuilt)


@router.get("/assignments/{job_id}/download/{file_type}")
async def download_assignment_file(
    request: Request,
    job_id: str,
    file_type: Literal["docx", "pdf"],
):
    orchestrator = _get_orchestrator(request)
    job = await orchestrator.repository.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Assignment job '{job_id}' not found.")

    raw_path = job.docx_path if file_type == "docx" else job.pdf_path
    if not raw_path:
        raise HTTPException(status_code=409, detail=f"{file_type.upper()} file has not been generated yet.")

    path = Path(raw_path)
    if not path.is_file():
        raise HTTPException(status_code=404, detail=f"{file_type.upper()} file is missing on disk.")

    media_type = (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        if file_type == "docx"
        else "application/pdf"
    )
    filename = _safe_filename(job.request.title, file_type)
    return FileResponse(path=path, media_type=media_type, filename=filename)
