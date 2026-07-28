from __future__ import annotations

import logging
from datetime import datetime, timedelta
from random import randint

import httpx

from app.models.paper import Paper, PaperSource
from app.services.sources.base import BasePaperSource

logger = logging.getLogger(__name__)


class ElicitSource(BasePaperSource):
    """Paper discovery adapter for Elicit.

    Elicit's API access is limited, so this adapter attempts a real call and
    falls back to representative demo data when unavailable.
    """

    name = "elicit"
    BASE_URL = "https://elicit.com/api/v1"

    def __init__(self, api_key: str | None = None, timeout: float = 30):
        self.api_key = api_key
        self.timeout = timeout

    def search(self, query: str, max_results: int = 10) -> list[Paper]:
        if not self.api_key:
            logger.warning("Elicit API key not configured; returning demo data.")
            return self._demo_results(query, max_results)

        try:
            headers = {"Authorization": f"Bearer {self.api_key}"}
            payload = {"query": query, "numberOfPaperResults": max_results}
            with httpx.Client(base_url=self.BASE_URL, timeout=self.timeout) as client:
                response = client.post("/search", json=payload, headers=headers)
                response.raise_for_status()
                data = response.json()
            return self._parse_results(data)
        except Exception as exc:  # pragma: no cover - defensive fallback
            logger.warning("Elicit API call failed (%s); returning demo data.", exc)
            return self._demo_results(query, max_results)

    def _parse_results(self, data: dict) -> list[Paper]:
        papers: list[Paper] = []
        for item in data.get("results", []):
            paper = Paper(
                source=PaperSource.ELICIT,
                external_id=str(item.get("id", "")),
                title=item.get("title", "").strip(),
                abstract=(item.get("abstract") or "").strip(),
                authors=[a for a in item.get("authors", []) if a],
                categories=item.get("keywords") or [],
                published=None,
                updated=None,
                pdf_url=item.get("pdf_url"),
                url=item.get("url"),
                metadata={
                    "sample_size": item.get("sample_size"),
                    "methodology": item.get("methodology"),
                    "key_finding": item.get("key_finding"),
                },
            )
            papers.append(paper)
        return papers

    def _demo_results(self, query: str, max_results: int) -> list[Paper]:
        papers: list[Paper] = []
        for i in range(min(max_results, 3)):
            year = datetime.now().year - randint(0, 5)
            papers.append(
                Paper(
                    source=PaperSource.ELICIT,
                    external_id=f"elicit-demo-{i}",
                    title=f"Elicit demo result {i + 1} for '{query}'",
                    abstract=f"This is a demo abstract from Elicit for the query '{query}'. It includes sample size, methodology, and key findings placeholders.",
                    authors=["Demo Author"],
                    categories=["demo"],
                    published=datetime(year, 1, 1),
                    updated=datetime(year, 1, 1) + timedelta(days=30),
                    pdf_url=None,
                    url="https://elicit.com",
                    metadata={
                        "sample_size": 100 + i * 50,
                        "methodology": "demo methodology",
                        "key_finding": "demo finding",
                    },
                )
            )
        return papers
