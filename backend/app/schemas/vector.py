from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class VectorIndexPaper(BaseModel):
    id: str | None = None
    source: str
    external_id: str
    title: str = ""
    abstract: str = ""
    text: str = ""


class VectorIndexRequest(BaseModel):
    paper: VectorIndexPaper


class VectorIndexResponse(BaseModel):
    paper_id: str
    chunks_indexed: int


class VectorSearchRequest(BaseModel):
    query: str
    top_k: int = Field(default=5, ge=1, le=100)


class VectorSearchResult(BaseModel):
    id: str
    score: float
    text: str
    metadata: dict[str, Any]


class VectorSearchResponse(BaseModel):
    query: str
    results: list[VectorSearchResult]
    total: int


class VectorDeleteRequest(BaseModel):
    paper_id: str
