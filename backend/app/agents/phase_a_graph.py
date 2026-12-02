"""Phase A LangGraph pipeline: Planner -> Researcher -> Visuals Curator."""

from __future__ import annotations

import logging
import re
from typing import Any, Awaitable, Callable, Optional

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from app.agents.state import PhaseAState
from app.domain.departments import department_registry
from app.models.schemas import CuratedImage, OutlineSection
from app.services.image_client import ScientificImageClient
from app.services.llm_factory import LLMConfigurationError, LLMFactory
from app.services.pubmed_client import LiteratureResearchClient

logger = logging.getLogger(__name__)

EmitFn = Callable[[str, str, str, int, Optional[dict[str, Any]]], Awaitable[None]]


class _PlannedSectionLLM(BaseModel):
    id: str = ""
    title: str
    description: str = ""
    image_query: str = ""
    is_intro: bool = False
    is_principles: bool = False


class _PlannerOutputLLM(BaseModel):
    sections: list[_PlannedSectionLLM] = Field(default_factory=list)
    pubmed_queries: list[str] = Field(default_factory=list)


class _CaptionRewriteItem(BaseModel):
    id: str
    caption: str


class _CaptionBatchOutput(BaseModel):
    captions: list[_CaptionRewriteItem] = Field(default_factory=list)


def _slugify(text: str, fallback: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return slug[:40] or fallback


def build_phase_a_graph(
    llm_factory: LLMFactory,
    literature_client: LiteratureResearchClient,
    image_client: ScientificImageClient,
    emit: EmitFn,
):
    """Compile the Phase A StateGraph (Plan & Gather before user review)."""

    async def planner_node(state: PhaseAState) -> PhaseAState:
        job_id = state["job_id"]
        req = state["request"]
        dept = department_registry.get(req.department)

        await emit(
            job_id,
            "progress",
            f"Structuring sections for {dept.name_en} ({req.page_count} pages)...",
            "planner",
            12,
            {"department": dept.name_en},
        )

        # Estimate realistic academic body word budget (excluding cover, tables, figures, refs)
        total_words = max(1400, min(5200, int(req.page_count * 350)))
        default_outline_lines = "\n".join(
            f"- id={s.id} | title={s.title} | hint={s.description}"
            for s in dept.default_sections
        )

        system_prompt = (
            "You are a senior Faculty of Veterinary Medicine curriculum architect. "
            "Design a structured academic outline, boolean PubMed search queries, and precise "
            "scientific English image queries for an assignment. Respond ONLY in valid JSON."
        )
        user_prompt = f"""
Assignment Title: {req.title}
Department: {dept.name_en}
Target Species: {", ".join(req.species)}
Target Length: {req.page_count} pages (~{total_words} body words)
Department Guidance: {dept.scientific_writing_focus}

Required Default Department Sections (adapt descriptions/image queries specifically to the topic while preserving core department structure):
{default_outline_lines}

Return JSON with this exact schema:
{{
  "sections": [
    {{
      "id": "short_snake_case_id",
      "title": "Section Title in Academic English",
      "description": "2-sentence scope of veterinary concepts, pathogenesis, lesions, or species differences to cover.",
      "image_query": "Concise 3-5 word biomedical/veterinary image query in English (no boolean operators)",
      "is_intro": true/false,
      "is_principles": true/false
    }}
  ],
  "pubmed_queries": [
    "Targeted PubMed query 1 (e.g. zoonotic viral diseases meat inspection veterinary)",
    "Targeted PubMed query 2",
    "Targeted PubMed query 3"
  ]
}}
"""
        planned: Optional[_PlannerOutputLLM] = None
        try:
            planned = await llm_factory.ainvoke_json(
                system_prompt, user_prompt, schema_model=_PlannerOutputLLM, temperature=0.2
            )
        except LLMConfigurationError:
            raise
        except Exception as exc:
            logger.warning("Planner LLM JSON failed (%s); falling back to department defaults.", exc)

        outline: list[OutlineSection] = []
        if planned and planned.sections:
            seen_ids: set[str] = set()
            n_secs = len(planned.sections)
            per_sec_words = max(180, total_words // max(n_secs, 1))
            for idx, item in enumerate(planned.sections):
                sec_id = _slugify(item.id or item.title, f"sec_{idx+1}")
                if sec_id in seen_ids:
                    sec_id = f"{sec_id}_{idx+1}"
                seen_ids.add(sec_id)
                is_intro = item.is_intro or item.title.strip().lower().startswith("introduction")
                is_principles = item.is_principles or "principles" in item.title.strip().lower()
                outline.append(
                    OutlineSection(
                        id=sec_id,
                        title=item.title.strip(),
                        description=item.description.strip(),
                        target_words=int(per_sec_words * (0.85 if is_intro else 1.05)),
                        image_query=(item.image_query or f"{req.title} {item.title}").strip(),
                        is_intro=is_intro,
                        is_principles=is_principles,
                    )
                )
        else:
            total_weight = sum(s.weight for s in dept.default_sections) or 1.0
            for spec in dept.default_sections:
                outline.append(
                    OutlineSection(
                        id=spec.id,
                        title=spec.title,
                        description=spec.description,
                        target_words=max(180, int(total_words * (spec.weight / total_weight))),
                        image_query=spec.default_image_hint or f"{req.title} {spec.title}",
                        is_intro=spec.is_intro,
                        is_principles=spec.is_principles,
                    )
                )

        pubmed_queries = (
            [q.strip() for q in planned.pubmed_queries if q.strip()][:3]
            if planned and planned.pubmed_queries
            else [req.title, f"{req.title} veterinary", f"{dept.name_en} {req.title}"]
        )

        await emit(
            job_id,
            "progress",
            f"Prepared {len(outline)} paper sections and journal search terms.",
            "planner",
            28,
            {"section_count": len(outline), "queries": pubmed_queries},
        )
        return {"outline": outline, "pubmed_queries": pubmed_queries}

    async def researcher_node(state: PhaseAState) -> PhaseAState:
        job_id = state["job_id"]
        req = state["request"]
        queries = state.get("pubmed_queries") or [req.title]

        await emit(
            job_id,
            "progress",
            "Searching PubMed & Europe PMC medical journals...",
            "researcher",
            45,
        )

        citations = await literature_client.search_literature(
            queries=queries, topic=req.title, max_results=8
        )

        await emit(
            job_id,
            "progress",
            f"Selected {len(citations)} peer-reviewed articles from PubMed & Europe PMC.",
            "researcher",
            66,
            {"citation_count": len(citations)},
        )
        return {"citations": citations}

    async def visuals_curator_node(state: PhaseAState) -> PhaseAState:
        job_id = state["job_id"]
        req = state["request"]
        outline = state.get("outline", [])
        num_images = req.formatting.num_images

        if num_images <= 0:
            await emit(
                job_id,
                "progress",
                "Figure search skipped (0 figures requested).",
                "visuals_curator",
                95,
            )
            return {"images": [], "global_image_pool": []}

        await emit(
            job_id,
            "progress",
            f"Searching Open-i & Wikimedia Commons for up to {num_images} scientific figures...",
            "visuals_curator",
            76,
        )

        dept = department_registry.get(req.department)
        curated, pool = await image_client.curate_for_sections(
            job_id=job_id,
            sections=outline,
            num_images=num_images,
            fallback_queries=dept.fallback_image_queries,
            topic=req.title,
        )

        # Draft concise academic figure captions using cloud LLM (non-fatal fallback to original captions)
        if curated:
            section_titles = {s.id: s.title for s in outline}
            items_prompt = "\n".join(
                f"- id={img.id} | section={section_titles.get(img.section_id, img.section_id)} "
                f"| raw_title={img.selected.title} | raw_caption={img.selected.original_caption}"
                for img in curated
            )
            try:
                cap_res: _CaptionBatchOutput = await llm_factory.ainvoke_json(
                    "You are a veterinary academic editor. Write concise, accurate 1-sentence scientific figure captions grounded strictly in the provided image description.",
                    (
                        f"Assignment topic: {req.title}\n"
                        "Write an academic English caption (max 22 words, without 'Figure N:' prefix) for each curated image:\n"
                        f"{items_prompt}\n\n"
                        'Return JSON: {"captions": [{"id": "...", "caption": "..."}]}'
                    ),
                    schema_model=_CaptionBatchOutput,
                    temperature=0.2,
                )
                cap_map = {c.id: c.caption.strip() for c in cap_res.captions if c.caption.strip()}
                updated_curated: list[CuratedImage] = []
                for img in curated:
                    new_cap = cap_map.get(img.id, img.caption)
                    new_cap = re.sub(r"^Figure\s*\d+\s*:\s*", "", new_cap, flags=re.IGNORECASE).strip()
                    updated_curated.append(img.model_copy(update={"caption": new_cap or img.caption}))
                curated = updated_curated
            except LLMConfigurationError:
                raise
            except Exception as exc:
                logger.info("Using raw scientific metadata captions (LLM caption polish skipped: %s)", exc)

        await emit(
            job_id,
            "progress",
            f"Prepared {len(curated)} verified scientific figures.",
            "visuals_curator",
            95,
            {"image_count": len(curated)},
        )
        return {"images": curated, "global_image_pool": pool}

    graph = StateGraph(PhaseAState)
    graph.add_node("planner", planner_node)
    graph.add_node("researcher", researcher_node)
    graph.add_node("visuals_curator", visuals_curator_node)

    graph.add_edge(START, "planner")
    graph.add_edge("planner", "researcher")
    graph.add_edge("researcher", "visuals_curator")
    graph.add_edge("visuals_curator", END)

    return graph.compile()
