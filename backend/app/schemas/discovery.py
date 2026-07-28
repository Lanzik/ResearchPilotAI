from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class PaperSourceEnum(str, Enum):
    arxiv = "arxiv"
    semantic_scholar = "semantic_scholar"
    openalex = "openalex"
    elicit = "elicit"
    consensus = "consensus"


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Search query string")
    max_results: int = Field(10, ge=1, le=50, description="Maximum number of results")
    deduplicate: bool = Field(True, description="Remove duplicate titles")
    sources: list[str] = Field(default_factory=list, description="Sources to search (arxiv, semantic_scholar, openalex). Empty means all configured sources.")


class PaperResponse(BaseModel):
    id: str
    source: PaperSourceEnum
    external_id: str
    title: str
    abstract: str
    authors: list[str] = []
    categories: list[str] = []
    published: datetime | None = None
    updated: datetime | None = None
    pdf_url: str | None = None
    url: str | None = None
    metadata: dict = {}


class SearchResponse(BaseModel):
    query: str
    total: int
    papers: list[PaperResponse]


class SourceInfo(BaseModel):
    name: str
    enabled: bool


class SourcesResponse(BaseModel):
    sources: list[SourceInfo]


class ArxivContentResponse(BaseModel):
    paper: PaperResponse
    text: str
    word_count: int
    page_count: int
    pdf_metadata: dict = {}


class RankablePaper(BaseModel):
    title: str
    abstract: str = ""
    authors: list[str] = []
    categories: list[str] = []


class RankRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Query to rank papers against")
    papers: list[RankablePaper] = Field(..., min_length=1, description="Papers to rank")


class RankedPaperResponse(BaseModel):
    title: str
    abstract: str
    authors: list[str]
    categories: list[str]
    relevance_score: float


class RankResponse(BaseModel):
    query: str
    papers: list[RankedPaperResponse]


class PdfParseRequest(BaseModel):
    url: str = Field(..., min_length=1, description="URL of the PDF to parse")


class PdfParseResponse(BaseModel):
    url: str
    text: str
    word_count: int
    page_count: int
    metadata: dict = {}
