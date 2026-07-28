from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import TYPE_CHECKING

from app.services.ranking import RelevanceRanker
from app.services.sources.arxiv import ArxivSource
from app.services.sources.base import BasePaperSource
from app.services.sources.consensus import ConsensusSource
from app.services.sources.elicit import ElicitSource
from app.services.sources.openalex import OpenAlexSource
from app.services.sources.semantic_scholar import SemanticScholarSource

if TYPE_CHECKING:
    from app.models.paper import Paper

logger = logging.getLogger(__name__)


class PaperDiscoveryService:
    """Unified orchestrator that searches multiple paper sources."""

    def __init__(
        self,
        sources: list[BasePaperSource] | None = None,
        max_workers: int = 4,
        deduplicate: bool = True,
        ranker: RelevanceRanker | None = None,
    ):
        # Default MVP sources: free, keyless APIs only.
        self.sources = sources or [
            ArxivSource(),
            SemanticScholarSource(),
            OpenAlexSource(),
        ]
        self.max_workers = max_workers
        self.deduplicate = deduplicate
        self.ranker = ranker

    def search(self, query: str, max_results: int = 10) -> list[Paper]:
        """Search all configured sources, merge, deduplicate, and rank results."""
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
                    logger.warning("Source %s failed: %s", source.name, exc)

        if self.deduplicate:
            all_papers = self._deduplicate(all_papers)

        if self.ranker:
            all_papers = self.ranker.rank(query, all_papers)
        else:
            # Simple ranking: prefer papers with more citations, then more authors.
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
