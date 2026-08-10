"""Test endpoints: search papers and extract PDF sections (abstract, conclusion, …)."""

from __future__ import annotations

import re
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response

from app.models.paper import Paper
from app.schemas.paper_sections import (
    ExtractSectionsRequest,
    ExtractSectionsResponse,
    PaperSearchHit,
    PaperSearchResponse,
)
from app.services.discovery_factory import build_discovery_service
from app.services.paper_discovery import PaperDiscoveryService
from app.services.pdf_sections import download_pdf, extract_paper_sections

router = APIRouter(prefix="/paper-sections", tags=["paper-sections"])

_SAFE_FILENAME = re.compile(r"[^A-Za-z0-9._\- ]+")


def _safe_pdf_filename(name: str | None) -> str:
    base = (name or "paper").strip() or "paper"
    base = _SAFE_FILENAME.sub("", base).strip(" .") or "paper"
    if len(base) > 120:
        base = base[:120].rstrip(" .")
    if not base.lower().endswith(".pdf"):
        base = f"{base}.pdf"
    return base


def _validate_pdf_url(url: str) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise HTTPException(status_code=400, detail="pdf url must be http(s)")
    return url.strip()


def get_discovery_service() -> PaperDiscoveryService:
    return PaperDiscoveryService()


def _year_from_paper(paper: Paper) -> int | None:
    if paper.published:
        return paper.published.year
    meta = paper.metadata or {}
    year = meta.get("year")
    if isinstance(year, int):
        return year
    if isinstance(year, str) and year.isdigit():
        return int(year)
    return None


def _to_hit(paper: Paper) -> PaperSearchHit:
    pdf_url = paper.pdf_url
    return PaperSearchHit(
        id=paper.id,
        source=paper.source.value if hasattr(paper.source, "value") else str(paper.source),
        title=paper.title,
        abstract=paper.abstract or "",
        authors=paper.authors or [],
        year=_year_from_paper(paper),
        url=paper.url,
        pdf_url=pdf_url,
        has_pdf=bool(pdf_url),
    )


@router.get("/search", response_model=PaperSearchResponse)
def search_papers(
    q: str = Query(..., min_length=2, description="Search query"),
    max_results: int = Query(8, ge=1, le=30),
    sources: str | None = Query(
        default="arxiv",
        description="Comma-separated sources (prefer arxiv for PDFs). Empty = all.",
    ),
    service: PaperDiscoveryService = Depends(get_discovery_service),
) -> PaperSearchResponse:
    """Simple paper search for the section-extract test page."""
    if sources is not None and sources.strip():
        names = [n.strip() for n in sources.split(",") if n.strip()]
        service = build_discovery_service(names)
    papers = service.search(query=q, max_results=max_results)
    warnings = list(getattr(service, "source_errors", []) or [])
    if not papers and warnings:
        raise HTTPException(
            status_code=502,
            detail="; ".join(warnings),
        )
    hits = [_to_hit(p) for p in papers]
    return PaperSearchResponse(query=q, total=len(hits), papers=hits, warnings=warnings)


@router.get("/download")
def download_paper_pdf(
    url: str = Query(..., min_length=8, description="Direct PDF URL"),
    filename: str | None = Query(None, description="Suggested download filename"),
) -> Response:
    """Proxy a paper PDF so the browser can save it as a file download."""
    pdf_url = _validate_pdf_url(url)
    try:
        data = download_pdf(pdf_url)
    except Exception as exc:  # noqa: BLE001 — surface fetch errors to client
        raise HTTPException(status_code=502, detail=f"PDF download failed: {exc}") from exc

    safe_name = _safe_pdf_filename(filename)
    return Response(
        content=data,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{safe_name}"',
            "Cache-Control": "private, max-age=3600",
        },
    )


@router.post("/extract", response_model=ExtractSectionsResponse)
def extract_sections(request: ExtractSectionsRequest) -> ExtractSectionsResponse:
    """Download PDF (if needed) and split into abstract / conclusion / other sections."""
    if not request.pdf_url and not request.full_text and not request.abstract:
        raise HTTPException(
            status_code=400,
            detail="Provide pdf_url, full_text, or abstract.",
        )
    result = extract_paper_sections(
        pdf_url=request.pdf_url,
        title=request.title,
        paper_id=request.paper_id,
        source_abstract=request.abstract,
        full_text=request.full_text,
    )
    payload = result.to_dict()
    return ExtractSectionsResponse(**payload)
