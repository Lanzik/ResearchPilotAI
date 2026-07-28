from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from app.schemas.vector import (
    VectorDeleteRequest,
    VectorIndexRequest,
    VectorIndexResponse,
    VectorSearchRequest,
    VectorSearchResponse,
    VectorSearchResult,
)
from app.services.vector_index import VectorIndexService

router = APIRouter(prefix="/vector", tags=["vector"])


def get_vector_index_service() -> VectorIndexService:
    return VectorIndexService()


@router.post("/index", response_model=VectorIndexResponse)
def index_paper(
    request: VectorIndexRequest,
    service: VectorIndexService = Depends(get_vector_index_service),
) -> VectorIndexResponse:
    """Chunk and index a paper in the vector store."""
    paper = request.paper.model_dump()
    result = service.index_paper(paper)
    return VectorIndexResponse(**result)


@router.post("/search", response_model=VectorSearchResponse)
def search_vector(
    request: VectorSearchRequest,
    service: VectorIndexService = Depends(get_vector_index_service),
) -> VectorSearchResponse:
    """Semantic search across indexed paper chunks."""
    results = service.search(request.query, top_k=request.top_k)
    return VectorSearchResponse(
        query=request.query,
        results=[VectorSearchResult(**r) for r in results],
        total=len(results),
    )


@router.post("/delete", response_model=dict[str, Any])
def delete_paper(
    request: VectorDeleteRequest,
    service: VectorIndexService = Depends(get_vector_index_service),
) -> dict[str, Any]:
    """Delete all chunks for a paper."""
    deleted = service.delete_paper(request.paper_id)
    return {"deleted": deleted}


@router.get("/stats", response_model=dict[str, Any])
def stats(
    service: VectorIndexService = Depends(get_vector_index_service),
) -> dict[str, Any]:
    """Return vector index statistics."""
    return {"collection": service.collection_name, "indexed_chunks": service.count()}
