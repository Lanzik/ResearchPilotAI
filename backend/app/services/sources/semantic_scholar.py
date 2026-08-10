from __future__ import annotations

import os
import time

import httpx

from app.models.paper import Paper, PaperSource
from app.services.sources.base import BasePaperSource


class SemanticScholarSource(BasePaperSource):
    """Paper discovery adapter for Semantic Scholar."""

    name = "semantic_scholar"
    BASE_URL = "https://api.semanticscholar.org/graph/v1"
    _PAPER_FIELDS = (
        "title,abstract,authors,year,citationCount,referenceCount,"
        "openAccessPdf,url,fieldsOfStudy,publicationDate,externalIds"
    )

    def __init__(self, api_key: str | None = None, timeout: float = 30):
        if api_key is None:
            api_key = os.getenv("SEMANTIC_SCHOLAR_API_KEY") or os.getenv("S2_API_KEY")
        self.api_key = (api_key or "").strip() or None
        self.timeout = timeout

    def search(self, query: str, max_results: int = 10) -> list[Paper]:
        params = {"query": query, "limit": max_results, "fields": self._PAPER_FIELDS}
        data = self._get_json("/paper/search", params=params)
        papers: list[Paper] = []
        for item in data.get("data", []):
            papers.append(self._to_paper(item))
        return papers

    def search_by_author(self, author_name: str, max_results: int = 25) -> list[Paper]:
        authors_data = self._get_json(
            "/author/search",
            params={"query": author_name, "limit": 1, "fields": "name,paperCount"},
        ).get("data", [])
        if not authors_data:
            return []

        author_id = authors_data[0].get("authorId")
        if not author_id:
            return []

        papers_data = self._get_json(
            f"/author/{author_id}/papers",
            params={"limit": max_results, "fields": self._PAPER_FIELDS},
        ).get("data", [])

        papers: list[Paper] = []
        for item in papers_data:
            # Author papers endpoint nests actual paper object.
            paper_raw = item.get("paper") if isinstance(item.get("paper"), dict) else item
            paper = self._to_paper(paper_raw)
            paper.metadata["matched_author"] = author_name
            paper.metadata["matched_author_id"] = author_id
            papers.append(paper)
        return papers

    def _headers(self) -> dict[str, str]:
        headers: dict[str, str] = {}
        if self.api_key:
            headers["x-api-key"] = self.api_key
        return headers

    def _get_json(self, path: str, params: dict) -> dict:
        last_error: Exception | None = None
        with httpx.Client(base_url=self.BASE_URL, timeout=self.timeout) as client:
            for attempt in range(3):
                response = client.get(path, params=params, headers=self._headers())
                if response.status_code == 429 and attempt < 2:
                    retry_after = response.headers.get("Retry-After")
                    try:
                        delay = min(float(retry_after), 5.0) if retry_after else 1.5 * (attempt + 1)
                    except ValueError:
                        delay = 1.5 * (attempt + 1)
                    time.sleep(delay)
                    continue
                try:
                    response.raise_for_status()
                except httpx.HTTPStatusError as exc:
                    last_error = exc
                    if response.status_code == 429:
                        hint = (
                            "Semantic Scholar rate-limited this request. "
                            "Set SEMANTIC_SCHOLAR_API_KEY (or S2_API_KEY) for higher limits."
                        )
                        raise RuntimeError(hint) from exc
                    raise
                return response.json()
        if last_error:
            raise last_error
        return {}

    @staticmethod
    def _pdf_url(item: dict) -> str | None:
        open_access_pdf = item.get("openAccessPdf")
        if isinstance(open_access_pdf, dict):
            url = open_access_pdf.get("url")
            if url:
                return url
        external_ids = item.get("externalIds") or {}
        if isinstance(external_ids, dict):
            arxiv_id = external_ids.get("ArXiv") or external_ids.get("arxiv")
            if arxiv_id:
                return f"https://arxiv.org/pdf/{arxiv_id}"
        return None

    @classmethod
    def _to_paper(cls, item: dict) -> Paper:
        authors = [a.get("name") for a in item.get("authors", []) if a.get("name")]
        return Paper(
            source=PaperSource.SEMANTIC_SCHOLAR,
            external_id=item.get("paperId", ""),
            title=item.get("title", "").strip(),
            abstract=(item.get("abstract") or "").strip(),
            authors=authors,
            categories=item.get("fieldsOfStudy") or [],
            published=None,
            updated=None,
            pdf_url=cls._pdf_url(item),
            url=item.get("url") or f"https://www.semanticscholar.org/paper/{item.get('paperId', '')}",
            metadata={
                "year": item.get("year"),
                "citation_count": item.get("citationCount"),
                "reference_count": item.get("referenceCount"),
                "external_ids": item.get("externalIds") or {},
            },
        )
