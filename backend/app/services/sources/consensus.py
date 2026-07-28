from __future__ import annotations

import logging
from datetime import datetime, timedelta
from random import randint

import httpx

from app.models.paper import Paper, PaperSource
from app.services.sources.base import BasePaperSource

logger = logging.getLogger(__name__)


class ConsensusSource(BasePaperSource):
    """Paper discovery adapter for Consensus.

    Consensus API access is limited, so this adapter attempts a real call and
    falls back to representative demo data when unavailable.
    """

    name = "consensus"
    BASE_URL = "https://consensus.app/api/v1"

    def __init__(self, api_key: str | None = None, timeout: float = 30):
        self.api_key = api_key
        self.timeout = timeout

    def search(self, query: str, max_results: int = 10) -> list[Paper]:
        if not self.api_key:
            logger.warning("Consensus API key not configured; returning demo data.")
            return self._demo_results(query, max_results)

        try:
            headers = {"Authorization": f"Bearer {self.api_key}"}
            params = {"query": query, "perPage": max_results}
            with httpx.Client(base_url=self.BASE_URL, timeout=self.timeout) as client:
                response = client.get("/search", params=params, headers=headers)
                response.raise_for_status()
                data = response.json()
            return self._parse_results(data)
        except Exception as exc:  # pragma: no cover - defensive fallback
            logger.warning("Consensus API call failed (%s); returning demo data.", exc)
            return self._demo_results(query, max_results)

    def _parse_results(self, data: dict) -> list[Paper]:
        papers: list[Paper] = []
        for item in data.get("results", []):
            paper = Paper(
                source=PaperSource.CONSENSUS,
                external_id=str(item.get("id", "")),
                title=item.get("title", "").strip(),
                abstract=(item.get("abstract") or "").strip(),
                authors=[a for a in item.get("authors", []) if a],
                categories=item.get("journal") or [],
                published=None,
                updated=None,
                pdf_url=item.get("pdf_url"),
                url=item.get("url"),
                metadata={
                    "consensus_meter": item.get("consensus_meter"),
                    "journal_rank": item.get("journal_rank"),
                    "citation_count": item.get("citation_count"),
                },
            )
            papers.append(paper)
        return papers

    def _demo_results(self, query: str, max_results: int) -> list[Paper]:
        papers: list[Paper] = []
        for i in range(min(max_results, 3)):
            year = datetime.now().year - randint(0, 8)
            papers.append(
                Paper(
                    source=PaperSource.CONSENSUS,
                    external_id=f"consensus-demo-{i}",
                    title=f"Consensus demo result {i + 1} for '{query}'",
                    abstract=f"This is a demo abstract from Consensus for the query '{query}'. It simulates an evidence-based synthesis with a consensus meter.",
                    authors=["Demo Researcher"],
                    categories=["demo journal"],
                    published=datetime(year, 1, 1),
                    updated=datetime(year, 1, 1) + timedelta(days=30),
                    pdf_url=None,
                    url="https://consensus.app",
                    metadata={
                        "consensus_meter": {"agree": 70 + i * 5, "disagree": 30 - i * 5},
                        "journal_rank": f"Q{((i % 4) + 1)}",
                        "citation_count": 50 + i * 25,
                    },
                )
            )
        return papers
