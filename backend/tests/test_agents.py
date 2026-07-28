from unittest.mock import Mock

from app.agents.base import AgentContext, AgentResult, BaseAgent
from app.agents.llm import FakeLLM
from app.agents.research_agent import ResearchAgent
from app.agents.runner import AgentRunner
from app.agents.synthesis_agent import SynthesisAgent
from app.models.paper import Paper, PaperSource
from app.services.paper_discovery import PaperDiscoveryService


class _FakeAgent(BaseAgent):
    name = "fake_agent"

    def run(self, context: AgentContext) -> AgentResult:
        return AgentResult(agent_name=self.name, output={"query": context.query})


def test_agent_runner_runs_agents_sequentially():
    runner = AgentRunner(agents=[_FakeAgent(), _FakeAgent()])
    result = runner.run(query="test query")

    assert result["query"] == "test query"
    assert len(result["steps"]) == 2
    assert result["steps"][0]["agent_name"] == "fake_agent"


def test_research_agent_with_mock_discovery():
    mock_discovery = Mock(spec=PaperDiscoveryService)
    mock_discovery.sources = []
    mock_discovery.search.return_value = [
        Paper(
            source=PaperSource.ARXIV,
            external_id="123",
            title="Sample Paper",
            abstract="This is a sample abstract.",
            authors=["Alice"],
            categories=["cs.CL"],
        )
    ]

    agent = ResearchAgent(discovery=mock_discovery, llm=FakeLLM())
    context = AgentContext(query="machine learning")
    result = agent.run(context)

    assert result.agent_name == "research_agent"
    assert result.output["total_papers"] == 1
    assert result.output["papers"][0]["title"] == "Sample Paper"
    mock_discovery.search.assert_called_once_with(query="machine learning", max_results=10)


def test_synthesis_agent_with_papers():
    papers = [
        Paper(
            source=PaperSource.ARXIV,
            external_id="123",
            title="Paper One",
            abstract="Abstract one.",
            authors=["Alice"],
            categories=["Machine Learning"],
        ),
        Paper(
            source=PaperSource.OPENALEX,
            external_id="456",
            title="Paper Two",
            abstract="Abstract two.",
            authors=["Bob"],
            categories=["Machine Learning", "AI"],
        ),
    ]

    agent = SynthesisAgent(llm=FakeLLM())
    context = AgentContext(query="machine learning", data={"papers": papers})
    result = agent.run(context)

    assert result.agent_name == "synthesis_agent"
    assert result.output["total_papers"] == 2
    assert "Machine Learning" in result.output["synthesis"]


def test_synthesis_agent_without_papers():
    agent = SynthesisAgent(llm=FakeLLM())
    context = AgentContext(query="machine learning", data={"papers": []})
    result = agent.run(context)

    assert result.output["synthesis"] == "No papers available to synthesize."
