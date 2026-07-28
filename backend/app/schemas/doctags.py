from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class DocTagPaper(BaseModel):
    """Structured document tag format for a saved research paper."""

    doctags_version: str = Field(default="1.0", description="DocTags format version")
    document_type: str = Field(default="research_paper")
    title: str
    authors: list[str] = []
    abstract: str = ""
    published: datetime | None = None
    source: str
    external_id: str
    url: str | None = None
    pdf_url: str | None = None
    categories: list[str] = []
    tags: list[str] = Field(
        default_factory=list,
        description="Derived tags from categories and source",
    )
    metadata: dict[str, Any] = {}
    notes: str = ""


class DocTagsRequest(BaseModel):
    papers: list[dict[str, Any]] = Field(
        ...,
        min_length=1,
        description="Papers to convert (typically from search results)",
    )


class DocTagsResponse(BaseModel):
    papers: list[DocTagPaper]
