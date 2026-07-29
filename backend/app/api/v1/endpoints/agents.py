from __future__ import annotations

import json
from collections.abc import Iterator

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.agents.base import AgentContext
from app.agents.author_blueprint_agent import AuthorBlueprintAgent
from app.agents.iterative_research_agent import IterativeResearchAgent
from app.agents.llm import get_llm, get_llm_status
from app.schemas.agents import (
    AgentStatusResponse,
    AuthorBlueprintRequest,
    AuthorBlueprintResponse,
    IterativeResearchRequest,
    IterativeResearchResponse,
)
from app.services.discovery_factory import build_discovery_service
from app.services.paper_discovery import PaperDiscoveryService

router = APIRouter(prefix="/agents", tags=["agents"])


def get_iterative_research_agent() -> IterativeResearchAgent:
    return IterativeResearchAgent(discovery=PaperDiscoveryService(), llm=get_llm())


def get_author_blueprint_agent() -> AuthorBlueprintAgent:
    return AuthorBlueprintAgent(discovery=PaperDiscoveryService(), llm=get_llm())


@router.get("/status", response_model=AgentStatusResponse)
def agent_status() -> AgentStatusResponse:
    """Return whether a real LLM is configured."""
    status = get_llm_status()
    return AgentStatusResponse(
        llm_enabled=bool(status["enabled"]),
        llm_provider=status.get("provider"),
        llm_model=status.get("model"),
    )


@router.post("/research/iterative", response_model=IterativeResearchResponse)
def run_iterative_research(
    request: IterativeResearchRequest,
    agent: IterativeResearchAgent = Depends(get_iterative_research_agent),
) -> IterativeResearchResponse:
    """Agentic search: LLM plans queries, searches sources, refines, and synthesizes."""
    if request.sources:
        agent.discovery = build_discovery_service(request.sources)

    context = AgentContext(
        query=request.query,
        data={
            "max_rounds": request.max_rounds,
            "follow_up_queries": request.follow_up_queries,
            "max_results_per_query": request.max_results_per_query,
            "initial_queries": request.initial_queries,
            "deep_search": request.deep_search,
            "skip_synthesis": request.skip_synthesis,
        },
    )
    result = agent.run(context)
    output = result.output
    return IterativeResearchResponse(
        query=output["query"],
        planned_queries=output.get("planned_queries", []),
        total_papers=output["total_papers"],
        search_log=output["search_log"],
        follow_up_queries=output["follow_up_queries"],
        papers=output["papers"],
        synthesis=output["synthesis"],
    )


@router.post("/author/blueprint", response_model=AuthorBlueprintResponse)
def run_author_blueprint(
    request: AuthorBlueprintRequest,
    agent: AuthorBlueprintAgent = Depends(get_author_blueprint_agent),
) -> AuthorBlueprintResponse:
    """Build an author writing blueprint from discovered papers."""
    if request.sources:
        agent.discovery = build_discovery_service(request.sources)

    context = AgentContext(
        query=request.author_name,
        data={
            "author_name": request.author_name,
            "max_papers": request.max_papers,
        },
    )
    result = agent.run(context)
    output = result.output
    return AuthorBlueprintResponse(
        author_name=output["author_name"],
        total_papers=output["total_papers"],
        top_papers=output["top_papers"],
        blueprint=output["blueprint"],
    )


def _iterative_research_event_stream(
    agent: IterativeResearchAgent,
    context: AgentContext,
) -> Iterator[str]:
    for event in agent.run_stream(context):
        yield f"data: {json.dumps(event)}\n\n"


@router.post("/research/iterative/stream")
def run_iterative_research_stream(
    request: IterativeResearchRequest,
    agent: IterativeResearchAgent = Depends(get_iterative_research_agent),
) -> StreamingResponse:
    """Agentic search with SSE progress: queries, searches, papers, and synthesis chunks."""
    if request.sources:
        agent.discovery = build_discovery_service(request.sources)

    context = AgentContext(
        query=request.query,
        data={
            "max_rounds": request.max_rounds,
            "follow_up_queries": request.follow_up_queries,
            "max_results_per_query": request.max_results_per_query,
            "initial_queries": request.initial_queries,
            "deep_search": request.deep_search,
            "skip_synthesis": request.skip_synthesis,
        },
    )
    return StreamingResponse(
        _iterative_research_event_stream(agent, context),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
