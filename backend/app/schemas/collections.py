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
