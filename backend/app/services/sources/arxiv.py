from __future__ import annotations

import arxiv

from app.models.paper import Paper, PaperSource
from app.services.pdf import PdfService
from app.services.sources.base import BasePaperSource


class ArxivSource(BasePaperSource):
    """Paper discovery adapter for arXiv."""

    name = "arxiv"

    def __init__(
        self,
        page_size: int = 10,
        num_retries: int = 3,
        delay_seconds: float = 3,
        pdf_service: PdfService | None = None,
    ):
        self.client = arxiv.Client(
            page_size=page_size,
            num_retries=num_retries,
            delay_seconds=delay_seconds,
        )
        self.pdf_service = pdf_service or PdfService()

    def get_by_id(self, arxiv_id: str) -> Paper | None:
        """Fetch a single arXiv paper by its ID."""
        search = arxiv.Search(id_list=[arxiv_id])
        for result in self.client.results(search):
            return self._to_paper(result)
        return None

    def fetch_pdf_text(self, arxiv_id: str) -> dict:
        """Download a paper PDF and extract its text content.

        Returns a dict with `paper` metadata and `text` content.
        """
        paper = self.get_by_id(arxiv_id)
        if not paper:
            raise ValueError(f"Paper not found: {arxiv_id}")
        if not paper.pdf_url:
            raise ValueError(f"No PDF available for: {arxiv_id}")

        parsed = self.pdf_service.parse(paper.pdf_url)
        return {"paper": paper, **parsed}

    def search(self, query: str, max_results: int = 10) -> list[Paper]:
        search = arxiv.Search(
            query=query,
            max_results=max_results,
            sort_by=arxiv.SortCriterion.Relevance,
        )

        papers: list[Paper] = []
        for result in self.client.results(search):
            papers.append(self._to_paper(result))
        return papers

    def _to_paper(self, result: arxiv.Result) -> Paper:
        return Paper(
            source=PaperSource.ARXIV,
            external_id=result.get_short_id(),
            title=result.title.strip(),
            abstract=result.summary.strip(),
            authors=[author.name for author in result.authors],
            categories=result.categories,
            published=result.published,
            updated=result.updated,
            pdf_url=result.pdf_url,
            url=result.entry_id,
            metadata={"primary_category": result.primary_category},
        )
