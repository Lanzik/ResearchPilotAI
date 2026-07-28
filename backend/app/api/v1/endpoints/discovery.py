from __future__ import annotations

from fastapi import APIRouter

from app.schemas.discovery import SourceInfo, SourcesResponse
from app.services.discovery_factory import SOURCE_MAP

router = APIRouter(prefix="/discovery", tags=["discovery"])


@router.get("/sources", response_model=SourcesResponse)
def list_sources() -> SourcesResponse:
    """List paper sources available to the agentic search."""
    return SourcesResponse(
        sources=[SourceInfo(name=name, enabled=True) for name in SOURCE_MAP.keys()]
    )
