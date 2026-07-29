from __future__ import annotations

from pydantic import BaseModel, Field


class PaperInput(BaseModel):
    """Minimal paper representation accepted by the blueprint endpoint."""

    paper_id: str = ""
    title: str
    abstract: str = ""
    authors: list[str] = []
    categories: list[str] = []
    year: int | None = None
    url: str | None = None


class StyleBlueprintCreate(BaseModel):
    author_id: str = Field("", description="Canonical author id, e.g. 'openalex:A123'")
    author_name: str = Field(..., min_length=1, description="Human-readable author name")
    papers: list[PaperInput] = Field(..., min_length=1, description="Papers to analyse")


class StyleBlueprintResponse(BaseModel):
    blueprint_id: str
    author_id: str
    author_name: str
    paper_ids: list[str]
    section_patterns: list[str]
    tone: str
    contribution_framing: str
    citation_style_notes: str
    sample_phrases: list[str]
    keywords: list[str]
    metadata: dict = {}
