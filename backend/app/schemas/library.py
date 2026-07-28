from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel


class SavedPaperCreate(BaseModel):
    id: str | None = None
    source: str
    external_id: str
    title: str
    abstract: str = ""
    authors: list[str] = []
    categories: list[str] = []
    published: datetime | None = None
    url: str | None = None
    pdf_url: str | None = None
    metadata: dict[str, Any] = {}


class SavedPaperResponse(BaseModel):
    id: int
    paper_id: str
    source: str
    external_id: str
    title: str
    abstract: str
    authors: list[str]
    categories: list[str]
    published: str | None
    url: str | None
    pdf_url: str | None
    metadata: dict[str, Any]
    created_at: str | None
    updated_at: str | None


class SavedPaperListResponse(BaseModel):
    total: int
    papers: list[SavedPaperResponse]
