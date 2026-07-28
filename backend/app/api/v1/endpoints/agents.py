from __future__ import annotations

from fastapi import APIRouter, Depends

from app.agents.base import AgentContext
from app.agents.iterative_research_agent import IterativeResearchAgent
from app.agents.llm import get_llm, get_llm_status
from app.agents.research_agent import ResearchAgent
from app.agents.runner import AgentRunner
from app.agents.synthesis_agent import SynthesisAgent
from app.api.v1.endpoints.discovery import _build_discovery_service
from app.schemas.agents import (
    AgentRunRequest,
    AgentRunResponse,
    AgentStatusResponse,
    AgentStepResponse,
    IterativeResearchRequest,
    IterativeResearchResponse,
)
from app.services.paper_discovery import PaperDiscoveryService

router = APIRouter(prefix="/agents", tags=["agents"])


def get_discovery_service() -> PaperDiscoveryService:
    return PaperDiscoveryService()


def get_research_agent(
    discovery: PaperDiscoveryService = Depends(get_discovery_service),
) -> ResearchAgent:
    return ResearchAgent(discovery=discovery, llm=get_llm())


def get_synthesis_agent() -> SynthesisAgent:
    return SynthesisAgent(llm=get_llm())


def get_iterative_research_agent() -> IterativeResearchAgent:
    return IterativeResearchAgent(discovery=PaperDiscoveryService(), llm=get_llm())


def _discovery_for_sources(sources: list[str]) -> PaperDiscoveryService:
    if sources:
        return _build_discovery_service(sources)
    return PaperDiscoveryService()


def _serialize_run(result: dict) -> AgentRunResponse:
    return AgentRunResponse(
        query=result["query"],
        steps=[
            AgentStepResponse(
                agent_name=step["agent_name"],
                output=step["output"],
                metadata=step.get("metadata", {}),
            )
            for step in result["steps"]
        ],
        final_output=result["final_output"],
    )


@router.get("/status", response_model=AgentStatusResponse)
def agent_status() -> AgentStatusResponse:
    """Return whether a real LLM is configured and which agents are available."""
    status = get_llm_status()
    return AgentStatusResponse(
        llm_enabled=bool(status["enabled"]),
        llm_provider=status.get("provider"),
        llm_model=status.get("model"),
        available_agents=[
            "research_agent",
            "synthesis_agent",
            "iterative_research_agent",
        ],
    )


@router.post("/research", response_model=AgentRunResponse)
def run_research(
    request: AgentRunRequest,
    agent: ResearchAgent = Depends(get_research_agent),
) -> AgentRunResponse:
    """Run the research agent to discover and summarize papers."""
    if request.sources:
        agent.discovery = _discovery_for_sources(request.sources)
    runner = AgentRunner(agents=[agent])
    result = runner.run(query=request.query, max_results=request.max_results)
    return _serialize_run(result)


@router.post("/synthesize", response_model=AgentRunResponse)
def run_synthesis(
    request: AgentRunRequest,
    research_agent: ResearchAgent = Depends(get_research_agent),
    synthesis_agent: SynthesisAgent = Depends(get_synthesis_agent),
) -> AgentRunResponse:
    """Run research + synthesis agents in sequence."""
    if request.sources:
        research_agent.discovery = _discovery_for_sources(request.sources)
    runner = AgentRunner(agents=[research_agent, synthesis_agent])
    result = runner.run(query=request.query, max_results=request.max_results)
    return _serialize_run(result)


@router.post("/run", response_model=AgentRunResponse)
def run_full_crew(
    request: AgentRunRequest,
    research_agent: ResearchAgent = Depends(get_research_agent),
    synthesis_agent: SynthesisAgent = Depends(get_synthesis_agent),
) -> AgentRunResponse:
    """Alias for /synthesize — runs the full research crew."""
    if request.sources:
        research_agent.discovery = _discovery_for_sources(request.sources)
    runner = AgentRunner(agents=[research_agent, synthesis_agent])
    result = runner.run(query=request.query, max_results=request.max_results)
    return _serialize_run(result)


@router.post("/research/iterative", response_model=IterativeResearchResponse)
def run_iterative_research(
    request: IterativeResearchRequest,
    agent: IterativeResearchAgent = Depends(get_iterative_research_agent),
) -> IterativeResearchResponse:
    """Agentic multi-round research: LLM plans queries, searches, refines, synthesizes."""
    if request.sources:
        agent.discovery = _discovery_for_sources(request.sources)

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
