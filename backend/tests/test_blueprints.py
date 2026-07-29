from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from app.api.v1.endpoints.blueprints import get_blueprint_store, get_style_blueprint_agent
from app.main import create_app
from app.services.blueprint_store import BlueprintStore, ReferencePaper, StyleBlueprint

app = create_app()
client = TestClient(app)

SAMPLE_PAPERS = [
    {
        "paper_id": "openalex:W001",
        "title": "Attention Is All You Need",
        "abstract": "We propose the Transformer architecture based solely on attention.",
        "authors": ["Jane Researcher"],
        "categories": ["cs.CL", "cs.LG"],
        "year": 2017,
    },
    {
        "paper_id": "openalex:W002",
        "title": "BERT: Pre-training Deep Bidirectional Transformers",
        "abstract": "We introduce BERT, a new language representation model.",
        "authors": ["Jane Researcher"],
        "categories": ["cs.CL"],
        "year": 2019,
    },
]

SAMPLE_BLUEPRINT = StyleBlueprint(
    id=str(uuid.uuid4()),
    author_id="openalex:A999",
    author_name="Jane Researcher",
    paper_ids=["openalex:W001", "openalex:W002"],
    section_patterns=["Abstract → Introduction → Method → Experiments → Conclusion"],
    tone="Formal, first-person plural, cautious claims.",
    contribution_framing="Numbered contributions in the introduction.",
    citation_style_notes="Extensive related-work; 3–5 baselines compared.",
    sample_phrases=["We propose...", "Our main contribution is..."],
    keywords=["attention", "transformer", "language"],
    reference_papers=[
        ReferencePaper(
            paper_id="openalex:W001",
            title="Attention Is All You Need",
            authors=["Jane Researcher"],
            year=2017,
            url="https://example.com/attention",
        ),
        ReferencePaper(
            paper_id="openalex:W002",
            title="BERT: Pre-training Deep Bidirectional Transformers",
            authors=["Jane Researcher"],
            year=2019,
            url="https://example.com/bert",
        ),
    ],
    metadata={"paper_count": 2, "llm_used": False},
)


# ------------------------------------------------------------------ #
# Fixtures                                                             #
# ------------------------------------------------------------------ #

class _MockAgent:
    """Returns a fixed blueprint without calling any LLM or source."""

    def run(self, context):
        from app.agents.base import AgentResult

        bp_id = SAMPLE_BLUEPRINT.id
        return AgentResult(
            agent_name="style_blueprint_agent",
            output={
                "blueprint_id": bp_id,
                "blueprint": {
                    "id": bp_id,
                    "author_id": SAMPLE_BLUEPRINT.author_id,
                    "author_name": SAMPLE_BLUEPRINT.author_name,
                    "paper_ids": SAMPLE_BLUEPRINT.paper_ids,
                    "section_patterns": SAMPLE_BLUEPRINT.section_patterns,
                    "tone": SAMPLE_BLUEPRINT.tone,
                    "contribution_framing": SAMPLE_BLUEPRINT.contribution_framing,
                    "citation_style_notes": SAMPLE_BLUEPRINT.citation_style_notes,
                    "sample_phrases": SAMPLE_BLUEPRINT.sample_phrases,
                    "keywords": SAMPLE_BLUEPRINT.keywords,
                    "reference_papers": [
                        {
                            "paper_id": paper.paper_id,
                            "title": paper.title,
                            "authors": paper.authors,
                            "year": paper.year,
                            "url": paper.url,
                        }
                        for paper in SAMPLE_BLUEPRINT.reference_papers
                    ],
                    "metadata": SAMPLE_BLUEPRINT.metadata,
                },
            },
        )


class _MockStore:
    def __init__(self) -> None:
        self._store: dict[str, StyleBlueprint] = {SAMPLE_BLUEPRINT.id: SAMPLE_BLUEPRINT}

    def create(self, blueprint: StyleBlueprint) -> StyleBlueprint:
        self._store[blueprint.id] = blueprint
        return blueprint

    def get(self, blueprint_id: str) -> StyleBlueprint | None:
        return self._store.get(blueprint_id)


_mock_store_instance = _MockStore()


def _override_agent():
    return _MockAgent()


def _override_store():
    return _mock_store_instance


# ------------------------------------------------------------------ #
# Tests                                                                #
# ------------------------------------------------------------------ #

def test_create_style_blueprint():
    app.dependency_overrides[get_style_blueprint_agent] = _override_agent
    try:
        response = client.post(
            "/api/v1/blueprints/style",
            json={
                "author_id": "openalex:A999",
                "author_name": "Jane Researcher",
                "papers": SAMPLE_PAPERS,
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["author_name"] == "Jane Researcher"
        assert data["author_id"] == "openalex:A999"
        assert "blueprint_id" in data
        assert isinstance(data["section_patterns"], list)
        assert data["tone"] != ""
        assert isinstance(data["keywords"], list)
        assert len(data["reference_papers"]) == 2
    finally:
        app.dependency_overrides.pop(get_style_blueprint_agent, None)


def test_create_style_blueprint_missing_papers():
    response = client.post(
        "/api/v1/blueprints/style",
        json={"author_name": "Jane Researcher", "papers": []},
    )
    assert response.status_code == 422


def test_get_style_blueprint():
    app.dependency_overrides[get_blueprint_store] = _override_store
    try:
        response = client.get(f"/api/v1/blueprints/style/{SAMPLE_BLUEPRINT.id}")
        assert response.status_code == 200
        data = response.json()
        assert data["blueprint_id"] == SAMPLE_BLUEPRINT.id
        assert data["author_name"] == "Jane Researcher"
        assert "openalex:W001" in data["paper_ids"]
        assert data["reference_papers"][0]["title"] == "Attention Is All You Need"
    finally:
        app.dependency_overrides.pop(get_blueprint_store, None)


def test_get_style_blueprint_not_found():
    app.dependency_overrides[get_blueprint_store] = _override_store
    try:
        response = client.get("/api/v1/blueprints/style/does-not-exist")
        assert response.status_code == 404
    finally:
        app.dependency_overrides.pop(get_blueprint_store, None)


def test_blueprint_store_crud():
    store = BlueprintStore()
    bp = StyleBlueprint(
        id="",
        author_id="s2:111",
        author_name="Test Author",
        paper_ids=["s2:P1"],
        section_patterns=["Intro → Method → Results"],
        tone="Formal",
        contribution_framing="Numbered list",
        citation_style_notes="APA, heavy citations",
        sample_phrases=["We show..."],
        keywords=["test"],
        reference_papers=[ReferencePaper(paper_id="s2:P1", title="Test Paper")],
    )
    created = store.create(bp)
    assert created.id != ""

    retrieved = store.get(created.id)
    assert retrieved is not None
    assert retrieved.author_name == "Test Author"

    assert store.delete(created.id) is True
    assert store.get(created.id) is None
    assert store.delete(created.id) is False


def test_style_blueprint_agent_heuristic():
    """Agent works offline (FakeLLM) and produces a valid blueprint."""
    from app.agents.base import AgentContext
    from app.agents.style_blueprint_agent import StyleBlueprintAgent
    from app.agents.llm import FakeLLM

    store = BlueprintStore()
    agent = StyleBlueprintAgent(llm=FakeLLM(), store=store)
    context = AgentContext(
        query="Jane Researcher",
        data={
            "author_id": "openalex:A001",
            "author_name": "Jane Researcher",
            "papers": SAMPLE_PAPERS,
        },
    )
    result = agent.run(context)
    bp = result.output["blueprint"]
    assert bp["author_name"] == "Jane Researcher"
    assert isinstance(bp["section_patterns"], list) and len(bp["section_patterns"]) > 0
    assert isinstance(bp["keywords"], list)
    assert bp["tone"] != ""

    # Blueprint persisted in store
    stored = store.get(result.output["blueprint_id"])
    assert stored is not None
    assert stored.author_id == "openalex:A001"
    assert len(bp["reference_papers"]) == 2


def test_style_blueprint_agent_no_papers():
    from app.agents.base import AgentContext
    from app.agents.style_blueprint_agent import StyleBlueprintAgent
    from app.agents.llm import FakeLLM

    agent = StyleBlueprintAgent(llm=FakeLLM())
    context = AgentContext(query="Jane", data={"author_name": "Jane", "papers": []})
    with pytest.raises(ValueError, match="At least one paper"):
        agent.run(context)
