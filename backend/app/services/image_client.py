"""Live real scientific image curation client (Open-i NLM + Wikimedia Commons + Pillow)."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
from io import BytesIO
from pathlib import Path
from typing import Optional
from urllib.parse import urljoin

import httpx
from PIL import Image, UnidentifiedImageError

from app.config import Settings, get_settings
from app.models.schemas import CuratedImage, ImageCandidate, OutlineSection

logger = logging.getLogger(__name__)

OPENI_SEARCH_URL = "https://openi.nlm.nih.gov/api/search"
WIKIMEDIA_API_URL = "https://commons.wikimedia.org/w/api.php"

REJECT_FILENAME_KEYWORDS = (
    "logo",
    "icon",
    "flag",
    "coat_of_arms",
    "emblem",
    "seal",
    "signature",
    "portrait",
    "building",
    "stamp",
    "symbol",
    "locator_map",
    "blank_map",
    "placeholder",
    "button",
    "award",
)


def _strip_html(text: Optional[str]) -> str:
    if not text:
        return ""
    cleaned = re.sub(r"<[^>]+>", " ", str(text))
    return re.sub(r"\s+", " ", cleaned).strip()


class ScientificImageClient:
    """Queries Open-i (NLM) & Wikimedia Commons and validates images with Pillow."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        self.headers = {
            "User-Agent": (
                f"VetAssignAI/1.0 (Faculty of Veterinary Medicine Academic Tool; "
                f"mailto:{self.settings.NCBI_EMAIL})"
            ),
            "Accept": "application/json,image/*,*/*",
        }

    async def search_open_i(
        self, client: httpx.AsyncClient, query: str, count: int = 8
    ) -> list[ImageCandidate]:
        """Search NLM Open-i biomedical open-access figure repository."""
        params = {"query": query, "m": "1", "n": str(count)}
        try:
            resp = await client.get(OPENI_SEARCH_URL, params=params, timeout=8.0)
            resp.raise_for_status()
            payload = resp.json()
        except Exception as exc:
            logger.info("Open-i unavailable/timed out for '%s': %s", query, exc)
            return []

        items = payload.get("list", [])
        candidates: list[ImageCandidate] = []
        for item in items:
            raw_large = item.get("imgLarge") or item.get("imgThumbLarge") or item.get("imgThumb")
            if not raw_large:
                continue
            img_url = urljoin("https://openi.nlm.nih.gov/", str(raw_large))
            thumb_rel = item.get("imgThumb") or raw_large
            thumb_url = urljoin("https://openi.nlm.nih.gov/", str(thumb_rel))

            pmid = str(item.get("pmid")).strip() if item.get("pmid") else None
            uid = str(item.get("uid") or hashlib.md5(img_url.encode()).hexdigest()[:10])
            title = _strip_html(item.get("title") or item.get("article_title") or query)
            caption = _strip_html(item.get("caption") or item.get("imgCaption") or title)
            journal = _strip_html(item.get("journal") or "PubMed Central / Open-i (NLM)")
            attribution = f"Open-i (NLM) — {journal}" + (f" [PMID: {pmid}]" if pmid else "")

            candidates.append(
                ImageCandidate(
                    id=f"openi_{re.sub(r'[^A-Za-z0-9_-]', '', uid)[:16]}",
                    url=img_url,
                    thumb_url=thumb_url,
                    title=title[:180],
                    original_caption=caption[:450],
                    source="open_i",
                    attribution=attribution,
                    license="Open Access (NLM Open-i / PMC)",
                    pmid=pmid,
                )
            )
        return candidates

    async def search_wikimedia(
        self, client: httpx.AsyncClient, query: str, limit: int = 12
    ) -> list[ImageCandidate]:
        """Search Wikimedia Commons File namespace for real scientific diagrams/specimens."""
        params = {
            "action": "query",
            "generator": "search",
            "gsrsearch": query,
            "gsrnamespace": "6",
            "gsrlimit": str(limit),
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
            "iiurlwidth": "1200",
            "format": "json",
        }
        try:
            resp = await client.get(WIKIMEDIA_API_URL, params=params, timeout=12.0)
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            logger.warning("Wikimedia Commons query failed for '%s': %s", query, exc)
            return []

        pages = data.get("query", {}).get("pages", {})
        candidates: list[ImageCandidate] = []
        # Sort by search relevance index
        sorted_pages = sorted(pages.values(), key=lambda p: p.get("index", 999))
        for page in sorted_pages:
            raw_title = str(page.get("title", "")).replace("File:", "")
            lower_title = raw_title.lower()
            if any(bad in lower_title for bad in REJECT_FILENAME_KEYWORDS):
                continue

            info_list = page.get("imageinfo") or []
            if not info_list:
                continue
            info = info_list[0]
            mime = str(info.get("mime", "")).lower()
            if mime not in {"image/jpeg", "image/png", "image/webp"}:
                continue

            width = int(info.get("width") or 0)
            height = int(info.get("height") or 0)
            if width < 380 or height < 240:
                continue

            download_url = info.get("thumburl") or info.get("url")
            if not download_url:
                continue

            meta = info.get("extmetadata") or {}
            desc = _strip_html(meta.get("ImageDescription", {}).get("value"))
            artist = _strip_html(meta.get("Artist", {}).get("value")) or "Wikimedia Commons contributor"
            license_name = _strip_html(meta.get("LicenseShortName", {}).get("value")) or "CC / Public Domain"
            page_id = page.get("pageid") or hashlib.md5(download_url.encode()).hexdigest()[:10]

            clean_title = re.sub(r"\.[A-Za-z0-9]+$", "", raw_title).replace("_", " ")
            candidates.append(
                ImageCandidate(
                    id=f"wiki_{page_id}",
                    url=str(download_url),
                    thumb_url=str(download_url),
                    title=clean_title[:180],
                    original_caption=(desc or clean_title)[:450],
                    source="wikimedia",
                    attribution=f"Wikimedia Commons ({artist}, {license_name})",
                    license=license_name,
                    width=width,
                    height=height,
                )
            )
        return candidates

    async def download_and_validate(
        self,
        client: httpx.AsyncClient,
        candidate: ImageCandidate,
        job_id: str,
        seen_hashes: set[str],
    ) -> Optional[ImageCandidate]:
        """Download image bytes, validate resolution/aspect/integrity with Pillow, normalize RGB JPEG."""
        try:
            resp = await client.get(candidate.url, timeout=15.0, follow_redirects=True)
            resp.raise_for_status()
            content = resp.content
        except Exception as exc:
            logger.debug("Image download failed for %s: %s", candidate.url, exc)
            return None

        if len(content) < 4096:
            return None

        digest = hashlib.sha256(content).hexdigest()
        if digest in seen_hashes:
            return None

        try:
            with Image.open(BytesIO(content)) as verify_img:
                verify_img.verify()

            with Image.open(BytesIO(content)) as img:
                w, h = img.size
                if w < 350 or h < 220:
                    return None
                aspect = w / float(h)
                if aspect < 0.35 or aspect > 2.9:
                    return None

                if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
                    rgba = img.convert("RGBA")
                    bg = Image.new("RGB", rgba.size, (255, 255, 255))
                    bg.paste(rgba, mask=rgba.split()[-1])
                    rgb_img = bg
                elif img.mode != "RGB":
                    rgb_img = img.convert("RGB")
                else:
                    rgb_img = img.copy()

                max_dim = 1400
                if rgb_img.width > max_dim:
                    ratio = max_dim / float(rgb_img.width)
                    new_h = max(1, int(rgb_img.height * ratio))
                    rgb_img = rgb_img.resize((max_dim, new_h), Image.Resampling.LANCZOS)

                out_dir = self.settings.jobs_dir / job_id / "images"
                out_dir.mkdir(parents=True, exist_ok=True)
                filename = f"{candidate.id}.jpg"
                out_path = out_dir / filename
                rgb_img.save(out_path, format="JPEG", quality=90, optimize=True)
                final_w, final_h = rgb_img.size
        except (UnidentifiedImageError, OSError, ValueError) as exc:
            logger.debug("Pillow validation rejected %s: %s", candidate.url, exc)
            return None

        seen_hashes.add(digest)
        return candidate.model_copy(
            update={
                "local_path": str(out_path),
                "public_url": f"/api/assets/jobs/{job_id}/images/{filename}",
                "width": final_w,
                "height": final_h,
            }
        )

    async def _fetch_validated_for_query(
        self,
        client: httpx.AsyncClient,
        query: str,
        job_id: str,
        seen_urls: set[str],
        seen_hashes: set[str],
        max_valid: int = 5,
    ) -> list[ImageCandidate]:
        openi_task = self.search_open_i(client, query, count=8)
        wiki_task = self.search_wikimedia(client, query, limit=12)
        openi_res, wiki_res = await asyncio.gather(openi_task, wiki_task, return_exceptions=True)

        raw_pool: list[ImageCandidate] = []
        if isinstance(openi_res, list):
            raw_pool.extend(openi_res)
        if isinstance(wiki_res, list):
            raw_pool.extend(wiki_res)

        unique_raw: list[ImageCandidate] = []
        for cand in raw_pool:
            if cand.url in seen_urls:
                continue
            seen_urls.add(cand.url)
            unique_raw.append(cand)

        validated: list[ImageCandidate] = []
        for cand in unique_raw:
            if len(validated) >= max_valid:
                break
            saved = await self.download_and_validate(client, cand, job_id, seen_hashes)
            if saved is not None:
                validated.append(saved)
        return validated

    async def curate_for_sections(
        self,
        job_id: str,
        sections: list[OutlineSection],
        num_images: int,
        fallback_queries: list[str],
        topic: str,
    ) -> tuple[list[CuratedImage], list[ImageCandidate]]:
        """Curate verified scientific images mapped to sections plus backup candidates."""
        if num_images <= 0:
            return [], []

        seen_urls: set[str] = set()
        seen_hashes: set[str] = set()

        # Prefer body sections (skip intro unless very few sections exist)
        target_sections = [s for s in sections if not s.is_intro]
        if len(target_sections) < num_images:
            target_sections = list(sections)

        # Pick evenly distributed target sections
        if len(target_sections) > num_images:
            step = len(target_sections) / float(num_images)
            chosen_sections = [target_sections[int(i * step)] for i in range(num_images)]
        else:
            chosen_sections = target_sections[:num_images]

        per_section_candidates: dict[str, list[ImageCandidate]] = {}
        global_pool: list[ImageCandidate] = []

        async with httpx.AsyncClient(headers=self.headers, follow_redirects=True) as client:
            for sec in chosen_sections:
                q = (sec.image_query or f"{topic} {sec.title}").strip()
                valid = await self._fetch_validated_for_query(
                    client, q, job_id, seen_urls, seen_hashes, max_valid=4
                )
                per_section_candidates[sec.id] = valid
                global_pool.extend(valid)

            # Populate extra pool from department fallback queries + topic if any slot is empty or lacks backups
            needed_fallback = any(len(v) < 2 for v in per_section_candidates.values()) or len(global_pool) < num_images + 2
            if needed_fallback:
                for fq in [*fallback_queries, topic]:
                    if len(global_pool) >= num_images * 3:
                        break
                    extra = await self._fetch_validated_for_query(
                        client, fq, job_id, seen_urls, seen_hashes, max_valid=4
                    )
                    global_pool.extend(extra)

        used_ids: set[str] = set()
        curated: list[CuratedImage] = []
        fig_num = 1

        for sec in chosen_sections:
            sec_cands = [c for c in per_section_candidates.get(sec.id, []) if c.id not in used_ids]
            if not sec_cands:
                sec_cands = [c for c in global_pool if c.id not in used_ids]
            if not sec_cands:
                continue

            primary = sec_cands[0]
            used_ids.add(primary.id)
            backups = [c for c in sec_cands[1:] if c.id != primary.id]
            for g in global_pool:
                if g.id != primary.id and g.id not in used_ids and g not in backups and len(backups) < 4:
                    backups.append(g)

            raw_caption = primary.original_caption or primary.title
            caption = raw_caption if len(raw_caption) <= 180 else raw_caption[:177].rsplit(" ", 1)[0] + "..."

            curated.append(
                CuratedImage(
                    id=f"fig_{fig_num}_{sec.id}",
                    section_id=sec.id,
                    figure_number=fig_num,
                    caption=caption,
                    selected=primary,
                    backups=backups,
                    included=True,
                )
            )
            fig_num += 1

        return curated, global_pool

    async def search_fresh_candidates(
        self,
        job_id: str,
        query: str,
        exclude_urls: Optional[set[str]] = None,
        max_valid: int = 4,
    ) -> list[ImageCandidate]:
        """Run a fresh live Open-i + Wikimedia search for user image swapping."""
        seen_urls = set(exclude_urls or set())
        seen_hashes: set[str] = set()
        async with httpx.AsyncClient(headers=self.headers, follow_redirects=True) as client:
            return await self._fetch_validated_for_query(
                client, query, job_id, seen_urls, seen_hashes, max_valid=max_valid
            )
