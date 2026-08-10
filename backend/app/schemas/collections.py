from __future__ import annotations

from pydantic import BaseModel, Field


class CreateCollectionRequest(BaseModel):
    papers: list[dict] = Field(..., min_length=1, description="Selected paper records")


class CollectionResponse(BaseModel):
    collection_id: str
    paper_count: int
    created_at: str


class CollectionDetailResponse(BaseModel):
    collection_id: str
    paper_count: int
    created_at: str
    papers: list[dict]


class MetadataResponse(BaseModel):
    collection_id: str
    records: list[dict]


class SynthesizeRequest(BaseModel):
    focus: str = Field("", description="Optional focus for the synthesis")
    stream: bool = Field(True, description="Stream synthesis via SSE")


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    history: list[ChatMessage] = Field(default_factory=list)
    stream: bool = Field(True, description="Stream reply via SSE")


class SynthesizeResponse(BaseModel):
    collection_id: str
    synthesis: str


class ChatResponse(BaseModel):
    collection_id: str
    reply: str


class SectionItemSchema(BaseModel):
    key: str
    heading: str
    body: str = ""


class PaperSectionsStatus(BaseModel):
    paper_id: str
    title: str = ""
    sections_status: str
    sections_error: str | None = None
    sections_warnings: list[str] = Field(default_factory=list)
    selected_section_keys: list[str] = Field(default_factory=list)
    section_count: int = 0


class ExtractSectionsResponse(BaseModel):
    collection_id: str
    papers: list[dict]
    statuses: list[PaperSectionsStatus]


class UpdatePaperSectionsRequest(BaseModel):
    paper_id: str = Field(..., min_length=1)
    selected_section_keys: list[str] = Field(default_factory=list)


class UpdatePaperSectionsResponse(BaseModel):
    collection_id: str
    paper: dict
