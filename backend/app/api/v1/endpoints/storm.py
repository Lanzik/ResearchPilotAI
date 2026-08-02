from __future__ import annotations

import json
from collections.abc import Iterator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from app.agents.base import AgentContext
from app.agents.conversation_simulator import ConversationSimulator
from app.agents.llm import get_llm
from app.agents.outline_synthesizer import OutlineSynthesizer
from app.agents.perspective_agent import PerspectiveAgent
from app.agents.storm_research_agent import StormResearchAgent
from app.schemas.storm import (
    StormConversationRequest,
    StormConversationResponse,
    StormMindMapRequest,
    MindMapGraphSchema,
    StormOutlineRequest,
    StormOutlineSchema,
    StormPerspectiveRequest,
    StormPerspectiveResponse,
    StormRunRequest,
    StormRunResponse,
    StormSessionResponse,
)
from app.services.storm_store import StormStore, storm_store

router = APIRouter(prefix="/storm", tags=["storm"])


def get_storm_store() -> StormStore:
    return storm_store


def get_perspective_agent() -> PerspectiveAgent:
    return PerspectiveAgent(llm=get_llm(), store=storm_store)


def get_conversation_simulator() -> ConversationSimulator:
    return ConversationSimulator(llm=get_llm(), store=storm_store)


def get_outline_synthesizer() -> OutlineSynthesizer:
    return OutlineSynthesizer(llm=get_llm(), store=storm_store)


def get_storm_research_agent() -> StormResearchAgent:
    return StormResearchAgent(llm=get_llm(), store=storm_store)


def _sse(event: dict) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


@router.post("/perspectives", response_model=StormPerspectiveResponse)
def discover_perspectives(
    body: StormPerspectiveRequest,
    agent: PerspectiveAgent = Depends(get_perspective_agent),
) -> StormPerspectiveResponse:
    result = agent.run(
        AgentContext(
            query=body.topic,
            data={
                "topic": body.topic,
                "max_perspectives": body.max_perspectives,
                "session_id": body.session_id,
            },
        )
    )
    return StormPerspectiveResponse(
        session_id=result.output["session_id"],
        research_goal=result.output["research_goal"],
        perspectives=result.output["perspectives"],
    )


@router.post("/conversations/stream")
def stream_conversation(
    body: StormConversationRequest,
    store: StormStore = Depends(get_storm_store),
    simulator: ConversationSimulator = Depends(get_conversation_simulator),
) -> StreamingResponse:
    session = store.get(body.session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="STORM session not found")
    if not any(p.id == body.perspective_id for p in session.perspectives):
        raise HTTPException(status_code=404, detail="Perspective not found in session")

    def event_stream() -> Iterator[str]:
        try:
            for event in simulator.run_stream(
                AgentContext(
                    data={
                        "session_id": body.session_id,
                        "perspective_id": body.perspective_id,
                        "max_turns": body.max_turns,
                        "max_papers": body.max_papers,
                        "retrieve_papers": True,
                    }
                )
            ):
                yield _sse(event)
        except Exception as exc:
            yield _sse({"type": "error", "message": str(exc)})

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.post("/conversations", response_model=StormConversationResponse)
def run_conversation(
    body: StormConversationRequest,
    store: StormStore = Depends(get_storm_store),
    simulator: ConversationSimulator = Depends(get_conversation_simulator),
) -> StormConversationResponse:
    session = store.get(body.session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="STORM session not found")
    if not any(p.id == body.perspective_id for p in session.perspectives):
        raise HTTPException(status_code=404, detail="Perspective not found in session")

    result = simulator.run(
        AgentContext(
            data={
                "session_id": body.session_id,
                "perspective_id": body.perspective_id,
                "max_turns": body.max_turns,
                "max_papers": body.max_papers,
                "retrieve_papers": True,
            }
        )
    )
    return StormConversationResponse(
        session_id=result.output["session_id"],
        conversation_id=result.output["conversation_id"],
        perspective_id=result.output["perspective_id"],
        turns=result.output["turns"],
        papers_used=result.output.get("papers_used") or [],
    )


@router.post("/outline", response_model=StormOutlineSchema)
def build_outline(
    body: StormOutlineRequest,
    store: StormStore = Depends(get_storm_store),
    synthesizer: OutlineSynthesizer = Depends(get_outline_synthesizer),
) -> StormOutlineSchema:
    if store.get(body.session_id) is None:
        raise HTTPException(status_code=404, detail="STORM session not found")
    result = synthesizer.run(
        AgentContext(data={"session_id": body.session_id, "refine": body.refine})
    )
    return StormOutlineSchema(**result.output["outline"])


@router.post("/mindmap")
def build_mind_map(
    body: StormMindMapRequest,
    store: StormStore = Depends(get_storm_store),
    agent: StormResearchAgent = Depends(get_storm_research_agent),
) -> dict:
    if store.get(body.session_id) is None:
        raise HTTPException(status_code=404, detail="STORM session not found")
    try:
        result = agent.build_mind_map_for_session(body.session_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "session_id": result["session_id"],
        "mind_map": result["mind_map"],
        "mind_map_graph": MindMapGraphSchema(**result["mind_map_graph"]).model_dump(),
    }

@router.post("/run", response_model=StormRunResponse)
def run_storm(
    body: StormRunRequest,
    agent: StormResearchAgent = Depends(get_storm_research_agent),
) -> StormRunResponse:
    result = agent.run(
        AgentContext(
            query=body.topic,
            data={
                "topic": body.topic,
                "max_perspectives": body.max_perspectives,
                "max_turns": body.max_turns,
                "max_papers_per_perspective": body.max_papers_per_perspective,
                "retrieve_papers": body.retrieve_papers,
                "build_outline": body.build_outline,
            },
        )
    )
    return StormRunResponse(**result.output)


@router.post("/run/stream")
def run_storm_stream(
    body: StormRunRequest,
    agent: StormResearchAgent = Depends(get_storm_research_agent),
) -> StreamingResponse:
    def event_stream() -> Iterator[str]:
        try:
            for event in agent.run_stream(
                AgentContext(
                    query=body.topic,
                    data={
                        "topic": body.topic,
                        "max_perspectives": body.max_perspectives,
                        "max_turns": body.max_turns,
                        "max_papers_per_perspective": body.max_papers_per_perspective,
                        "retrieve_papers": body.retrieve_papers,
                        "build_outline": body.build_outline,
                    },
                )
            ):
                yield _sse(event)
        except Exception as exc:
            yield _sse({"type": "error", "message": str(exc)})

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.get("/sessions/{session_id}", response_model=StormSessionResponse)
def get_session(
    session_id: str,
    store: StormStore = Depends(get_storm_store),
) -> StormSessionResponse:
    session = store.get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="STORM session not found")
    payload = session.to_dict()
    if not payload.get("research_goal"):
        payload["research_goal"] = None
    return StormSessionResponse(**payload)
