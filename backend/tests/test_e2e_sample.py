"""End-to-end verification CLI script for VetAssign AI.

Runs real live PubMed, Europe PMC, Open-i (NLM), and Wikimedia Commons queries,
executes the full LangGraph Phase A + Phase B pipelines, verifies all 3 citation modes
and all 3 cover page templates, tests single-section regeneration + image swapping +
FastAPI endpoints, and writes print-ready `.docx` and `.pdf` files into `/output`.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import shutil
import sys
from io import BytesIO
from pathlib import Path
from typing import Any, Optional, Type

# Ensure `backend/` is importable regardless of working directory
BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from docx import Document
from docx.oxml.ns import qn
from fastapi.testclient import TestClient
from PIL import Image

from app.agents.runner import AssignmentOrchestrator
from app.config import get_settings
from app.domain.departments import department_registry
from app.main import app
from app.models.schemas import (
    AssignmentRequest,
    Citation,
    CitationMode,
    CoverPageConfig,
    CoverTemplateId,
    DepartmentId,
    FormattingConfig,
    GenerateAssignmentPayload,
    GeneratedSection,
    SwapImagePayload,
)
from app.services.citation_formatter import CitationFormatter
from app.services.document_builder import DocumentBuilder
from app.services.llm_factory import LLMFactory
from app.services.pdf_builder import PDFBuilder


class TestOnlyVeterinaryLLMClient:
    """Test-only deterministic JSON/prose responder used ONLY when cloud API keys are absent."""

    async def ainvoke_text(
        self, system_prompt: str, user_prompt: str, temperature: float = 0.3
    ) -> str:
        return json.dumps({"ok": True})

    async def ainvoke_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema_model: Optional[Type[Any]] = None,
        temperature: float = 0.2,
    ) -> Any:
        # 1. Planner prompt
        if "pubmed_queries" in user_prompt:
            dept = department_registry.get("meat_hygiene")
            title_m = re.search(r"Assignment Title:\s*(.+)", user_prompt)
            topic = title_m.group(1).strip() if title_m else "Zoonotic Viral Diseases Meat Inspection"
            dept_m = re.search(r"Department:\s*(.+)", user_prompt)
            dept_name = dept_m.group(1).strip() if dept_m else dept.name_en
            for d in department_registry.list_all():
                if d.name_en == dept_name:
                    dept = d
                    break

            sections = [
                {
                    "id": s.id,
                    "title": s.title,
                    "description": s.description,
                    "image_query": s.default_image_hint or f"{topic} {s.title}",
                    "is_intro": s.is_intro,
                    "is_principles": s.is_principles,
                }
                for s in dept.default_sections
            ]
            if dept.id == "meat_hygiene" and "zoonotic" in topic.lower():
                queries = [
                    "zoonotic viral meat inspection abattoir veterinary",
                    "Rift Valley fever abattoir slaughterhouse zoonosis",
                    "foot and mouth disease rabies meat hygiene inspection",
                ]
            else:
                queries = [f"{topic} veterinary", topic, f"{dept.name_en} {topic}"]
            payload = {"sections": sections, "pubmed_queries": queries}
            return schema_model.model_validate(payload) if schema_model else payload

        # 2. Caption polish prompt
        if '"captions"' in user_prompt:
            ids = re.findall(r"- id=([^\s|]+)", user_prompt)
            captions = [
                {
                    "id": img_id,
                    "caption": f"Verified veterinary reference figure illustrating key gross or viral inspection features ({idx + 1}).",
                }
                for idx, img_id in enumerate(ids)
            ]
            payload = {"captions": captions}
            return schema_model.model_validate(payload) if schema_model else payload

        # 3. Comparison Table prompt
        if '"headers"' in user_prompt and '"rows"' in user_prompt:
            payload = {
                "title": "Carcass Judgment & Condemnation Matrix for Major Zoonotic Viral Diseases",
                "headers": [
                    "Viral Pathogen / Disease",
                    "Primary Livestock Species",
                    "Key Ante-mortem & Post-mortem Findings",
                    "Carcass Judgment (Total vs. Partial)",
                    "Abattoir Biosecurity & Public Health Control",
                ],
                "rows": [
                    [
                        "Rift Valley Fever Virus (Phlebovirus)",
                        "Cattle, Sheep, Goats",
                        "High fever, abortion storms, multifocal hepatic necrosis and icterus",
                        "Total condemnation of carcass and all viscera (severe zoonotic aerosol/blood risk)",
                        "Halt slaughter on suspect fever; full PPE, face shields, and vector control",
                    ],
                    [
                        "Rabies Virus (Lyssavirus)",
                        "Cattle, Equines, Small Ruminants",
                        "CNS hyperexcitability, hypersalivation, dysphagia; non-suppurative encephalitis",
                        "Strict total condemnation; prohibit emergency slaughter or carcass handling",
                        "Quarantine pen; immediate laboratory brain confirmation and post-exposure prophylaxis",
                    ],
                    [
                        "Crimean-Congo Hemorrhagic Fever Virus",
                        "Cattle, Sheep, Goats (asymptomatic viremia)",
                        "Tick infestation; subclinical viremia in livestock with hemorrhagic risk to staff",
                        "Total condemnation if clinical/febrile; strict tick/blood exposure containment",
                        "Protective gloves/goggles during evisceration; tick acaricide protocols at lairage",
                    ],
                    [
                        "Foot-and-Mouth Disease Virus (FMDV)",
                        "Ruminants (Cattle, Sheep, Goats)",
                        "Vesicular/erosive lesions on tongue, dental pad, interdigital cleft; myocarditis",
                        "Total condemnation if febrile/septicemic; conditional heat treatment or partial trimming per code",
                        "Movement standstill, Na2CO3/citric acid disinfection, and OIE/WOAH notification",
                    ],
                    [
                        "Hepatitis E Virus (HEV Genotype 3/4)",
                        "Swine, Deer, Domestic Ruminants",
                        "Subclinical lymphoplasmacytic hepatitis; focal hepatic pallor",
                        "Partial condemnation of affected liver if localized; strict thermal cooking advisory",
                        "Separate offal dressing line; hand hygiene and avoiding raw liver consumption",
                    ],
                ],
                "footnote": "Compiled per Codex Alimentarius Code of Hygienic Practice for Meat and WOAH Terrestrial Code principles.",
            }
            return schema_model.model_validate(payload) if schema_model else payload

        # 4. Section writing prompt
        sec_m = re.search(r"Section to Write:\s*(.+)", user_prompt)
        sec_title = sec_m.group(1).strip() if sec_m else "Veterinary Section"
        instr_m = re.search(r"User Revision Instruction:\s*(.+)", user_prompt)
        extra_focus = f" Specifically incorporating requested emphasis: {instr_m.group(1).strip()}." if instr_m else ""
        cite_ids = re.findall(r"\[CITE:(\d+)\]", user_prompt)
        c1 = f"[CITE:{cite_ids[0]}]" if len(cite_ids) >= 1 else ""
        c2 = f"[CITE:{cite_ids[1]}]" if len(cite_ids) >= 2 else c1

        payload = {
            "paragraphs": [
                (
                    f"Within the framework of {sec_title}, veterinary meat inspection serves as a primary "
                    f"barrier protecting consumers and abattoir personnel against occupational and foodborne "
                    f"viral zoonoses across cattle and small ruminants.{extra_focus} Systematic screening at "
                    f"slaughterhouses bridges animal health surveillance with One Health public protection, "
                    f"identifying high-consequence pathogens such as Rift Valley fever virus, rabies virus, "
                    f"and Crimean-Congo hemorrhagic fever virus before infected tissues enter the food chain {c1}."
                ),
                (
                    f"Standardized inspection protocols integrate clinical evaluation, organoleptic lymph node "
                    f"palpation, and targeted histopathological or molecular confirmation (RT-PCR) when gross "
                    f"lesions remain equivocal (P < 0.05) {c2}. Veterinary authorities must differentiate "
                    f"systemic viremic infections from localized non-zoonotic vesicular syndromes (FMDV) so that "
                    f"proportionate carcass condemnation decisions safeguard food safety without unnecessary waste."
                ),
            ],
            "subsections": [
                {
                    "heading": f"Veterinary Diagnostic & Inspection Considerations in {sec_title}",
                    "paragraphs": [
                        (
                            f"Abattoir veterinarians apply Codex Alimentarius hygiene checklists alongside "
                            f"biosafety level precautions—impervious gloves, eye protection, and validated "
                            f"virucidal disinfectants—whenever hemorrhagic, icteric, or neurological signs are "
                            f"recorded in ruminants {c1} {c2}."
                        )
                    ],
                }
            ],
        }
        return schema_model.model_validate(payload) if schema_model else payload


def _verify_citation_modes() -> None:
    sample_cits = [
        Citation(
            id="pmid_1",
            index=1,
            pmid="38111111",
            doi="10.1016/j.vetmic.2024.01",
            title="Zoonotic viral surveillance in ruminant abattoirs",
            authors=["Hassan A", "El-Sayed M", "Kamel R"],
            journal="Vet Microbiol",
            year=2024,
            volume="290",
            pages="109-118",
            url="https://pubmed.ncbi.nlm.nih.gov/38111111/",
            source="pubmed",
            selected=True,
        ),
        Citation(
            id="pmid_2",
            index=2,
            pmid="37222222",
            title="Meat inspection principles for Rift Valley fever",
            authors=["Smith J", "Doe B"],
            journal="Food Control",
            year=2023,
            volume="150",
            pages="44-52",
            url="https://pubmed.ncbi.nlm.nih.gov/37222222/",
            source="europe_pmc",
            selected=True,
        ),
    ]
    raw_sections = [
        GeneratedSection(
            id="intro",
            title="Introduction",
            paragraphs=[
                "Rift Valley fever poses occupational risk (Smith & Doe, 2023) [CITE:1]. "
                "Control measures remain significant (P < 0.05) for livestock (FMDV) [2] [CITE:2]."
            ],
        )
    ]

    ref_only_secs, ref_only_list = CitationFormatter.apply_mode(
        raw_sections, sample_cits, "references_only"
    )
    txt_ro = ref_only_secs[0].paragraphs[0]
    assert "[CITE:" not in txt_ro and "[2]" not in txt_ro and "Smith & Doe, 2023" not in txt_ro, txt_ro
    assert "(P < 0.05)" in txt_ro and "(FMDV)" in txt_ro, txt_ro
    assert len(ref_only_list) == 2

    apa_secs, apa_list = CitationFormatter.apply_mode(raw_sections, sample_cits, "apa_in_text")
    txt_apa = apa_secs[0].paragraphs[0]
    assert "(Hassan et al., 2024)" in txt_apa and "(Smith & Doe, 2023)" in txt_apa, txt_apa
    assert "https://doi.org/10.1016/j.vetmic.2024.01" in " ".join(apa_list)

    van_secs, van_list = CitationFormatter.apply_mode(
        raw_sections, sample_cits, "vancouver_in_text"
    )
    txt_van = van_secs[0].paragraphs[0]
    assert "[1]" in txt_van and "[2]" in txt_van, txt_van
    assert van_list[0].startswith("1. ") and van_list[1].startswith("2. ")


def _verify_docx_structure(docx_path: Path, expect_images: bool = True) -> None:
    doc = Document(str(docx_path))
    normal = doc.styles["Normal"]
    assert normal.font.name == "Times New Roman", f"Expected Times New Roman, got {normal.font.name}"
    assert int(round(normal.font.size.pt)) == 12, f"Expected 12pt, got {normal.font.size.pt}"

    sec0 = doc.sections[0]
    assert sec0.different_first_page_header_footer is True
    assert sec0.top_margin.inches == 1.0

    # Check page border on cover template classic_formal & PAGE field in footer
    footer_xml = sec0.footer._element.xml
    assert "PAGE" in footer_xml, "Missing PAGE field in footer"

    # Check table header repeat XML flag
    assert len(doc.tables) >= 2, "Expected cover metadata table + comparison table"
    comp_tbl = doc.tables[-1]
    hdr_tr_xml = comp_tbl.rows[0]._tr.xml
    assert "tblHeader" in hdr_tr_xml, "Comparison table missing <w:tblHeader/> XML flag"

    # Check keep_with_next on image paragraphs
    if expect_images:
        assert len(doc.inline_shapes) >= 1, "Expected embedded scientific figures in .docx"
        img_paras = [p for p in doc.paragraphs if p._element.xpath(".//w:drawing")]
        assert img_paras, "Expected drawing paragraphs"
        for ip in img_paras:
            assert ip.paragraph_format.keep_with_next is True, "Image paragraph missing keep_with_next=True"

    # Ensure page breaks exist (after cover, intro, principles, before references)
    br_count = sum(len(p._element.xpath(".//w:br[@w:type='page']")) for p in doc.paragraphs)
    assert br_count >= 3, f"Expected >= 3 smart page breaks, got {br_count}"


def _verify_all_cover_templates(job, tmp_dir: Path) -> None:
    doc_builder = DocumentBuilder()
    pdf_builder = PDFBuilder()
    for tpl in ("classic_formal", "modern_bordered", "clean_minimal"):
        cov = job.request.cover.model_copy(update={"template": tpl})
        req = job.request.model_copy(update={"cover": cov})
        cloned = job.model_copy(update={"request": req})
        d_path = tmp_dir / f"tpl_{tpl}.docx"
        p_path = tmp_dir / f"tpl_{tpl}.pdf"
        doc_builder.build_docx(cloned, d_path)
        pdf_builder.build_pdf(cloned, p_path, docx_path=d_path)
        assert d_path.is_file() and d_path.stat().st_size > 15000
        assert p_path.is_file() and p_path.read_bytes().startswith(b"%PDF-")


def _verify_fastapi_endpoints() -> None:
    with TestClient(app) as client:
        r_health = client.get("/api/health")
        assert r_health.status_code == 200, r_health.text
        assert r_health.json()["status"] == "ok"

        r_depts = client.get("/api/departments")
        assert r_depts.status_code == 200, r_depts.text
        depts = r_depts.json()["departments"]
        assert {d["id"] for d in depts} == {
            "meat_hygiene",
            "theriogenology",
            "infectious_diseases",
            "pathology_parasitology",
        }

        # Test logo upload endpoint with an in-memory PNG
        buf = BytesIO()
        Image.new("RGBA", (120, 120), (15, 118, 110, 255)).save(buf, format="PNG")
        buf.seek(0)
        r_logo = client.post(
            "/api/uploads/logo",
            files={"file": ("vet_logo.png", buf.getvalue(), "image/png")},
        )
        assert r_logo.status_code == 200, r_logo.text
        assert r_logo.json()["logo_id"].endswith(".png")

        # Verify OpenAPI schema exposes all required routes
        schema_paths = set(client.get("/openapi.json").json()["paths"].keys())
        expected_paths = {
            "/api/assignments/plan",
            "/api/assignments/{job_id}/stream",
            "/api/assignments/{job_id}/generate",
            "/api/assignments/{job_id}/regenerate-section",
            "/api/assignments/{job_id}/swap-image",
            "/api/assignments/{job_id}/download/{file_type}",
        }
        missing = expected_paths - schema_paths
        assert not missing, f"Missing API routes: {missing}"


async def run_e2e(args: argparse.Namespace) -> None:
    settings = get_settings()
    settings.ensure_directories()

    use_mock_llm = args.mock_llm or not settings.active_providers
    if use_mock_llm:
        print(
            "[TEST MODE] No cloud LLM key active (or --mock-llm passed): using deterministic "
            "TestOnlyVeterinaryLLMClient for prose/JSON while querying LIVE PubMed, Europe PMC, "
            "Open-i, and Wikimedia Commons APIs."
        )
        llm_factory = LLMFactory(settings=settings, override_client=TestOnlyVeterinaryLLMClient())
    else:
        print(f"[CLOUD LLM] Using live provider chain: {settings.active_providers}")
        llm_factory = LLMFactory(settings=settings)

    orchestrator = AssignmentOrchestrator(settings=settings, llm_factory=llm_factory)
    await orchestrator.init()

    dept = department_registry.get(args.department)
    req = AssignmentRequest(
        title=args.topic,
        department=args.department,
        species=["Ruminants / Cattle", "Small Ruminants", "Multi-Species Comparison"],
        page_count=8,
        cover=CoverPageConfig(
            university_name="Cairo University",
            faculty_name="Faculty of Veterinary Medicine",
            department_name=dept.cover_department_label,
            supervisor_name="Prof. Dr. M. Abdel-Rahman",
            student_name="Salma El-Masry",
            academic_year="4th Year (BVSc)",
            section_program="General",
            submission_date="2026-11-21",
            template=args.cover_template,
        ),
        formatting=FormattingConfig(
            line_spacing=1.5,
            separate_intro_principles_pages=True,
            citation_mode=args.citation_mode,
            num_images=4,
        ),
    )

    print("\n1) Creating job & running LangGraph Phase A (Planner -> Live PubMed/EuropePMC -> Live Open-i/Wikimedia)...")
    job = await orchestrator.create_job(req)
    checkpoint = await orchestrator.run_phase_a(job.job_id, req)
    print(f"   Job ID: {job.job_id}")
    print(f"   Outline sections: {len(checkpoint.outline)}")
    print(f"   Verified citations retrieved: {len(checkpoint.citations)}")
    for c in checkpoint.citations[:5]:
        print(f"     - [{c.index}] ({c.source}) PMID={c.pmid} DOI={c.doi} | {c.title[:72]}...")
    print(f"   Curated scientific images: {len(checkpoint.images)}")
    for im in checkpoint.images:
        print(f"     - Figure {im.figure_number} ({im.selected.source}, {im.selected.width}x{im.selected.height}) -> {im.section_id}")

    assert len(checkpoint.citations) >= 5, f"Expected >=5 live citations, got {len(checkpoint.citations)}"
    assert len(checkpoint.images) >= 2, f"Expected >=2 live verified images, got {len(checkpoint.images)}"

    # Exercise image swap if backups exist
    if checkpoint.images and checkpoint.images[0].backups:
        print("\n2) Testing live Swap Image checkpoint operation...")
        swapped, _ = await orchestrator.swap_image(
            job.job_id,
            SwapImagePayload(section_id=checkpoint.images[0].section_id, image_id=checkpoint.images[0].id),
        )
        print(f"   Swapped slot 1 to: {swapped.selected.id} ({swapped.selected.source})")
        # Reload updated checkpoint
        refreshed = await orchestrator.repository.get_job(job.job_id)
        assert refreshed and refreshed.checkpoint
        checkpoint = refreshed.checkpoint

    print("\n3) Running LangGraph Phase B (Writer -> Reviewer & CitationFormatter -> Word & PDF Builders)...")
    completed_job = await orchestrator.run_phase_b(
        job.job_id,
        GenerateAssignmentPayload(
            outline=checkpoint.outline,
            citations=checkpoint.citations,
            images=checkpoint.images,
            cover=req.cover,
            formatting=req.formatting,
        ),
    )
    assert completed_job.status == "completed"
    assert completed_job.docx_path and Path(completed_job.docx_path).is_file()
    assert completed_job.pdf_path and Path(completed_job.pdf_path).is_file()
    print(f"   Built DOCX: {completed_job.docx_path}")
    print(f"   Built PDF ({completed_job.pdf_engine_used}): {completed_job.pdf_path}")

    print("\n4) Testing single-section regeneration + automatic DOCX/PDF rebuild...")
    target_sec = completed_job.sections[1] if len(completed_job.sections) > 1 else completed_job.sections[0]
    regen_sec, rebuilt_job = await orchestrator.regenerate_section(
        job.job_id, target_sec.id, instruction="Highlight zoonotic biosafety and lymph node incision rules."
    )
    print(f"   Regenerated section '{regen_sec.title}' ({regen_sec.word_count} words)")
    assert rebuilt_job.raw_sections and any("[CITE:" in p for p in rebuilt_job.raw_sections[0].paragraphs), (
        "Expected canonical [CITE:k] markers preserved in raw_sections across regenerations"
    )
    van_check_secs, _ = CitationFormatter.apply_mode(
        rebuilt_job.raw_sections, checkpoint.citations, "vancouver_in_text"
    )
    assert any("[" in p for p in van_check_secs[0].paragraphs), (
        "Non-regenerated section lost Vancouver citations after section regeneration"
    )

    # Verify Phase B SSE replay skips Phase A completion event on completed jobs
    replayed_events = [evt["event"] async for evt in orchestrator.event_bus.stream(job.job_id, after_id=0)]
    assert "phase_a_complete" not in replayed_events and "phase_b_complete" in replayed_events, (
        f"Unexpected SSE replay sequence: {replayed_events}"
    )

    print("\n5) Running structural Word/PDF/Citation/Template assertions...")
    _verify_citation_modes()
    _verify_docx_structure(Path(rebuilt_job.docx_path), expect_images=True)
    assert Path(rebuilt_job.pdf_path).read_bytes().startswith(b"%PDF-")

    tmp_tpl_dir = settings.jobs_dir / job.job_id / "template_checks"
    _verify_all_cover_templates(rebuilt_job, tmp_tpl_dir)
    _verify_fastapi_endpoints()

    # Copy final deliverables to /output
    output_dir = PROJECT_ROOT / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    out_docx = output_dir / "VetAssign_Sample_Zoonotic_Viral_Meat_Inspection.docx"
    out_pdf = output_dir / "VetAssign_Sample_Zoonotic_Viral_Meat_Inspection.pdf"
    shutil.copy2(rebuilt_job.docx_path, out_docx)
    shutil.copy2(rebuilt_job.pdf_path, out_pdf)

    print(f"\nALL E2E CHECKS PASSED!")
    print(f"Sample DOCX: {out_docx} ({out_docx.stat().st_size:,} bytes)")
    print(f"Sample PDF : {out_pdf} ({out_pdf.stat().st_size:,} bytes)")


def main() -> None:
    parser = argparse.ArgumentParser(description="VetAssign AI E2E Verification Script")
    parser.add_argument(
        "--topic",
        default="The Most Common Zoonotic Viral Diseases Related to Meat Inspection",
        help="Veterinary assignment title",
    )
    parser.add_argument(
        "--department",
        default="meat_hygiene",
        choices=["meat_hygiene", "theriogenology", "infectious_diseases", "pathology_parasitology"],
    )
    parser.add_argument(
        "--citation-mode",
        default="references_only",
        choices=["references_only", "apa_in_text", "vancouver_in_text"],
    )
    parser.add_argument(
        "--cover-template",
        default="classic_formal",
        choices=["classic_formal", "modern_bordered", "clean_minimal"],
    )
    parser.add_argument(
        "--mock-llm",
        action="store_true",
        help="Force test-only deterministic LLM prose while keeping live PubMed/EuropePMC/Open-i/Wikimedia APIs.",
    )
    args = parser.parse_args()
    asyncio.run(run_e2e(args))


if __name__ == "__main__":
    main()
