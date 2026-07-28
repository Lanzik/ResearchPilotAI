from unittest.mock import Mock

from app.agents.base import AgentContext
from app.agents.iterative_research_agent import IterativeResearchAgent
from app.agents.llm import FakeLLM
from app.models.paper import Paper, PaperSource
from app.services.paper_discovery import PaperDiscoveryService


def _make_paper(title: str, source: PaperSource = PaperSource.ARXIV) -> Paper:
    return Paper(
        source=source,
        external_id="123",
        title=title,
        abstract="Abstract",
        authors=["Author"],
    )


def test_iterative_agent_plans_queries_then_searches():
    mock_discovery = Mock(spec=PaperDiscoveryService)
    mock_discovery.sources = []
    mock_discovery.search.side_effect = [
        [_make_paper("Initial Paper A")],
        [_make_paper("Initial Paper B")],
        [_make_paper("Initial Paper C")],
        [_make_paper("Follow-up Paper 1")],
        [_make_paper("Follow-up Paper 2")],
    ]

    agent = IterativeResearchAgent(
        discovery=mock_discovery,
        llm=FakeLLM(),
        max_rounds=2,
        follow_up_queries=2,
        max_results_per_query=5,
        initial_queries=3,
    )
    context = AgentContext(query="machine learning")
    result = agent.run(context)

    assert result.agent_name == "iterative_research_agent"
    assert result.output["total_papers"] == 5
    assert result.output["planned_queries"] == [
        "machine learning",
        "machine learning survey",
        "machine learning methods",
    ]
    assert len(result.output["search_log"]) == 5  # 3 planned + 2 follow-ups
    assert result.output["follow_up_queries"] == [
        "machine learning applications",
        "machine learning benchmarks",
    ]
    assert mock_discovery.search.call_count == 5


def test_iterative_agent_respects_context_overrides():
    mock_discovery = Mock(spec=PaperDiscoveryService)
    mock_discovery.sources = []
    mock_discovery.search.return_value = [_make_paper("Only Paper")]

    agent = IterativeResearchAgent(
        discovery=mock_discovery,
        llm=FakeLLM(),
        max_rounds=4,
        follow_up_queries=5,
        initial_queries=3,
    )
    context = AgentContext(
        query="transformers",
        data={"max_rounds": 1, "follow_up_queries": 0, "initial_queries": 1},
    )
    result = agent.run(context)

    assert result.output["total_papers"] == 1
    assert len(result.output["search_log"]) == 1
    assert mock_discovery.search.call_count == 1


def test_iterative_agent_deduplicates_papers():
    mock_discovery = Mock(spec=PaperDiscoveryService)
    mock_discovery.sources = []
    mock_discovery.search.side_effect = [
        [_make_paper("Same Paper")],
        [_make_paper("Same Paper")],
        [_make_paper("Different Paper")],
        [_make_paper("Same Paper")],
        [_make_paper("Another Paper")],
    ]

    agent = IterativeResearchAgent(
        discovery=mock_discovery,
        llm=FakeLLM(),
        max_rounds=2,
        follow_up_queries=2,
        max_results_per_query=5,
        initial_queries=3,
    )
    context = AgentContext(query="machine learning")
    result = agent.run(context)

    assert result.output["total_papers"] == 3


def test_iterative_agent_run_stream_emits_events():
    mock_discovery = Mock(spec=PaperDiscoveryService)
    mock_discovery.sources = []
    mock_discovery.search.side_effect = [
        [_make_paper("Initial Paper A")],
        [_make_paper("Initial Paper B")],
        [_make_paper("Initial Paper C")],
        [_make_paper("Follow-up Paper 1")],
        [_make_paper("Follow-up Paper 2")],
    ]

    agent = IterativeResearchAgent(
        discovery=mock_discovery,
        llm=FakeLLM(),
        max_rounds=2,
        follow_up_queries=2,
        max_results_per_query=5,
        initial_queries=3,
    )
    events = list(agent.run_stream(
        AgentContext(query="machine learning", data={"skip_synthesis": False})
    ))

    types = [e["type"] for e in events]
    assert "planned_queries" in types
    assert "search" in types
    assert "paper" in types
    assert "synthesis_chunk" in types
    assert types[-1] == "result"

    result = events[-1]["output"]
    assert result["total_papers"] == 5
    assert result["synthesis"]


def test_iterative_agent_deep_search_uses_abstracts_for_follow_ups():
    class _CaptureLLM:
        def __init__(self):
            self.prompts = []

        def invoke(self, prompt):
            self.prompts.append(prompt)
            if "Convert the research question" in prompt:
                class _Response:
                    content = '["machine learning"]'
                return _Response()
            class _Response:
                content = '["refined query"]'
            return _Response()

        def stream(self, prompt):
            self.prompts.append(prompt)
            class _Chunk:
                content = "Synthesis"
            yield _Chunk()

    mock_discovery = Mock(spec=PaperDiscoveryService)
    mock_discovery.sources = []
    mock_discovery.search.return_value = [
        _make_paper("Paper A"),
    ]

    llm = _CaptureLLM()
    agent = IterativeResearchAgent(
        discovery=mock_discovery,
        llm=llm,
        max_rounds=2,
        follow_up_queries=1,
        initial_queries=1,
    )

    agent.run(
        AgentContext(
            query="machine learning",
            data={"deep_search": True, "skip_synthesis": False},
        )
    )

    follow_up_prompt = next(
        prompt for prompt in llm.prompts if "Suggest 1 concise follow-up search queries" in prompt
    )
    assert "Abstract:" in follow_up_prompt
    assert "Paper A" in follow_up_prompt
    assert "Abstract" in follow_up_prompt


def test_iterative_agent_handles_no_papers():
    mock_discovery = Mock(spec=PaperDiscoveryService)
    mock_discovery.sources = []
    mock_discovery.search.return_value = []

    agent = IterativeResearchAgent(
        discovery=mock_discovery,
        llm=FakeLLM(),
        max_rounds=2,
        follow_up_queries=2,
    )
    context = AgentContext(query="machine learning", data={"skip_synthesis": False})
    result = agent.run(context)

    assert result.output["total_papers"] == 0
    assert "No papers were found" in result.output["synthesis"]
