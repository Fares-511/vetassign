"""Live biomedical literature search client for PubMed E-utilities and Europe PMC."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Optional

import httpx
from tenacity import AsyncRetrying, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.config import Settings, get_settings
from app.models.schemas import Citation

logger = logging.getLogger(__name__)

PUBMED_ESEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
PUBMED_EFETCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
EUROPE_PMC_SEARCH_URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"

STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "related",
    "most",
    "common",
    "study",
    "overview",
    "analysis",
    "across",
    "domestic",
    "animals",
    "veterinary",
    "medicine",
    "assignment",
}


def _clean_text(value: Optional[str]) -> str:
    if not value:
        return ""
    text = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", text).strip()


def _extract_year(raw_year: Optional[str]) -> Optional[int]:
    if not raw_year:
        return None
    match = re.search(r"(19|20)\d{2}", str(raw_year))
    return int(match.group(0)) if match else None


def _simplify_query_keywords(topic: str) -> str:
    tokens = [
        tok
        for tok in re.findall(r"[A-Za-z0-9-]+", topic.lower())
        if len(tok) > 2 and tok not in STOPWORDS
    ]
    return " ".join(tokens[:6]) if tokens else topic


class LiteratureResearchClient:
    """Fetches and ranks real peer-reviewed papers from PubMed and Europe PMC."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        self.headers = {
            "User-Agent": f"VetAssignAI/1.0 (Academic Veterinary Tool; mailto:{self.settings.NCBI_EMAIL})"
        }

    async def _get_with_retry(
        self, client: httpx.AsyncClient, url: str, params: dict[str, str]
    ) -> httpx.Response:
        async for attempt in AsyncRetrying(
            stop=stop_after_attempt(3),
            wait=wait_exponential(multiplier=1.0, min=1, max=6),
            retry=retry_if_exception_type((httpx.TimeoutException, httpx.TransportError)),
            reraise=True,
        ):
            with attempt:
                resp = await client.get(url, params=params)
                if resp.status_code == 429:
                    await asyncio.sleep(1.2)
                    raise httpx.TransportError("Rate limited (429)")
                resp.raise_for_status()
                return resp
        raise RuntimeError("Unreachable retry loop")

    async def search_pubmed(
        self, client: httpx.AsyncClient, query: str, retmax: int = 10
    ) -> list[Citation]:
        """Run esearch + efetch XML against NCBI PubMed E-utilities."""
        esearch_params: dict[str, str] = {
            "db": "pubmed",
            "term": query,
            "retmax": str(retmax),
            "sort": "relevance",
            "retmode": "json",
            "tool": "VetAssignAI",
            "email": self.settings.NCBI_EMAIL,
        }
        if self.settings.NCBI_API_KEY:
            esearch_params["api_key"] = self.settings.NCBI_API_KEY

        try:
            search_resp = await self._get_with_retry(client, PUBMED_ESEARCH_URL, esearch_params)
            id_list = search_resp.json().get("esearchresult", {}).get("idlist", [])
        except Exception as exc:
            logger.warning("PubMed esearch failed for query '%s': %s", query, exc)
            return []

        if not id_list:
            return []

        efetch_params: dict[str, str] = {
            "db": "pubmed",
            "id": ",".join(id_list[:retmax]),
            "retmode": "xml",
            "tool": "VetAssignAI",
            "email": self.settings.NCBI_EMAIL,
        }
        if self.settings.NCBI_API_KEY:
            efetch_params["api_key"] = self.settings.NCBI_API_KEY

        try:
            fetch_resp = await self._get_with_retry(client, PUBMED_EFETCH_URL, efetch_params)
            return self._parse_pubmed_xml(fetch_resp.text)
        except Exception as exc:
            logger.warning("PubMed efetch failed for IDs %s: %s", id_list[:5], exc)
            return []

    @staticmethod
    def _parse_pubmed_xml(xml_text: str) -> list[Citation]:
        citations: list[Citation] = []
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError as exc:
            logger.warning("Failed to parse PubMed XML: %s", exc)
            return []

        for idx, article_el in enumerate(root.findall(".//PubmedArticle"), start=1):
            pmid = _clean_text(article_el.findtext(".//MedlineCitation/PMID"))
            title_el = article_el.find(".//Article/ArticleTitle")
            title = _clean_text("".join(title_el.itertext()) if title_el is not None else "")
            if not pmid or not title:
                continue

            abstract_parts: list[str] = []
            for abs_el in article_el.findall(".//Article/Abstract/AbstractText"):
                label = abs_el.attrib.get("Label")
                chunk = _clean_text("".join(abs_el.itertext()))
                if chunk:
                    abstract_parts.append(f"{label}: {chunk}" if label else chunk)
            abstract = " ".join(abstract_parts)

            authors: list[str] = []
            for author_el in article_el.findall(".//Article/AuthorList/Author"):
                last_name = _clean_text(author_el.findtext("LastName"))
                initials = _clean_text(author_el.findtext("Initials"))
                collective = _clean_text(author_el.findtext("CollectiveName"))
                if last_name:
                    authors.append(f"{last_name} {initials}".strip())
                elif collective:
                    authors.append(collective)

            journal = _clean_text(
                article_el.findtext(".//Article/Journal/ISOAbbreviation")
                or article_el.findtext(".//Article/Journal/Title")
                or "PubMed Indexed Journal"
            )
            year = _extract_year(
                article_el.findtext(".//Article/Journal/JournalIssue/PubDate/Year")
                or article_el.findtext(".//Article/Journal/JournalIssue/PubDate/MedlineDate")
                or article_el.findtext(".//PubmedData/History/PubMedPubDate[@PubStatus='pubmed']/Year")
            )
            volume = _clean_text(article_el.findtext(".//Article/Journal/JournalIssue/Volume"))
            issue = _clean_text(article_el.findtext(".//Article/Journal/JournalIssue/Issue"))
            pages = _clean_text(article_el.findtext(".//Article/Pagination/MedlinePgn"))

            doi: Optional[str] = None
            for aid_el in article_el.findall(".//PubmedData/ArticleIdList/ArticleId"):
                if aid_el.attrib.get("IdType") == "doi":
                    doi = _clean_text(aid_el.text) or None
                    break

            citations.append(
                Citation(
                    id=f"pmid_{pmid}",
                    index=idx,
                    pmid=pmid,
                    doi=doi,
                    title=title.rstrip("."),
                    authors=authors,
                    journal=journal,
                    year=year,
                    volume=volume,
                    issue=issue,
                    pages=pages,
                    abstract=abstract,
                    url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                    source="pubmed",
                    selected=True,
                )
            )
        return citations

    async def search_europe_pmc(
        self, client: httpx.AsyncClient, query: str, page_size: int = 10
    ) -> list[Citation]:
        """Query Europe PMC REST API for open-access biomedical metadata & abstracts."""
        params = {
            "query": query,
            "format": "json",
            "resultType": "core",
            "pageSize": str(page_size),
        }
        try:
            resp = await self._get_with_retry(client, EUROPE_PMC_SEARCH_URL, params)
            results = resp.json().get("resultList", {}).get("result", [])
        except Exception as exc:
            logger.warning("Europe PMC query failed for '%s': %s", query, exc)
            return []

        citations: list[Citation] = []
        for idx, item in enumerate(results, start=1):
            title = _clean_text(item.get("title")).rstrip(".")
            if not title:
                continue
            pmid = str(item["pmid"]).strip() if item.get("pmid") else None
            doi = str(item["doi"]).strip() if item.get("doi") else None
            pmcid = str(item["pmcid"]).strip() if item.get("pmcid") else None

            raw_authors = _clean_text(item.get("authorString"))
            authors = [a.strip() for a in raw_authors.split(",") if a.strip()] if raw_authors else []

            journal = _clean_text(
                item.get("journalInfo", {}).get("journal", {}).get("medlineAbbreviation")
                or item.get("journalTitle")
                or "Europe PMC Journal"
            )
            year = _extract_year(item.get("pubYear"))
            volume = _clean_text(item.get("journalVolume"))
            issue = _clean_text(item.get("issue"))
            pages = _clean_text(item.get("pageInfo"))
            abstract = _clean_text(item.get("abstractText"))

            if pmid:
                url = f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
                cid = f"pmid_{pmid}"
            elif pmcid:
                url = f"https://europepmc.org/article/PMC/{pmcid}"
                cid = f"epmc_{pmcid}"
            elif doi:
                url = f"https://doi.org/{doi}"
                cid = f"doi_{hashlib.md5(doi.encode()).hexdigest()[:10]}"
            else:
                url = f"https://europepmc.org/search?query={httpx.QueryParams({'q': title})}"
                cid = f"epmc_{hashlib.md5(title.encode()).hexdigest()[:10]}"

            citations.append(
                Citation(
                    id=cid,
                    index=idx,
                    pmid=pmid,
                    doi=doi,
                    title=title,
                    authors=authors,
                    journal=journal,
                    year=year,
                    volume=volume,
                    issue=issue,
                    pages=pages,
                    abstract=abstract,
                    url=url,
                    source="europe_pmc",
                    selected=True,
                )
            )
        return citations

    async def search_literature(
        self, queries: list[str], topic: str, max_results: int = 8
    ) -> list[Citation]:
        """Run concurrent PubMed & Europe PMC searches, deduplicate, and rank top 5-8."""
        clean_queries = [q.strip() for q in queries if q and q.strip()][:3]
        keyword_fallback = _simplify_query_keywords(topic)
        if keyword_fallback and keyword_fallback not in clean_queries:
            clean_queries.append(keyword_fallback)
        if not clean_queries:
            clean_queries = [topic]

        async with httpx.AsyncClient(timeout=20.0, headers=self.headers) as client:
            tasks = []
            for q in clean_queries[:3]:
                tasks.append(self.search_pubmed(client, q, retmax=8))
                tasks.append(self.search_europe_pmc(client, q, page_size=8))

            batches = await asyncio.gather(*tasks, return_exceptions=True)
            pool: list[Citation] = []
            for batch in batches:
                if isinstance(batch, list):
                    pool.extend(batch)

            # Broaden automatically if strict boolean queries returned too few articles
            if len(self._deduplicate(pool)) < 5:
                broad_queries = [
                    keyword_fallback,
                    f"{keyword_fallback} veterinary",
                ]
                extra_tasks = []
                for bq in broad_queries:
                    extra_tasks.append(self.search_pubmed(client, bq, retmax=10))
                    extra_tasks.append(self.search_europe_pmc(client, bq, page_size=10))
                extra_batches = await asyncio.gather(*extra_tasks, return_exceptions=True)
                for batch in extra_batches:
                    if isinstance(batch, list):
                        pool.extend(batch)

        deduped = self._deduplicate(pool)
        ranked = self._rank_citations(deduped, topic)
        selected = ranked[: max(5, min(8, max_results))] if len(ranked) >= 5 else ranked
        return [cit.model_copy(update={"index": idx, "selected": True}) for idx, cit in enumerate(selected, start=1)]

    @staticmethod
    def _deduplicate(pool: list[Citation]) -> list[Citation]:
        seen_pmid: dict[str, Citation] = {}
        seen_doi: set[str] = set()
        seen_title: set[str] = set()
        unique: list[Citation] = []

        # Prefer items with abstracts and PubMed IDs
        ordered = sorted(
            pool,
            key=lambda c: (
                1 if c.abstract else 0,
                1 if c.pmid else 0,
                1 if c.doi else 0,
                len(c.authors),
            ),
            reverse=True,
        )

        for cit in ordered:
            norm_title = re.sub(r"[^a-z0-9]", "", cit.title.lower())
            if cit.pmid and cit.pmid in seen_pmid:
                # Merge missing DOI or abstract if needed
                existing = seen_pmid[cit.pmid]
                if not existing.abstract and cit.abstract:
                    existing.abstract = cit.abstract
                if not existing.doi and cit.doi:
                    existing.doi = cit.doi
                continue
            if cit.doi and cit.doi.lower() in seen_doi:
                continue
            if norm_title in seen_title:
                continue

            if cit.pmid:
                seen_pmid[cit.pmid] = cit
            if cit.doi:
                seen_doi.add(cit.doi.lower())
            seen_title.add(norm_title)
            unique.append(cit)
        return unique

    @staticmethod
    def _rank_citations(citations: list[Citation], topic: str) -> list[Citation]:
        current_year = datetime.now().year
        topic_tokens = {
            tok
            for tok in re.findall(r"[a-z0-9]+", topic.lower())
            if len(tok) > 2 and tok not in STOPWORDS
        }

        def score(cit: Citation) -> float:
            pts = 0.0
            if cit.abstract:
                pts += 25.0 + min(len(cit.abstract) / 120.0, 10.0)
            if cit.pmid:
                pts += 12.0
            if cit.doi:
                pts += 6.0
            if cit.authors:
                pts += 5.0
            if cit.year:
                age = max(0, current_year - cit.year)
                if age <= 5:
                    pts += 18.0
                elif age <= 10:
                    pts += 12.0
                elif age <= 18:
                    pts += 5.0

            haystack = f"{cit.title} {cit.abstract}".lower()
            overlap = sum(1 for tok in topic_tokens if tok in haystack)
            pts += overlap * 6.0
            if any(v in haystack for v in ("veterinary", "cattle", "bovine", "ovine", "equine", "animal", "carcass", "zoonotic", "abattoir")):
                pts += 8.0
            return pts

        return sorted(citations, key=score, reverse=True)
