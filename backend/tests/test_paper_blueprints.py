from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from app.api.v1.endpoints.blueprints import get_paper_blueprint_store, get_writing_agent
from app.main import create_app
from app.services.blueprint_store import PaperBlueprint, PaperBlueprintStore, ReferencePaper, SectionBrief

app = create_app()
client = TestClient(app)

SAMPLE_STYLE_BLUEPRINT = {
    "id": str(uuid.uuid4()),
    "author_id": "openalex:A999",
    "author_name": "Jane Researcher",
    "section_patterns": ["Abstract → Introduction → Related Work → Method → Experiments → Conclusion"],
    "tone": "Formal, first-person plural.",
    "contribution_framing": "Numbered contributions in the introduction.",
    "citation_style_notes": "Extensive related-work section.",
    "sample_phrases": ["We propose...", "Our method achieves..."],
    "keywords": ["attention", "transformer"],
    "reference_papers": [
        {
            "paper_id": "openalex:W001",
            "title": "Attention Is All You Need",
            "authors": ["Jane Researcher"],
            "year": 2017,
            "url": "https://example.com/attention",
        }
    ],
}

SAMPLE_SECTIONS = [
    SectionBrief(name="Abstract", brief="Summarise the paper.", word_target=200),
    SectionBrief(name="Introduction", brief="State the problem.", word_target=600),
    SectionBrief(name="Method", brief="Describe the approach.", word_target=800),
    SectionBrief(name="Experiments", brief="Evaluate on benchmarks.", word_target=700),
    SectionBrief(name="Conclusion", brief="Summarise contributions.", word_target=300),
]

FIXED_ID = str(uuid.uuid4())

SAMPLE_PAPER_BLUEPRINT = PaperBlueprint(
    id=FIXED_ID,
    style_blueprint_id=SAMPLE_STYLE_BLUEPRINT["id"],
    author_name="Jane Researcher",
    topic="Efficient attention for long documents",
    claims=["Linear time complexity", "State-of-the-art on LongBench"],
    target_venue="NeurIPS",
    sections=SAMPLE_SECTIONS,
    reference_papers=[
        ReferencePaper(
            paper_id="openalex:W001",
            title="Attention Is All You Need",
            authors=["Jane Researcher"],
            year=2017,
            url="https://example.com/attention",
        )
    ],
    metadata={"llm_used": False, "section_count": 5},
)


# ------------------------------------------------------------------ #
# Mocks                                                               #
# ------------------------------------------------------------------ #

class _MockWritingAgent:
    def run(self, context):
        from app.agents.base import AgentResult
        from app.agents.writing_agent import _paper_bp_to_dict

        return AgentResult(
            agent_name="writing_agent",
            output={
                "blueprint_id": FIXED_ID,
                "blueprint": _paper_bp_to_dict(SAMPLE_PAPER_BLUEPRINT),
            },
        )


class _MockPaperBlueprintStore:
    def __init__(self) -> None:
        self._store = {FIXED_ID: SAMPLE_PAPER_BLUEPRINT}

    def create(self, bp: PaperBlueprint) -> PaperBlueprint:
        self._store[bp.id] = bp
        return bp

    def get(self, bp_id: str) -> PaperBlueprint | None:
        return self._store.get(bp_id)


_mock_store = _MockPaperBlueprintStore()


# ------------------------------------------------------------------ #
# API tests                                                           #
# ------------------------------------------------------------------ #

def test_create_paper_blueprint():
    app.dependency_overrides[get_writing_agent] = lambda: _MockWritingAgent()
    try:
        response = client.post(
            "/api/v1/blueprints/paper",
            json={
                "topic": "Efficient attention for long documents",
                "claims": ["Linear time complexity"],
                "target_venue": "NeurIPS",
                "author_name": "Jane Researcher",
                "style_blueprint_id": SAMPLE_STYLE_BLUEPRINT["id"],
                "style_blueprint": SAMPLE_STYLE_BLUEPRINT,
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["topic"] == "Efficient attention for long documents"
        assert data["target_venue"] == "NeurIPS"
        assert "blueprint_id" in data
        assert isinstance(data["sections"], list)
        assert len(data["sections"]) > 0
        assert all("name" in s and "brief" in s for s in data["sections"])
        assert data["reference_papers"][0]["paper_id"] == "openalex:W001"
    finally:
        app.dependency_overrides.pop(get_writing_agent, None)


def test_create_paper_blueprint_missing_topic():
    response = client.post(
        "/api/v1/blueprints/paper",
        json={"topic": ""},
    )
    assert response.status_code == 422


def test_get_paper_blueprint():
    app.dependency_overrides[get_paper_blueprint_store] = lambda: _mock_store
    try:
        response = client.get(f"/api/v1/blueprints/paper/{FIXED_ID}")
        assert response.status_code == 200
        data = response.json()
        assert data["blueprint_id"] == FIXED_ID
        assert data["topic"] == "Efficient attention for long documents"
        assert data["target_venue"] == "NeurIPS"
        assert len(data["sections"]) == 5
        assert data["sections"][0]["name"] == "Abstract"
        assert data["reference_papers"][0]["title"] == "Attention Is All You Need"
    finally:
        app.dependency_overrides.pop(get_paper_blueprint_store, None)


def test_get_paper_blueprint_not_found():
    app.dependency_overrides[get_paper_blueprint_store] = lambda: _mock_store
    try:
        response = client.get("/api/v1/blueprints/paper/does-not-exist")
        assert response.status_code == 404
    finally:
        app.dependency_overrides.pop(get_paper_blueprint_store, None)


# ------------------------------------------------------------------ #
# Unit tests                                                          #
# ------------------------------------------------------------------ #

def test_paper_blueprint_store_crud():
    store = PaperBlueprintStore()
    bp = PaperBlueprint(
        id="",
        style_blueprint_id="style-abc",
        author_name="Test Author",
        topic="Test topic",
        claims=["Claim 1"],
        target_venue="ICML",
        sections=[SectionBrief(name="Intro", brief="Introduce.", word_target=500)],
        reference_papers=[ReferencePaper(paper_id="s2:P1", title="Ref Paper")],
    )
    created = store.create(bp)
    assert created.id != ""
    assert store.get(created.id) is not None
    assert store.delete(created.id) is True
    assert store.get(created.id) is None


def test_writing_agent_heuristic_no_style_blueprint():
    """Agent works offline without a style blueprint."""
    from app.agents.base import AgentContext
    from app.agents.llm import FakeLLM
    from app.agents.writing_agent import WritingAgent

    store = PaperBlueprintStore()
    agent = WritingAgent(llm=FakeLLM(), store=store)
    context = AgentContext(
        query="Efficient attention mechanisms",
        data={"topic": "Efficient attention mechanisms", "claims": ["Faster inference"]},
    )
    result = agent.run(context)
    bp = result.output["blueprint"]
    assert bp["topic"] == "Efficient attention mechanisms"
    assert isinstance(bp["sections"], list) and len(bp["sections"]) >= 5
    assert all("name" in s and "brief" in s for s in bp["sections"])
    assert bp["reference_papers"] == []


def test_writing_agent_heuristic_with_style_blueprint():
    """Section names are derived from the style blueprint's section pattern."""
    from app.agents.base import AgentContext
    from app.agents.llm import FakeLLM
    from app.agents.writing_agent import WritingAgent

    store = PaperBlueprintStore()
    agent = WritingAgent(llm=FakeLLM(), store=store)
    context = AgentContext(
        query="RAG for long-form QA",
        data={
            "topic": "RAG for long-form QA",
            "style_blueprint": SAMPLE_STYLE_BLUEPRINT,
            "claims": ["Better factual accuracy"],
        },
    )
    result = agent.run(context)
    bp = result.output["blueprint"]
    section_names = [s["name"] for s in bp["sections"]]
    # Blueprint pattern → should include Abstract and Introduction
    assert "Abstract" in section_names
    assert "Introduction" in section_names
    # Style corpus papers must not become citation references by default.
    assert bp["reference_papers"] == []


def test_writing_agent_keeps_style_and_references_separate():
    """Explicit reference_papers win; style blueprint corpus is ignored for citations."""
    from app.agents.base import AgentContext
    from app.agents.llm import FakeLLM
    from app.agents.writing_agent import WritingAgent

    store = PaperBlueprintStore()
    agent = WritingAgent(llm=FakeLLM(), store=store)
    citation_refs = [
        {
            "paper_id": "openalex:W999",
            "title": "Survey of Long-Context Models",
            "authors": ["Other Author"],
            "year": 2024,
            "url": "https://example.com/survey",
        }
    ]
    context = AgentContext(
        query="Efficient attention for long documents",
        data={
            "topic": "Efficient attention for long documents",
            "style_blueprint": SAMPLE_STYLE_BLUEPRINT,
            "reference_papers": citation_refs,
            "claims": ["Linear time complexity"],
        },
    )
    result = agent.run(context)
    bp = result.output["blueprint"]
    assert len(bp["reference_papers"]) == 1
    assert bp["reference_papers"][0]["paper_id"] == "openalex:W999"
    assert bp["reference_papers"][0]["title"] == "Survey of Long-Context Models"
    # Style author's corpus paper must not be mixed in.
    assert all(ref["paper_id"] != "openalex:W001" for ref in bp["reference_papers"])


def test_writing_agent_missing_topic():
    from app.agents.base import AgentContext
    from app.agents.llm import FakeLLM
    from app.agents.writing_agent import WritingAgent

    agent = WritingAgent(llm=FakeLLM())
    context = AgentContext(query="", data={"topic": ""})
    with pytest.raises(ValueError, match="topic"):
        agent.run(context)


def test_writing_agent_persists_to_store():
    from app.agents.base import AgentContext
    from app.agents.llm import FakeLLM
    from app.agents.writing_agent import WritingAgent

    store = PaperBlueprintStore()
    agent = WritingAgent(llm=FakeLLM(), store=store)
    context = AgentContext(
        query="Neural architecture search",
        data={"topic": "Neural architecture search", "target_venue": "ICLR"},
    )
    result = agent.run(context)
    bp_id = result.output["blueprint_id"]
    stored = store.get(bp_id)
    assert stored is not None
    assert stored.target_venue == "ICLR"
