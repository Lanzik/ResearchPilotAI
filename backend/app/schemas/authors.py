from __future__ import annotations

from pydantic import BaseModel


class AuthorResult(BaseModel):
    author_id: str
    display_name: str
    source: str
    paper_count: int = 0
    institution: str = ""
    metadata: dict = {}


class AuthorSearchResponse(BaseModel):
    query: str
    total: int
    authors: list[AuthorResult]


class AuthorPaper(BaseModel):
    paper_id: str
    source: str
    title: str
    authors: list[str] = []
    year: int | None = None
    abstract: str = ""
    citation_count: int = 0
    pdf_url: str | None = None
    url: str | None = None
    categories: list[str] = []
    metadata: dict = {}


class AuthorPapersResponse(BaseModel):
    author_id: str
    total_papers: int
    papers: list[AuthorPaper]
