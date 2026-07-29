from __future__ import annotations

import arxiv

from app.models.paper import Paper, PaperSource
from app.services.sources.base import BasePaperSource


class ArxivSource(BasePaperSource):
    """Paper discovery adapter for arXiv."""

    name = "arxiv"

    def __init__(
        self,
        page_size: int = 10,
        num_retries: int = 3,
        delay_seconds: float = 3,
    ):
        self.client = arxiv.Client(
            page_size=page_size,
            num_retries=num_retries,
            delay_seconds=delay_seconds,
        )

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

    def search_by_author(self, author_name: str, max_results: int = 25) -> list[Paper]:
        author_query = f'au:"{author_name}"'
        search = arxiv.Search(
            query=author_query,
            max_results=max_results,
            sort_by=arxiv.SortCriterion.SubmittedDate,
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
