from __future__ import annotations

from app.services.paper_discovery import PaperDiscoveryService
from app.services.sources.arxiv import ArxivSource
from app.services.sources.openalex import OpenAlexSource
from app.services.sources.semantic_scholar import SemanticScholarSource

SOURCE_MAP = {
    "arxiv": ArxivSource,
    "semantic_scholar": SemanticScholarSource,
    "openalex": OpenAlexSource,
}


def build_discovery_service(source_names: list[str]) -> PaperDiscoveryService:
    """Create a discovery service limited to the requested sources."""
    sources = []
    for name in source_names:
        cls = SOURCE_MAP.get(name)
        if cls is not None:
            sources.append(cls())
    if not sources:
        return PaperDiscoveryService()
    return PaperDiscoveryService(sources=sources)
