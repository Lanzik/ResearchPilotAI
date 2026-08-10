from __future__ import annotations

import os
import time

import httpx

from app.models.paper import Paper, PaperSource
from app.services.sources.base import BasePaperSource


class OpenAlexSource(BasePaperSource):
    """Paper discovery adapter for OpenAlex."""

    name = "openalex"
    BASE_URL = "https://api.openalex.org"

    def __init__(
        self,
        mailto: str | None = None,
        api_key: str | None = None,
        timeout: float = 30,
    ):
        if mailto is None:
            mailto = os.getenv("OPENALEX_MAILTO")
        if api_key is None:
            api_key = os.getenv("OPENALEX_API_KEY")
        self.mailto = (mailto or "").strip() or None
        self.api_key = (api_key or "").strip() or None
        self.timeout = timeout

    def search(self, query: str, max_results: int = 10) -> list[Paper]:
        params = {
            "search": query,
            "per-page": max_results,
            "sort": "relevance_score:desc",
        }
        data = self._get_json("/works", params=params)
        papers: list[Paper] = []
        for item in data.get("results", []):
            papers.append(self._to_paper(item))
        return papers

    def search_by_author(self, author_name: str, max_results: int = 25) -> list[Paper]:
        author_results = self._get_json(
            "/authors",
            params={"search": author_name, "per-page": 1},
        ).get("results", [])
        if not author_results:
            return []

        top_author = author_results[0]
        author_id = top_author.get("id")
        if not author_id:
            return []

        works_data = self._get_json(
            "/works",
            params={"filter": f"author.id:{author_id}", "per-page": max_results},
        )

        papers: list[Paper] = []
        for item in works_data.get("results", []):
            paper = self._to_paper(item)
            paper.metadata["matched_author"] = author_name
            paper.metadata["matched_author_id"] = author_id
            papers.append(paper)
        return papers

    def _auth_params(self, params: dict) -> dict:
        out = dict(params)
        if self.api_key:
            out["api_key"] = self.api_key
        if self.mailto:
            out["mailto"] = self.mailto
        return out

    def _get_json(self, path: str, params: dict) -> dict:
        last_error: Exception | None = None
        with httpx.Client(base_url=self.BASE_URL, timeout=self.timeout) as client:
            for attempt in range(3):
                response = client.get(path, params=self._auth_params(params))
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
                    if response.status_code in {401, 403}:
                        raise RuntimeError(
                            "OpenAlex rejected the request. Set a valid OPENALEX_API_KEY "
                            "(free at https://openalex.org/settings/api)."
                        ) from exc
                    if response.status_code == 429:
                        raise RuntimeError(
                            "OpenAlex rate/budget limit reached. Set OPENALEX_API_KEY "
                            "for higher daily quota, or retry later."
                        ) from exc
                    raise
                return response.json()
        if last_error:
            raise last_error
        return {}

    @staticmethod
    def _pdf_url(item: dict) -> str | None:
        open_access = item.get("open_access", {}) or {}
        oa_url = open_access.get("oa_url")
        if oa_url:
            return oa_url
        for loc_key in ("best_oa_location", "primary_location"):
            loc = item.get(loc_key, {}) or {}
            pdf_url = loc.get("pdf_url")
            if pdf_url:
                return pdf_url
        ids = item.get("ids") or {}
        if isinstance(ids, dict):
            arxiv_url = ids.get("arxiv")
            if isinstance(arxiv_url, str) and "arxiv.org" in arxiv_url:
                arxiv_id = arxiv_url.rstrip("/").split("/")[-1]
                if arxiv_id:
                    return f"https://arxiv.org/pdf/{arxiv_id}"
        return None

    def _to_paper(self, item: dict) -> Paper:
        authors = [
            a.get("author", {}).get("display_name")
            for a in item.get("authorships", [])
            if a.get("author", {}).get("display_name")
        ]
        primary_location = item.get("primary_location", {}) or {}
        landing_url = primary_location.get("landing_page_url")
        publication_year = item.get("publication_year")

        return Paper(
            source=PaperSource.OPENALEX,
            external_id=item.get("id", "").split("/")[-1],
            title=item.get("display_name", "").strip(),
            abstract=self._reconstruct_abstract(item.get("abstract_inverted_index")),
            authors=authors,
            categories=[c.get("display_name") for c in item.get("concepts", []) if c.get("display_name")],
            published=None,
            updated=None,
            pdf_url=self._pdf_url(item),
            url=landing_url or item.get("id"),
            metadata={
                "cited_by_count": item.get("cited_by_count"),
                "citation_count": item.get("cited_by_count"),
                "publication_date": item.get("publication_date"),
                "year": publication_year,
                "type": item.get("type"),
            },
        )

    @staticmethod
    def _reconstruct_abstract(abstract_inverted_index: dict | None) -> str:
        if not abstract_inverted_index:
            return ""

        # Build a position -> word mapping
        positions: dict[int, str] = {}
        for word, indices in abstract_inverted_index.items():
            for idx in indices:
                positions[idx] = word

        if not positions:
            return ""

        # Sort by position and join words
        max_index = max(positions.keys())
        words = [positions.get(i, "") for i in range(max_index + 1)]
        return " ".join(words).strip()
