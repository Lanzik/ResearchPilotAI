from __future__ import annotations

from pydantic import BaseModel, Field


class PaperSearchHit(BaseModel):
    id: str
    source: str
    title: str
    abstract: str = ""
    authors: list[str] = []
    year: int | None = None
    url: str | None = None
    pdf_url: str | None = None
    has_pdf: bool = False


class PaperSearchResponse(BaseModel):
    query: str
    total: int
    papers: list[PaperSearchHit]
    warnings: list[str] = Field(default_factory=list)


class ExtractSectionsRequest(BaseModel):
    pdf_url: str | None = Field(
        default=None,
        description="Direct PDF URL (arXiv pdf, OpenAlex OA, etc.)",
    )
    title: str = ""
    paper_id: str = ""
    abstract: str = Field(default="", description="API abstract used as fallback")
    full_text: str | None = Field(
        default=None,
        description="Optional raw text override (testing); skips PDF download",
    )


class SectionItemSchema(BaseModel):
    key: str
    heading: str
    body: str


class ExtractSectionsResponse(BaseModel):
    ok: bool
    paper_id: str = ""
    title: str = ""
    pdf_url: str | None = None
    source_abstract: str = ""
    full_text: str = ""
    full_text_chars: int = 0
    sections: dict[str, str] = Field(default_factory=dict)
    section_headings: dict[str, str] = Field(default_factory=dict)
    section_order: list[str] = Field(default_factory=list)
    section_items: list[SectionItemSchema] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    text_template: str = ""
