from __future__ import annotations

from pydantic import BaseModel


class SourceInfo(BaseModel):
    name: str
    enabled: bool


class SourcesResponse(BaseModel):
    sources: list[SourceInfo]


class AuthorPapersResponse(BaseModel):
    author_name: str
    total_papers: int
    papers: list[dict]
