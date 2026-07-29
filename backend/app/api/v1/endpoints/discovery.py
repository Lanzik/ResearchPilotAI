from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, Depends, Query

from app.models.paper import Paper
from app.schemas.discovery import AuthorPapersResponse, SourceInfo, SourcesResponse
from app.services.discovery_factory import SOURCE_MAP, build_discovery_service
from app.services.paper_discovery import PaperDiscoveryService

router = APIRouter(prefix="/discovery", tags=["discovery"])


@router.get("/sources", response_model=SourcesResponse)
def list_sources() -> SourcesResponse:
    """List paper sources available to the agentic search."""
    return SourcesResponse(
        sources=[SourceInfo(name=name, enabled=True) for name in SOURCE_MAP.keys()]
    )


def get_discovery_service() -> PaperDiscoveryService:
    return PaperDiscoveryService()


def _paper_to_dict(paper: Paper) -> dict:
    payload = asdict(paper)
    source = payload.get("source")
    if hasattr(source, "value"):
        payload["source"] = source.value
    return payload


@router.get("/authors/papers", response_model=AuthorPapersResponse)
def get_author_papers(
    author_name: str = Query(..., min_length=2, description="Author full or partial name"),
    max_results: int = Query(50, ge=1, le=200, description="Maximum papers to return"),
    sources: str | None = Query(
        default=None,
        description="Optional comma-separated source names (arxiv, semantic_scholar, openalex)",
    ),
    service: PaperDiscoveryService = Depends(get_discovery_service),
) -> AuthorPapersResponse:
    if sources:
        source_names = [name.strip() for name in sources.split(",") if name.strip()]
        service = build_discovery_service(source_names)
    papers = service.search_by_author(author_name=author_name, max_results=max_results)
    return AuthorPapersResponse(
        author_name=author_name,
        total_papers=len(papers),
        papers=[_paper_to_dict(paper) for paper in papers],
    )
