from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, Depends, Query

from app.schemas.authors import AuthorPaper, AuthorPapersResponse, AuthorResult, AuthorSearchResponse
from app.services.author_discovery import AuthorDiscoveryService

router = APIRouter(prefix="/authors", tags=["authors"])


def get_author_discovery_service() -> AuthorDiscoveryService:
    return AuthorDiscoveryService()


@router.get("/search", response_model=AuthorSearchResponse)
def search_authors(
    q: str = Query(..., min_length=2, description="Author name to search"),
    max_results: int = Query(10, ge=1, le=50),
    service: AuthorDiscoveryService = Depends(get_author_discovery_service),
) -> AuthorSearchResponse:
    """Search for authors by name across OpenAlex and Semantic Scholar."""
    authors = service.search_authors(query=q, max_results=max_results)
    return AuthorSearchResponse(
        query=q,
        total=len(authors),
        authors=[
            AuthorResult(
                author_id=a.author_id,
                display_name=a.display_name,
                source=a.source,
                paper_count=a.paper_count,
                institution=a.institution,
                metadata=a.metadata,
            )
            for a in authors
        ],
    )


@router.get("/{author_id:path}/papers", response_model=AuthorPapersResponse)
def get_author_papers(
    author_id: str,
    max_results: int = Query(50, ge=1, le=200),
    service: AuthorDiscoveryService = Depends(get_author_discovery_service),
) -> AuthorPapersResponse:
    """Fetch papers for a canonical author_id (e.g. 'openalex:A123' or 's2:456')."""
    papers = service.get_author_papers(author_id=author_id, max_results=max_results)
    return AuthorPapersResponse(
        author_id=author_id,
        total_papers=len(papers),
        papers=[
            AuthorPaper(
                paper_id=p.paper_id,
                source=p.source,
                title=p.title,
                authors=p.authors,
                year=p.year,
                abstract=p.abstract,
                citation_count=p.citation_count,
                pdf_url=p.pdf_url,
                url=p.url,
                categories=p.categories,
                metadata=p.metadata,
            )
            for p in papers
        ],
    )
