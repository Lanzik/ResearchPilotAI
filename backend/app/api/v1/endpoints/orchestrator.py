from __future__ import annotations

from fastapi import APIRouter, Depends

from app.orchestrator.research_crew import ResearchCrewOrchestrator
from app.schemas.orchestrator import OrchestratorRunRequest, OrchestratorRunResponse

router = APIRouter(prefix="/orchestrator", tags=["orchestrator"])


def get_research_crew_orchestrator() -> ResearchCrewOrchestrator:
    return ResearchCrewOrchestrator()


@router.post("/run", response_model=OrchestratorRunResponse)
def run_orchestrator(
    request: OrchestratorRunRequest,
    orchestrator: ResearchCrewOrchestrator = Depends(get_research_crew_orchestrator),
) -> OrchestratorRunResponse:
    """Run a CrewAI-managed workflow across ResearchPilot agents."""
    if request.sources:
        orchestrator = ResearchCrewOrchestrator(sources=request.sources)

    result = orchestrator.run(
        request.workflow,
        query=request.query,
        papers=request.papers,
        focus=request.focus,
        message=request.message,
        max_rounds=request.max_rounds,
        follow_up_queries=request.follow_up_queries,
        max_results_per_query=request.max_results_per_query,
        initial_queries=request.initial_queries,
        deep_search=request.deep_search,
    )
    return OrchestratorRunResponse(**result)
