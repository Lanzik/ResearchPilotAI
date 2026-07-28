from unittest.mock import Mock

from app.agents.iterative_research_agent import IterativeResearchAgent
from app.agents.llm import FakeLLM
from app.agents.paper_chat_agent import PaperChatAgent
from app.models.paper import Paper, PaperSource
from app.orchestrator.research_crew import ResearchCrewOrchestrator
from app.orchestrator.state import OrchestratorState
from app.orchestrator.tools import build_orchestrator_tools, default_search_agent
from app.services.paper_discovery import PaperDiscoveryService

SAMPLE_PAPER = {
    "id": "arxiv:2301.12345",
    "source": "arxiv",
    "external_id": "2301.12345",
    "title": "Sample Paper",
    "authors": ["Alice Author"],
    "abstract": "An abstract about machine learning.",
    "categories": ["cs.LG"],
    "published": "2023-01-15T00:00:00",
    "url": "https://example.com/paper",
    "pdf_url": "https://example.com/paper.pdf",
    "metadata": {"citation_count": 10},
}


def _make_paper(title: str) -> Paper:
    return Paper(
        source=PaperSource.ARXIV,
        external_id="123",
        title=title,
        abstract="Abstract",
        authors=["Author"],
    )


def test_orchestrator_search_tool_populates_state():
    mock_discovery = Mock(spec=PaperDiscoveryService)
    mock_discovery.sources = []
    mock_discovery.search.return_value = [_make_paper("Found Paper")]

    search_agent = IterativeResearchAgent(
        discovery=mock_discovery,
        llm=FakeLLM(),
        max_rounds=1,
        follow_up_queries=0,
        initial_queries=1,
    )
    chat_agent = PaperChatAgent(llm=FakeLLM())
    state = OrchestratorState(
        search_max_rounds=1,
        search_follow_up_queries=0,
        search_initial_queries=1,
    )
    tools = build_orchestrator_tools(
        state,
        search_agent=search_agent,
        chat_agent=chat_agent,
    )

    output = tools[0].run("machine learning")
    assert "total_papers" in output
    assert len(state.papers) == 1
    assert state.papers[0]["title"] == "Found Paper"


def test_orchestrator_analyze_tools():
    search_agent = default_search_agent(llm=FakeLLM())
    chat_agent = PaperChatAgent(llm=FakeLLM())
    state = OrchestratorState(papers=[SAMPLE_PAPER], focus="methods")
    tools = build_orchestrator_tools(
        state,
        search_agent=search_agent,
        chat_agent=chat_agent,
    )

    metadata_output = tools[1].run()
    assert "records" in metadata_output
    assert state.metadata[0]["title"] == "Sample Paper"

    synthesis_output = tools[2].run("methods")
    assert "Sample Paper" in synthesis_output
    assert state.synthesis


def test_research_crew_orchestrator_search_workflow():
    mock_discovery = Mock(spec=PaperDiscoveryService)
    mock_discovery.sources = []
    mock_discovery.search.return_value = [_make_paper("Crew Paper")]

    orchestrator = ResearchCrewOrchestrator(llm=FakeLLM())
    orchestrator._search_agent = IterativeResearchAgent(
        discovery=mock_discovery,
        llm=FakeLLM(),
        max_rounds=1,
        follow_up_queries=0,
        initial_queries=1,
    )

    result = orchestrator.run(
        "search",
        query="transformers",
        max_rounds=1,
        follow_up_queries=0,
        initial_queries=1,
    )

    assert result["workflow"] == "search"
    assert result["total_papers"] == 1
    assert result["papers"][0]["title"] == "Crew Paper"
    assert result["crew_output"]


def test_research_crew_orchestrator_analyze_workflow():
    orchestrator = ResearchCrewOrchestrator(llm=FakeLLM())
    result = orchestrator.run(
        "analyze",
        query="methods in selected papers",
        papers=[SAMPLE_PAPER],
        focus="methods",
    )

    assert result["workflow"] == "analyze"
    assert len(result["metadata"]) == 1
    assert result["synthesis"]
    assert "Sample Paper" in result["synthesis"]
