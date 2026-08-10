from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

from app.services.sources.arxiv import ArxivSource
from app.services.sources.base import BasePaperSource
from app.services.sources.openalex import OpenAlexSource
from app.services.sources.semantic_scholar import SemanticScholarSource
from app.models.paper import Paper

logger = logging.getLogger(__name__)


class PaperDiscoveryService:
    """Unified orchestrator that searches multiple paper sources."""

    def __init__(
        self,
        sources: list[BasePaperSource] | None = None,
        max_workers: int = 4,
        deduplicate: bool = True,
    ):
        self.sources = sources or [
            ArxivSource(),
            SemanticScholarSource(),
            OpenAlexSource(),
        ]
        self.max_workers = max_workers
        self.deduplicate = deduplicate
        self.source_errors: list[str] = []

    def search(self, query: str, max_results: int = 10) -> list[Paper]:
        """Search all configured sources, merge, deduplicate, and rank results."""
        self.source_errors = []
        if not self.sources:
            return []

        per_source = max(1, max_results // len(self.sources))
        all_papers: list[Paper] = []

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = {
                executor.submit(source.search, query, per_source): source
                for source in self.sources
            }
            for future in as_completed(futures):
                source = futures[future]
                try:
                    papers = future.result()
                    all_papers.extend(papers)
                except Exception as exc:
                    message = f"{source.name}: {exc}"
                    self.source_errors.append(message)
                    logger.warning("Source %s failed: %s", source.name, exc)

        if self.deduplicate:
            all_papers = self._deduplicate(all_papers)

        all_papers.sort(key=self._rank_score, reverse=True)
        return all_papers[:max_results]

    def search_by_author(self, author_name: str, max_results: int = 50) -> list[Paper]:
        """Search all configured sources for papers by a specific author."""
        self.source_errors = []
        if not self.sources:
            return []

        per_source = max(1, max_results // len(self.sources))
        all_papers: list[Paper] = []

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = {
                executor.submit(source.search_by_author, author_name, per_source): source
                for source in self.sources
            }
            for future in as_completed(futures):
                source = futures[future]
                try:
                    papers = future.result()
                    all_papers.extend(papers)
                except Exception as exc:
                    message = f"{source.name}: {exc}"
                    self.source_errors.append(message)
                    logger.warning("Author search failed on %s: %s", source.name, exc)

        if self.deduplicate:
            all_papers = self._deduplicate(all_papers)

        all_papers.sort(key=self._rank_score, reverse=True)
        return all_papers[:max_results]

    @staticmethod
    def _normalize_title(title: str) -> str:
        return " ".join(title.lower().split())

    @staticmethod
    def _deduplicate(papers: list[Paper]) -> list[Paper]:
        seen: set[str] = set()
        unique: list[Paper] = []
        for paper in papers:
            key = PaperDiscoveryService._normalize_title(paper.title)
            if key and key not in seen:
                seen.add(key)
                unique.append(paper)
        return unique

    @staticmethod
    def _rank_score(paper: Paper) -> tuple[float, float, float]:
        citation_count = paper.metadata.get("citation_count") or 0
        if isinstance(citation_count, dict):
            citation_count = sum(citation_count.values())
        return (
            float(citation_count),
            float(len(paper.authors)),
            float(len(paper.abstract)),
        )
