from __future__ import annotations

import json
import re
from collections.abc import Iterator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from app.agents.base import AgentContext
from app.agents.llm import get_llm
from app.agents.writing_agent import WritingAgent
from app.schemas.blueprints import DraftRequest, DraftResponse, ReviseRequest
from app.services.blueprint_store import PaperBlueprintStore, paper_blueprint_store
from app.services.draft_store import DraftStore, SectionDraft, draft_store

router = APIRouter(prefix="/writing", tags=["writing"])


def get_paper_blueprint_store() -> PaperBlueprintStore:
    return paper_blueprint_store


def get_draft_store() -> DraftStore:
    return draft_store


def get_writing_agent() -> WritingAgent:
    return WritingAgent(llm=get_llm())


def _draft_to_response(draft: SectionDraft) -> DraftResponse:
    return DraftResponse(
        draft_id=draft.id,
        paper_blueprint_id=draft.paper_blueprint_id,
        section_name=draft.section_name,
        content=draft.content,
        version=draft.version,
        citations=draft.citations,
        references=draft.references,
        metadata=draft.metadata,
    )


def _build_context(paper_bp, section_name: str, existing_text: str = "") -> AgentContext:
    section = next((s for s in paper_bp.sections if s.name == section_name), None)
    if section is None:
        raise HTTPException(
            status_code=404,
            detail=f"Section '{section_name}' not found in paper blueprint '{paper_bp.id}'.",
        )
    return AgentContext(
        query=paper_bp.topic,
        data={
            "topic": paper_bp.topic,
            "claims": paper_bp.claims,
            "author_name": paper_bp.author_name,
            "style_blueprint_id": paper_bp.style_blueprint_id,
            "section_name": section.name,
            "section_brief": section.brief,
            "existing_text": existing_text,
            "reference_papers": [_reference_to_dict(paper) for paper in paper_bp.reference_papers],
        },
    )


def _reference_to_dict(reference) -> dict:
    return {
        "paper_id": reference.paper_id,
        "title": reference.title,
        "authors": reference.authors,
        "year": reference.year,
        "url": reference.url,
    }


def _extract_citations(content: str, references: list[dict]) -> tuple[list[str], list[dict]]:
    numbers = sorted({int(match) for match in re.findall(r"\[(\d+)\]", content) if match.isdigit()})
    cited_ids: list[str] = []
    cited_refs: list[dict] = []
    for number in numbers:
        index = number - 1
        if 0 <= index < len(references):
            reference = references[index]
            cited_ids.append(reference.get("paper_id", ""))
            cited_refs.append(reference)
    return cited_ids, cited_refs


def _stream_draft_response(
    agent: WritingAgent,
    context: AgentContext,
    save_callback,
) -> Iterator[str]:
    parts: list[str] = []
    for chunk in agent.draft_section_stream(context):
        parts.append(chunk)
        yield f"data: {json.dumps({'type': 'chunk', 'chunk': chunk})}\n\n"
    draft = save_callback("".join(parts))
    payload = _draft_to_response(draft).model_dump()
    yield f"data: {json.dumps({'type': 'result', 'draft': payload})}\n\n"


def _stream_revision_response(
    agent: WritingAgent,
    context: AgentContext,
    save_callback,
) -> Iterator[str]:
    parts: list[str] = []
    for chunk in agent.revise_section_stream(context):
        parts.append(chunk)
        yield f"data: {json.dumps({'type': 'chunk', 'chunk': chunk})}\n\n"
    draft = save_callback("".join(parts))
    payload = _draft_to_response(draft).model_dump()
    yield f"data: {json.dumps({'type': 'result', 'draft': payload})}\n\n"


@router.post("/draft/stream")
def draft_section_stream(
    request: DraftRequest,
    paper_store: PaperBlueprintStore = Depends(get_paper_blueprint_store),
    store: DraftStore = Depends(get_draft_store),
    agent: WritingAgent = Depends(get_writing_agent),
) -> StreamingResponse:
    """Stream a section draft grounded in a saved paper blueprint."""
    paper_bp = paper_store.get(request.paper_blueprint_id)
    if paper_bp is None:
        raise HTTPException(status_code=404, detail="Paper blueprint not found.")

    context = _build_context(paper_bp, request.section_name, existing_text=request.existing_text)

    def _save(content: str) -> SectionDraft:
        references = [_reference_to_dict(reference) for reference in paper_bp.reference_papers]
        citations, cited_references = _extract_citations(content, references)
        return store.save(
            SectionDraft(
                id="",
                paper_blueprint_id=paper_bp.id,
                section_name=request.section_name,
                content=content,
                citations=citations,
                references=cited_references,
                metadata={"mode": "draft"},
            )
        )

    return StreamingResponse(
        _stream_draft_response(agent, context, _save),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


@router.post("/revise", response_model=DraftResponse)
def revise_section(
    request: ReviseRequest,
    paper_store: PaperBlueprintStore = Depends(get_paper_blueprint_store),
    store: DraftStore = Depends(get_draft_store),
    agent: WritingAgent = Depends(get_writing_agent),
) -> DraftResponse:
    """Revise a section draft and persist the new version."""
    paper_bp = paper_store.get(request.paper_blueprint_id)
    if paper_bp is None:
        raise HTTPException(status_code=404, detail="Paper blueprint not found.")

    section = next((s for s in paper_bp.sections if s.name == request.section_name), None)
    if section is None:
        raise HTTPException(status_code=404, detail=f"Section '{request.section_name}' not found.")

    context = AgentContext(
        query=paper_bp.topic,
        data={
            "topic": paper_bp.topic,
            "section_name": request.section_name,
            "draft_text": request.draft_text,
            "feedback": request.feedback,
            "style_blueprint_id": paper_bp.style_blueprint_id,
            "reference_papers": [_reference_to_dict(paper) for paper in paper_bp.reference_papers],
        },
    )
    revised = "".join(agent.revise_section_stream(context))
    references = [_reference_to_dict(reference) for reference in paper_bp.reference_papers]
    citations, cited_references = _extract_citations(revised, references)
    draft = store.save(
        SectionDraft(
            id="",
            paper_blueprint_id=paper_bp.id,
            section_name=request.section_name,
            content=revised,
            citations=citations,
            references=cited_references,
            metadata={"mode": "revision", "feedback": request.feedback},
        )
    )
    return _draft_to_response(draft)
