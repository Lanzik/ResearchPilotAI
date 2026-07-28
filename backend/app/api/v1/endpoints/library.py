from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.base import get_db
from app.schemas.library import SavedPaperCreate, SavedPaperListResponse, SavedPaperResponse
from app.services.database import DatabaseService

router = APIRouter(prefix="/library", tags=["library"])


def get_db_service(db: Session = Depends(get_db)) -> DatabaseService:
    return DatabaseService(db)


@router.post("/papers", response_model=SavedPaperResponse)
def save_paper(
    paper: SavedPaperCreate,
    service: DatabaseService = Depends(get_db_service),
) -> SavedPaperResponse:
    """Save a paper to the local metadata database."""
    record = service.save_paper(paper.model_dump())
    return SavedPaperResponse(**record.to_dict())


@router.get("/papers", response_model=SavedPaperListResponse)
def list_papers(
    limit: int = 100,
    offset: int = 0,
    service: DatabaseService = Depends(get_db_service),
) -> SavedPaperListResponse:
    """List saved papers in the local library."""
    records = service.list_papers(limit=limit, offset=offset)
    return SavedPaperListResponse(
        total=service.count(),
        papers=[SavedPaperResponse(**r.to_dict()) for r in records],
    )


@router.get("/papers/search", response_model=SavedPaperListResponse)
def search_saved_papers(
    query: str,
    limit: int = 100,
    service: DatabaseService = Depends(get_db_service),
) -> SavedPaperListResponse:
    """Search saved papers by title, abstract, or source."""
    records = service.search_papers(query=query, limit=limit)
    return SavedPaperListResponse(
        total=len(records),
        papers=[SavedPaperResponse(**r.to_dict()) for r in records],
    )


@router.get("/papers/{paper_id}", response_model=SavedPaperResponse)
def get_paper(
    paper_id: int,
    service: DatabaseService = Depends(get_db_service),
) -> SavedPaperResponse:
    """Get a single saved paper by its database ID."""
    record = service.get_by_id(paper_id)
    if not record:
        raise HTTPException(status_code=404, detail="Paper not found")
    return SavedPaperResponse(**record.to_dict())


@router.delete("/papers/{paper_id}", response_model=dict)
def delete_paper(
    paper_id: int,
    service: DatabaseService = Depends(get_db_service),
) -> dict:
    """Delete a saved paper by its database ID."""
    deleted = service.delete_paper(paper_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Paper not found")
    return {"deleted": True}
