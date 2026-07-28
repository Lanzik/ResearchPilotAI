from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.schemas.doctags import DocTagsRequest, DocTagsResponse
from app.schemas.discovery import (
    ArxivContentResponse,
    PaperResponse,
    PdfParseRequest,
    PdfParseResponse,
    RankRequest,
    RankResponse,
    RankedPaperResponse,
    SearchRequest,
    SearchResponse,
    SourceInfo,
    SourcesResponse,
)
from app.services.paper_discovery import PaperDiscoveryService
from app.services.pdf import PdfService
from app.services.ranking import RelevanceRanker
from app.services.sources.arxiv import ArxivSource
from app.services.sources.openalex import OpenAlexSource
from app.services.sources.semantic_scholar import SemanticScholarSource

router = APIRouter(prefix="/discovery", tags=["discovery"])


_SOURCE_MAP = {
    "arxiv": ArxivSource,
    "semantic_scholar": SemanticScholarSource,
    "openalex": OpenAlexSource,
}


def get_discovery_service() -> PaperDiscoveryService:
    return PaperDiscoveryService()


def get_ranker() -> RelevanceRanker:
    return RelevanceRanker()


def get_pdf_service() -> PdfService:
    return PdfService()


def get_arxiv_source() -> ArxivSource:
    return ArxivSource()


def _build_discovery_service(source_names: list[str]) -> PaperDiscoveryService:
    """Create a discovery service limited to the requested sources."""
    sources = []
    for name in source_names:
        cls = _SOURCE_MAP.get(name)
        if cls is not None:
            sources.append(cls())
    if not sources:
        return PaperDiscoveryService()
    return PaperDiscoveryService(sources=sources)


@router.post("/search", response_model=SearchResponse)
def search_papers(
    request: SearchRequest,
    service: PaperDiscoveryService = Depends(get_discovery_service),
    ranker: RelevanceRanker = Depends(get_ranker),
) -> SearchResponse:
    """Search for papers across selected sources, optionally ranked by relevance."""
    if request.sources:
        service = _build_discovery_service(request.sources)

    service.deduplicate = request.deduplicate
    service.ranker = ranker
    papers = service.search(query=request.query, max_results=request.max_results)

    return SearchResponse(
        query=request.query,
        total=len(papers),
        papers=[
            PaperResponse(
                id=paper.id,
                source=paper.source.value,  # type: ignore[arg-type]
                external_id=paper.external_id,
                title=paper.title,
                abstract=paper.abstract,
                authors=paper.authors,
                categories=paper.categories,
                published=paper.published,
                updated=paper.updated,
                pdf_url=paper.pdf_url,
                url=paper.url,
                metadata=paper.metadata,
            )
            for paper in papers
        ],
    )


@router.get("/sources", response_model=SourcesResponse)
def list_sources() -> SourcesResponse:
    """List available paper discovery sources."""
    return SourcesResponse(
        sources=[
            SourceInfo(name=name, enabled=True)
            for name in _SOURCE_MAP.keys()
        ]
    )


@router.get("/arxiv/{arxiv_id}/content", response_model=ArxivContentResponse)
def fetch_arxiv_content(
    arxiv_id: str,
    arxiv: ArxivSource = Depends(get_arxiv_source),
) -> ArxivContentResponse:
    """Fetch a paper from arXiv and extract its PDF text."""
    try:
        result = arxiv.fetch_pdf_text(arxiv_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    paper = result["paper"]
    return ArxivContentResponse(
        paper=PaperResponse(
            id=paper.id,
            source=paper.source.value,  # type: ignore[arg-type]
            external_id=paper.external_id,
            title=paper.title,
            abstract=paper.abstract,
            authors=paper.authors,
            categories=paper.categories,
            published=paper.published,
            updated=paper.updated,
            pdf_url=paper.pdf_url,
            url=paper.url,
            metadata=paper.metadata,
        ),
        text=result["text"],
        word_count=result.get("word_count", len(result["text"].split())),
        page_count=result.get("page_count", 0),
        pdf_metadata=result.get("metadata", {}),
    )


@router.post("/rank", response_model=RankResponse)
def rank_papers(
    request: RankRequest,
    ranker: RelevanceRanker = Depends(get_ranker),
) -> RankResponse:
    """Rank a list of papers by relevance to a query."""
    from app.models.paper import Paper, PaperSource

    papers = [
        Paper(
            source=PaperSource.ARXIV,
            external_id=f"rank-{i}",
            title=p.title,
            abstract=p.abstract,
            authors=p.authors,
            categories=p.categories,
        )
        for i, p in enumerate(request.papers)
    ]

    ranked = ranker.rank(request.query, papers)

    return RankResponse(
        query=request.query,
        papers=[
            RankedPaperResponse(
                title=p.title,
                abstract=p.abstract,
                authors=p.authors,
                categories=p.categories,
                relevance_score=p.metadata.get("relevance_score", 0.0),
            )
            for p in ranked
        ],
    )


@router.post("/pdf/parse", response_model=PdfParseResponse)
def parse_pdf(
    request: PdfParseRequest,
    pdf_service: PdfService = Depends(get_pdf_service),
) -> PdfParseResponse:
    """Download and parse a PDF from any public URL."""
    try:
        result = pdf_service.parse(request.url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("PDF parsing failed")
        raise HTTPException(status_code=500, detail=f"Failed to parse PDF: {exc}") from exc

    return PdfParseResponse(
        url=result["url"],
        text=result["text"],
        word_count=result["word_count"],
        page_count=result["page_count"],
        metadata=result["metadata"],
    )


@router.post("/doctags", response_model=DocTagsResponse)
def convert_to_doctags(request: DocTagsRequest) -> DocTagsResponse:
    """Convert search result papers into a structured DocTags format for saving."""
    converted: list[dict] = []
    for paper in request.papers:
        tags = list(paper.get("categories", []))
        tags.append(paper.get("source", "unknown"))
        tags = list(dict.fromkeys(t.lower() for t in tags if t))

        converted.append(
            {
                "doctags_version": "1.0",
                "document_type": "research_paper",
                "title": paper.get("title", ""),
                "authors": paper.get("authors", []),
                "abstract": paper.get("abstract", ""),
                "published": paper.get("published"),
                "source": paper.get("source", "unknown"),
                "external_id": paper.get("external_id", ""),
                "url": paper.get("url"),
                "pdf_url": paper.get("pdf_url"),
                "categories": paper.get("categories", []),
                "tags": tags,
                "metadata": paper.get("metadata", {}),
                "notes": "",
            }
        )

    return DocTagsResponse(papers=converted)
