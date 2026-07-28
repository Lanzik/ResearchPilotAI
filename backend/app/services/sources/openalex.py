from __future__ import annotations

import httpx

from app.models.paper import Paper, PaperSource
from app.services.sources.base import BasePaperSource


class OpenAlexSource(BasePaperSource):
    """Paper discovery adapter for OpenAlex (free, no API key required)."""

    name = "openalex"
    BASE_URL = "https://api.openalex.org"

    def __init__(self, mailto: str | None = None, timeout: float = 30):
        self.mailto = mailto
        self.timeout = timeout

    def search(self, query: str, max_results: int = 10) -> list[Paper]:
        params = {
            "search": query,
            "per-page": max_results,
            "sort": "relevance_score:desc",
        }
        if self.mailto:
            params["mailto"] = self.mailto

        with httpx.Client(base_url=self.BASE_URL, timeout=self.timeout) as client:
            response = client.get("/works", params=params)
            response.raise_for_status()
            data = response.json()

        papers: list[Paper] = []
        for item in data.get("results", []):
            authors = [
                a.get("author", {}).get("display_name")
                for a in item.get("authorships", [])
                if a.get("author", {}).get("display_name")
            ]
            open_access = item.get("open_access", {}) or {}
            pdf_url = open_access.get("oa_url")
            primary_location = item.get("primary_location", {}) or {}
            landing_url = primary_location.get("landing_page_url")

            paper = Paper(
                source=PaperSource.OPENALEX,
                external_id=item.get("id", "").split("/")[-1],
                title=item.get("display_name", "").strip(),
                abstract=self._reconstruct_abstract(item.get("abstract_inverted_index")),
                authors=authors,
                categories=[c.get("display_name") for c in item.get("concepts", []) if c.get("display_name")],
                published=None,
                updated=None,
                pdf_url=pdf_url,
                url=landing_url or item.get("id"),
                metadata={
                    "cited_by_count": item.get("cited_by_count"),
                    "publication_date": item.get("publication_date"),
                    "type": item.get("type"),
                },
            )
            papers.append(paper)
        return papers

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
