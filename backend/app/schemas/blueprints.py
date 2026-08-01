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


class ReferencePaperSchema(BaseModel):
    paper_id: str
    title: str
    authors: list[str] = []
    year: int | None = None
    url: str | None = None


class StyleBlueprintCreate(BaseModel):
    author_id: str = Field("", description="Canonical author id, e.g. 'openalex:A123'")
    author_name: str = Field(..., min_length=1, description="Human-readable author name")
    papers: list[PaperInput] = Field(..., min_length=1, description="Papers to analyse")


class SectionBriefSchema(BaseModel):
    name: str
    brief: str
    word_target: int = 0


class PaperBlueprintCreate(BaseModel):
    style_blueprint_id: str = Field("", description="UUID of the StyleBlueprint to align with")
    style_blueprint: dict = Field(
        default_factory=dict,
        description="Inline style blueprint dict (used when style_blueprint_id is not stored server-side)",
    )
    author_name: str = Field("", description="Author whose style to emulate")
    topic: str = Field(..., min_length=3, description="Paper topic or research question")
    claims: list[str] = Field(default_factory=list, description="Key claims or contributions")
    target_venue: str = Field("", description="Target conference or journal (optional)")
    reference_papers: list[ReferencePaperSchema] = Field(
        default_factory=list,
        description="Allowed references for drafting this paper",
    )


class PaperBlueprintResponse(BaseModel):
    blueprint_id: str
    style_blueprint_id: str
    author_name: str
    topic: str
    claims: list[str]
    target_venue: str
    sections: list[SectionBriefSchema]
    reference_papers: list[ReferencePaperSchema] = []
    metadata: dict = {}


class DraftRequest(BaseModel):
    paper_blueprint_id: str = Field(..., min_length=1, description="Paper blueprint UUID")
    section_name: str = Field(..., min_length=1, description="Section to draft")
    existing_text: str = Field("", description="Existing text to continue or replace")
    reference_papers: list[ReferencePaperSchema] = Field(
        default_factory=list,
        description="Optional citation pool override (used when the paper blueprint has none or UI has a fresher set)",
    )


class ReviseRequest(BaseModel):
    paper_blueprint_id: str = Field(..., min_length=1, description="Paper blueprint UUID")
    section_name: str = Field(..., min_length=1, description="Section to revise")
    draft_text: str = Field(..., min_length=1, description="Current draft text")
    feedback: str = Field(..., min_length=1, description="Revision instructions")
    reference_papers: list[ReferencePaperSchema] = Field(
        default_factory=list,
        description="Optional citation pool override",
    )


class DraftResponse(BaseModel):
    draft_id: str
    paper_blueprint_id: str
    section_name: str
    content: str
    version: int
    citations: list[str] = []
    references: list[ReferencePaperSchema] = []
    metadata: dict = {}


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
    reference_papers: list[ReferencePaperSchema] = []
    metadata: dict = {}
