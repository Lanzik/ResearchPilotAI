from __future__ import annotations

import json
from collections.abc import Iterator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from app.agents.paper_chat_agent import PaperChatAgent
from app.agents.llm import get_llm
from app.schemas.collections import (
    ChatRequest,
    ChatResponse,
    CollectionDetailResponse,
    CollectionResponse,
    CreateCollectionRequest,
    ExtractSectionsResponse,
    MetadataResponse,
    PaperSectionsStatus,
    SynthesizeRequest,
    SynthesizeResponse,
    UpdatePaperSectionsRequest,
    UpdatePaperSectionsResponse,
)
from app.services.collection_sections import (
    apply_selected_section_keys,
    extract_sections_for_collection,
)
from app.services.collection_store import CollectionStore, collection_store, paper_match_id
from app.services.metadata_extractor import extract_collection_metadata

router = APIRouter(prefix="/collections", tags=["collections"])


def get_collection_store() -> CollectionStore:
    return collection_store


def get_paper_chat_agent() -> PaperChatAgent:
    return PaperChatAgent(llm=get_llm())


def _get_collection_or_404(store: CollectionStore, collection_id: str):
    collection = store.get(collection_id)
    if collection is None:
        raise HTTPException(status_code=404, detail="Collection not found")
    return collection


def _paper_status(paper: dict) -> PaperSectionsStatus:
    items = paper.get("section_items") or []
    return PaperSectionsStatus(
        paper_id=paper_match_id(paper),
        title=paper.get("title") or "",
        sections_status=paper.get("sections_status") or "pending",
        sections_error=paper.get("sections_error"),
        sections_warnings=list(paper.get("sections_warnings") or []),
        selected_section_keys=list(paper.get("selected_section_keys") or []),
        section_count=len(items),
    )


@router.post("", response_model=CollectionResponse)
def create_collection(
    request: CreateCollectionRequest,
    store: CollectionStore = Depends(get_collection_store),
) -> CollectionResponse:
    """Create a collection from selected papers."""
    collection = store.create(request.papers)
    return CollectionResponse(
        collection_id=collection.id,
        paper_count=collection.paper_count,
        created_at=collection.created_at.isoformat(),
    )


@router.get("/{collection_id}", response_model=CollectionDetailResponse)
def get_collection(
    collection_id: str,
    store: CollectionStore = Depends(get_collection_store),
) -> CollectionDetailResponse:
    collection = _get_collection_or_404(store, collection_id)
    return CollectionDetailResponse(
        collection_id=collection.id,
        paper_count=collection.paper_count,
        created_at=collection.created_at.isoformat(),
        papers=collection.papers,
    )


@router.get("/{collection_id}/metadata", response_model=MetadataResponse)
def get_collection_metadata(
    collection_id: str,
    store: CollectionStore = Depends(get_collection_store),
) -> MetadataResponse:
    collection = _get_collection_or_404(store, collection_id)
    return MetadataResponse(
        collection_id=collection.id,
        records=extract_collection_metadata(collection.papers),
    )


@router.post("/{collection_id}/extract-sections", response_model=ExtractSectionsResponse)
def extract_collection_sections(
    collection_id: str,
    store: CollectionStore = Depends(get_collection_store),
) -> ExtractSectionsResponse:
    """Download PDFs and split sections; default-select abstract + conclusion."""
    collection = _get_collection_or_404(store, collection_id)
    updated = extract_sections_for_collection(collection.papers)
    store.replace_papers(collection_id, updated)
    return ExtractSectionsResponse(
        collection_id=collection.id,
        papers=updated,
        statuses=[_paper_status(p) for p in updated],
    )


@router.patch("/{collection_id}/sections", response_model=UpdatePaperSectionsResponse)
def update_paper_sections(
    collection_id: str,
    request: UpdatePaperSectionsRequest,
    store: CollectionStore = Depends(get_collection_store),
) -> UpdatePaperSectionsResponse:
    """Save which section keys are imported for synthesis/chat."""
    _get_collection_or_404(store, collection_id)
    index = store.find_paper_index(collection_id, request.paper_id)
    if index is None:
        raise HTTPException(status_code=404, detail="Paper not found in collection")
    collection = store.get(collection_id)
    assert collection is not None
    paper = collection.papers[index]
    try:
        updated = apply_selected_section_keys(paper, request.selected_section_keys)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    store.update_paper(collection_id, request.paper_id, updated)
    return UpdatePaperSectionsResponse(collection_id=collection_id, paper=updated)


@router.post("/{collection_id}/synthesize", response_model=SynthesizeResponse)
def synthesize_collection(
    collection_id: str,
    request: SynthesizeRequest,
    store: CollectionStore = Depends(get_collection_store),
    agent: PaperChatAgent = Depends(get_paper_chat_agent),
) -> SynthesizeResponse:
    collection = _get_collection_or_404(store, collection_id)
    if request.stream:
        raise HTTPException(
            status_code=400,
            detail="Use POST /collections/{id}/synthesize/stream for streaming",
        )
    synthesis = "".join(agent.synthesize_stream(collection.papers, focus=request.focus))
    return SynthesizeResponse(collection_id=collection.id, synthesis=synthesis)


@router.post("/{collection_id}/synthesize/stream")
def synthesize_collection_stream(
    collection_id: str,
    request: SynthesizeRequest,
    store: CollectionStore = Depends(get_collection_store),
    agent: PaperChatAgent = Depends(get_paper_chat_agent),
) -> StreamingResponse:
    collection = _get_collection_or_404(store, collection_id)

    def event_stream() -> Iterator[str]:
        for chunk in agent.synthesize_stream(collection.papers, focus=request.focus):
            yield f"data: {json.dumps({'type': 'chunk', 'chunk': chunk})}\n\n"
        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


@router.post("/{collection_id}/chat", response_model=ChatResponse)
def chat_with_collection(
    collection_id: str,
    request: ChatRequest,
    store: CollectionStore = Depends(get_collection_store),
    agent: PaperChatAgent = Depends(get_paper_chat_agent),
) -> ChatResponse:
    collection = _get_collection_or_404(store, collection_id)
    if request.stream:
        raise HTTPException(
            status_code=400,
            detail="Use POST /collections/{id}/chat/stream for streaming",
        )
    history = [msg.model_dump() for msg in request.history]
    reply = "".join(agent.chat_stream(request.message, collection.papers, history))
    store.append_chat(collection_id, "user", request.message)
    store.append_chat(collection_id, "assistant", reply)
    return ChatResponse(collection_id=collection.id, reply=reply)


@router.post("/{collection_id}/chat/stream")
def chat_with_collection_stream(
    collection_id: str,
    request: ChatRequest,
    store: CollectionStore = Depends(get_collection_store),
    agent: PaperChatAgent = Depends(get_paper_chat_agent),
) -> StreamingResponse:
    collection = _get_collection_or_404(store, collection_id)
    history = [msg.model_dump() for msg in request.history]

    def event_stream() -> Iterator[str]:
        parts: list[str] = []
        for chunk in agent.chat_stream(request.message, collection.papers, history):
            parts.append(chunk)
            yield f"data: {json.dumps({'type': 'chunk', 'chunk': chunk})}\n\n"
        reply = "".join(parts)
        store.append_chat(collection_id, "user", request.message)
        store.append_chat(collection_id, "assistant", reply)
        yield f"data: {json.dumps({'type': 'done', 'reply': reply})}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )
