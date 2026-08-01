from __future__ import annotations

import json
import re
from collections.abc import Iterator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from app.agents.base import AgentContext
from app.agents.llm import get_llm
from app.agents.writing_agent import WritingAgent, select_relevant_references
from app.schemas.blueprints import DraftRequest, DraftResponse, ReferencePaperSchema, ReviseRequest
from app.services.blueprint_store import PaperBlueprintStore, ReferencePaper, paper_blueprint_store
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


def _reference_to_dict(reference) -> dict:
    if isinstance(reference, dict):
        return {
            "paper_id": reference.get("paper_id", ""),
            "title": reference.get("title", ""),
            "authors": reference.get("authors") or [],
            "year": reference.get("year"),
            "url": reference.get("url"),
        }
    return {
        "paper_id": reference.paper_id,
        "title": reference.title,
        "authors": reference.authors,
        "year": reference.year,
        "url": reference.url,
    }


def _resolve_corpus(paper_bp, override: list[ReferencePaperSchema] | None) -> list[dict]:
    """Prefer an explicit UI override; otherwise use papers stored on the blueprint."""
    if override:
        return [_reference_to_dict(paper.model_dump()) for paper in override]
    return [_reference_to_dict(paper) for paper in paper_bp.reference_papers]


def _select_section_references(paper_bp, section, corpus: list[dict]) -> list[dict]:
    return select_relevant_references(
        corpus,
        topic=paper_bp.topic,
        section_name=section.name,
        section_brief=section.brief,
    )


def _reference_metadata(selected_references: list[dict], total_count: int) -> dict:
    return {
        "selected_reference_count": len(selected_references),
        "total_reference_count": total_count,
        "selected_reference_ids": [reference.get("paper_id", "") for reference in selected_references],
        # Full numbered pool so the UI can define [1], [2], … even when none were cited yet.
        "allowed_references": selected_references,
    }


def _build_context(
    paper_bp,
    section_name: str,
    selected_references: list[dict],
    existing_text: str = "",
    draft_text: str = "",
    feedback: str = "",
) -> AgentContext:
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
            "draft_text": draft_text,
            "feedback": feedback,
            "reference_papers": selected_references,
        },
    )


def _get_section(paper_bp, section_name: str):
    section = next((s for s in paper_bp.sections if s.name == section_name), None)
    if section is None:
        raise HTTPException(
            status_code=404,
            detail=f"Section '{section_name}' not found in paper blueprint '{paper_bp.id}'.",
        )
    return section


def _maybe_sync_blueprint_refs(paper_bp, override: list[ReferencePaperSchema]) -> None:
    """If the UI sent a citation pool and the blueprint has none, persist it for later drafts."""
    if not override or paper_bp.reference_papers:
        return
    paper_bp.reference_papers = [
        ReferencePaper(
            paper_id=paper.paper_id,
            title=paper.title,
            authors=paper.authors,
            year=paper.year,
            url=paper.url,
        )
        for paper in override
    ]


def _extract_citations(content: str, references: list[dict]) -> tuple[list[str], list[dict], list[int]]:
    numbers = sorted({int(match) for match in re.findall(r"\[(\d+)\]", content) if match.isdigit()})
    cited_ids: list[str] = []
    cited_refs: list[dict] = []
    unresolved: list[int] = []
    for number in numbers:
        index = number - 1
        if 0 <= index < len(references):
            reference = references[index]
            cited_ids.append(reference.get("paper_id", ""))
            cited_refs.append({**reference, "citation_number": number})
        else:
            unresolved.append(number)
    return cited_ids, cited_refs, unresolved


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

    _maybe_sync_blueprint_refs(paper_bp, request.reference_papers)
    section = _get_section(paper_bp, request.section_name)
    corpus = _resolve_corpus(paper_bp, request.reference_papers)
    selected_references = _select_section_references(paper_bp, section, corpus)
    context = _build_context(
        paper_bp,
        request.section_name,
        selected_references,
        existing_text=request.existing_text,
    )

    def _save(content: str) -> SectionDraft:
        citations, cited_references, unresolved = _extract_citations(content, selected_references)
        return store.save(
            SectionDraft(
                id="",
                paper_blueprint_id=paper_bp.id,
                section_name=request.section_name,
                content=content,
                citations=citations,
                references=cited_references,
                metadata={
                    "mode": "draft",
                    "unresolved_citations": unresolved,
                    **_reference_metadata(selected_references, len(corpus)),
                },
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

    _maybe_sync_blueprint_refs(paper_bp, request.reference_papers)
    section = _get_section(paper_bp, request.section_name)
    corpus = _resolve_corpus(paper_bp, request.reference_papers)
    selected_references = _select_section_references(paper_bp, section, corpus)
    context = _build_context(
        paper_bp,
        request.section_name,
        selected_references,
        draft_text=request.draft_text,
        feedback=request.feedback,
    )
    revised = "".join(agent.revise_section_stream(context))
    citations, cited_references, unresolved = _extract_citations(revised, selected_references)
    draft = store.save(
        SectionDraft(
            id="",
            paper_blueprint_id=paper_bp.id,
            section_name=request.section_name,
            content=revised,
            citations=citations,
            references=cited_references,
            metadata={
                "mode": "revision",
                "feedback": request.feedback,
                "unresolved_citations": unresolved,
                **_reference_metadata(selected_references, len(corpus)),
            },
        )
    )
    return _draft_to_response(draft)
