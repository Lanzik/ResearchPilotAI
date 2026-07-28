from __future__ import annotations

import httpx

from app.models.paper import Paper, PaperSource
from app.services.sources.base import BasePaperSource


class SemanticScholarSource(BasePaperSource):
    """Paper discovery adapter for Semantic Scholar."""

    name = "semantic_scholar"
    BASE_URL = "https://api.semanticscholar.org/graph/v1"

    def __init__(self, api_key: str | None = None, timeout: float = 30):
        self.api_key = api_key
        self.timeout = timeout

    def search(self, query: str, max_results: int = 10) -> list[Paper]:
        headers = {}
        if self.api_key:
            headers["x-api-key"] = self.api_key

        fields = "title,abstract,authors,year,citationCount,referenceCount,openAccessPdf,url,fieldsOfStudy,publicationDate"
        params = {"query": query, "limit": max_results, "fields": fields}

        with httpx.Client(base_url=self.BASE_URL, timeout=self.timeout) as client:
            response = client.get("/paper/search", params=params, headers=headers)
            response.raise_for_status()
            data = response.json()

        papers: list[Paper] = []
        for item in data.get("data", []):
            authors = [a.get("name") for a in item.get("authors", []) if a.get("name")]
            open_access_pdf = item.get("openAccessPdf")
            pdf_url = open_access_pdf.get("url") if isinstance(open_access_pdf, dict) else None

            paper = Paper(
                source=PaperSource.SEMANTIC_SCHOLAR,
                external_id=item.get("paperId", ""),
                title=item.get("title", "").strip(),
                abstract=(item.get("abstract") or "").strip(),
                authors=authors,
                categories=item.get("fieldsOfStudy") or [],
                published=None,
                updated=None,
                pdf_url=pdf_url,
                url=item.get("url") or f"https://www.semanticscholar.org/paper/{item.get('paperId', '')}",
                metadata={
                    "year": item.get("year"),
                    "citation_count": item.get("citationCount"),
                    "reference_count": item.get("referenceCount"),
                },
            )
            papers.append(paper)
        return papers
