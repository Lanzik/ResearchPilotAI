from __future__ import annotations

from unittest.mock import Mock

from fastapi.testclient import TestClient

from app.agents.base import AgentContext
from app.agents.conversation_simulator import ConversationSimulator
from app.agents.llm import FakeLLM
from app.agents.outline_synthesizer import OutlineSynthesizer
from app.agents.perspective_agent import PerspectiveAgent
from app.agents.storm_research_agent import StormResearchAgent
from app.api.v1.endpoints.storm import (
    get_conversation_simulator,
    get_outline_synthesizer,
    get_perspective_agent,
    get_storm_research_agent,
    get_storm_store,
)
from app.main import create_app
from app.models.paper import Paper, PaperSource
from app.services.paper_discovery import PaperDiscoveryService
from app.services.storm_store import StormStore


def _make_paper(title: str, abstract: str = "An abstract about methods and evaluation.") -> Paper:
    return Paper(
        source=PaperSource.ARXIV,
        external_id="123",
        title=title,
        abstract=abstract,
        authors=["Ada Researcher"],
        url="https://example.com/paper",
    )


def test_perspective_agent_discovers_goal_and_perspectives():
    store = StormStore()
    agent = PerspectiveAgent(llm=FakeLLM(), store=store)
    result = agent.run(
        AgentContext(
            query="How can retrieval-augmented generation reduce hallucination?",
            data={"topic": "How can retrieval-augmented generation reduce hallucination?", "max_perspectives": 6},
        )
    )
    assert result.agent_name == "perspective_agent"
    assert result.output["session_id"]
    goal = result.output["research_goal"]
    assert goal["topic"]
    assert goal["domain"]
    assert isinstance(goal["assumptions"], list)
    perspectives = result.output["perspectives"]
    assert 5 <= len(perspectives) <= 10
    assert all(p["label"] and p["expert_persona"] for p in perspectives)
    session = store.get(result.output["session_id"])
    assert session is not None
    assert len(session.perspectives) == len(perspectives)


def test_conversation_simulator_grounds_answers_or_states_missing():
    store = StormStore()
    perspective_agent = PerspectiveAgent(llm=FakeLLM(), store=store)
    discovery = Mock(spec=PaperDiscoveryService)
    discovery.search.return_value = [
        _make_paper("RAG Hallucination Study", "Retrieval reduces unsupported claims in QA.")
    ]
    sim = ConversationSimulator(llm=FakeLLM(), store=store, discovery=discovery)

    created = perspective_agent.run(
        AgentContext(data={"topic": "RAG hallucination", "max_perspectives": 5})
    )
    session_id = created.output["session_id"]
    perspective_id = created.output["perspectives"][0]["id"]

    result = sim.run(
        AgentContext(
            data={
                "session_id": session_id,
                "perspective_id": perspective_id,
                "max_turns": 3,
                "max_papers": 3,
                "retrieve_papers": True,
            }
        )
    )
    turns = result.output["turns"]
    assert len(turns) == 6  # 3 writer + 3 expert
    assert turns[0]["role"] == "writer"
    assert turns[1]["role"] == "expert"
    assert turns[1]["confidence"] in {"high", "medium", "low"}
    assert result.output["papers_used"]
    assert discovery.search.called


def test_conversation_simulator_without_papers_reports_missing_evidence():
    store = StormStore()
    perspective_agent = PerspectiveAgent(llm=FakeLLM(), store=store)
    discovery = Mock(spec=PaperDiscoveryService)
    discovery.search.return_value = []
    sim = ConversationSimulator(llm=FakeLLM(), store=store, discovery=discovery)

    created = perspective_agent.run(AgentContext(data={"topic": "obscure niche topic xyz", "max_perspectives": 5}))
    session_id = created.output["session_id"]
    perspective_id = created.output["perspectives"][0]["id"]

    result = sim.run(
        AgentContext(
            data={
                "session_id": session_id,
                "perspective_id": perspective_id,
                "max_turns": 3,
                "max_papers": 2,
                "retrieve_papers": True,
            }
        )
    )
    expert_turns = [t for t in result.output["turns"] if t["role"] == "expert"]
    assert expert_turns
    assert all(t["missing_evidence"] for t in expert_turns)
    assert all(t["confidence"] == "low" for t in expert_turns)


def test_storm_research_agent_full_pipeline_report_sections():
    store = StormStore()
    discovery = Mock(spec=PaperDiscoveryService)
    discovery.search.return_value = [_make_paper("Survey of Multi-Perspective Research")]
    agent = StormResearchAgent(llm=FakeLLM(), store=store, discovery=discovery)

    result = agent.run(
        AgentContext(
            data={
                "topic": "retrieval-augmented generation for long documents",
                "max_perspectives": 5,
                "max_turns": 3,
                "max_papers_per_perspective": 1,
                "retrieve_papers": True,
                "build_outline": True,
            }
        )
    )
    output = result.output
    assert output["session_id"]
    assert len(output["perspectives"]) == 5
    assert len(output["expert_discussions"]) == 5
    assert output["knowledge_gaps"]
    assert output["research_roadmap"]
    assert "Future Research" in output["mind_map"]
    assert output["mind_map_graph"]["nodes"]
    assert output["mind_map_graph"]["edges"]
    assert any(n["group"] == "topic" for n in output["mind_map_graph"]["nodes"])
    assert output["suggested_next_papers"]
    report = output["report_markdown"]
    for heading in (
        "# Research Goal",
        "# Perspectives",
        "# Expert Discussions",
        "# Knowledge Gaps",
        "# Research Roadmap",
        "# Mind Map",
        "# Suggested Next Papers",
    ):
        assert heading in report
    assert output["outline"] is not None
    assert output["outline"]["sections"]


def test_outline_synthesizer_refines_with_dossier():
    store = StormStore()
    discovery = Mock(spec=PaperDiscoveryService)
    discovery.search.return_value = []
    storm = StormResearchAgent(llm=FakeLLM(), store=store, discovery=discovery)
    run = storm.run(
        AgentContext(
            data={
                "topic": "efficient attention",
                "max_perspectives": 5,
                "max_turns": 3,
                "max_papers_per_perspective": 0,
                "retrieve_papers": False,
                "build_outline": False,
            }
        )
    )
    synthesizer = OutlineSynthesizer(llm=FakeLLM(), store=store)
    result = synthesizer.run(
        AgentContext(data={"session_id": run.output["session_id"], "refine": True})
    )
    outline = result.output["outline"]
    assert outline["topic"] == "efficient attention"
    assert outline["sections"]
    assert outline["source_conversation_ids"]


def test_storm_api_perspectives_and_session():
    app = create_app()
    store = StormStore()
    agent = PerspectiveAgent(llm=FakeLLM(), store=store)
    app.dependency_overrides[get_storm_store] = lambda: store
    app.dependency_overrides[get_perspective_agent] = lambda: agent
    client = TestClient(app)
    try:
        response = client.post(
            "/api/v1/storm/perspectives",
            json={"topic": "climate impacts of large language models", "max_perspectives": 6},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["session_id"]
        assert len(data["perspectives"]) == 6
        assert data["research_goal"]["domain"]

        session_resp = client.get(f"/api/v1/storm/sessions/{data['session_id']}")
        assert session_resp.status_code == 200
        assert session_resp.json()["topic"]
    finally:
        app.dependency_overrides.clear()


def test_storm_api_run_without_network():
    app = create_app()
    store = StormStore()
    discovery = Mock(spec=PaperDiscoveryService)
    discovery.search.return_value = [_make_paper("Green AI")]
    agent = StormResearchAgent(llm=FakeLLM(), store=store, discovery=discovery)
    app.dependency_overrides[get_storm_store] = lambda: store
    app.dependency_overrides[get_storm_research_agent] = lambda: agent
    client = TestClient(app)
    try:
        response = client.post(
            "/api/v1/storm/run",
            json={
                "topic": "environmental cost of training large models",
                "max_perspectives": 5,
                "max_turns": 3,
                "max_papers_per_perspective": 1,
                "retrieve_papers": True,
                "build_outline": True,
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert "# Research Goal" in data["report_markdown"]
        assert data["outline"]["sections"]
        assert data["knowledge_gaps"]
    finally:
        app.dependency_overrides.clear()


def test_storm_api_conversation_and_outline():
    app = create_app()
    store = StormStore()
    discovery = Mock(spec=PaperDiscoveryService)
    discovery.search.return_value = [_make_paper("Policy Paper")]
    perspective_agent = PerspectiveAgent(llm=FakeLLM(), store=store)
    simulator = ConversationSimulator(llm=FakeLLM(), store=store, discovery=discovery)
    synthesizer = OutlineSynthesizer(llm=FakeLLM(), store=store)

    app.dependency_overrides[get_storm_store] = lambda: store
    app.dependency_overrides[get_perspective_agent] = lambda: perspective_agent
    app.dependency_overrides[get_conversation_simulator] = lambda: simulator
    app.dependency_overrides[get_outline_synthesizer] = lambda: synthesizer
    app.dependency_overrides[get_storm_research_agent] = lambda: StormResearchAgent(
        llm=FakeLLM(), store=store, discovery=discovery
    )
    client = TestClient(app)
    try:
        created = client.post(
            "/api/v1/storm/perspectives",
            json={"topic": "AI governance frameworks", "max_perspectives": 5},
        ).json()
        perspective_id = created["perspectives"][0]["id"]
        convo = client.post(
            "/api/v1/storm/conversations",
            json={
                "session_id": created["session_id"],
                "perspective_id": perspective_id,
                "max_turns": 3,
                "max_papers": 1,
            },
        )
        assert convo.status_code == 200
        assert len(convo.json()["turns"]) == 6

        outline = client.post(
            "/api/v1/storm/outline",
            json={"session_id": created["session_id"], "refine": True},
        )
        assert outline.status_code == 200
        assert outline.json()["sections"]

        mindmap = client.post(
            "/api/v1/storm/mindmap",
            json={"session_id": created["session_id"]},
        )
        assert mindmap.status_code == 200
        payload = mindmap.json()
        assert payload["mind_map"]
        assert payload["mind_map_graph"]["nodes"]
        assert any(n["group"] == "perspective" for n in payload["mind_map_graph"]["nodes"])
    finally:
        app.dependency_overrides.clear()


def test_storm_session_not_found():
    app = create_app()
    app.dependency_overrides[get_storm_store] = lambda: StormStore()
    client = TestClient(app)
    try:
        response = client.get("/api/v1/storm/sessions/missing-id")
        assert response.status_code == 404
    finally:
        app.dependency_overrides.clear()
