from __future__ import annotations

from fastapi import APIRouter, Depends

from app.agents.base import AgentContext
from app.agents.iterative_research_agent import IterativeResearchAgent
from app.agents.llm import get_llm, get_llm_status
from app.schemas.agents import (
    AgentStatusResponse,
    IterativeResearchRequest,
    IterativeResearchResponse,
)
from app.services.discovery_factory import build_discovery_service
from app.services.paper_discovery import PaperDiscoveryService

router = APIRouter(prefix="/agents", tags=["agents"])


def get_iterative_research_agent() -> IterativeResearchAgent:
    return IterativeResearchAgent(discovery=PaperDiscoveryService(), llm=get_llm())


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
