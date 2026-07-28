from __future__ import annotations

from pydantic import BaseModel


class SourceInfo(BaseModel):
    name: str
    enabled: bool


class SourcesResponse(BaseModel):
    sources: list[SourceInfo]
