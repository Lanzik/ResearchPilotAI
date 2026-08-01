from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from app.agents.writing_agent import select_relevant_references
from app.api.v1.endpoints.writing import (
    get_draft_store,
    get_paper_blueprint_store,
    get_writing_agent,
)
from app.main import create_app
from app.services.blueprint_store import PaperBlueprint, ReferencePaper, SectionBrief
from app.services.draft_store import DraftStore

app = create_app()
client = TestClient(app)

PAPER_BLUEPRINT_ID = str(uuid.uuid4())

SAMPLE_PAPER_BLUEPRINT = PaperBlueprint(
    id=PAPER_BLUEPRINT_ID,
    style_blueprint_id="style-123",
    author_name="Jane Researcher",
    topic="Efficient attention for long documents",
    claims=["Linear time complexity", "Improved long-context accuracy"],
    target_venue="NeurIPS",
    sections=[
        SectionBrief(name="Abstract", brief="Summarise the paper.", word_target=200),
        SectionBrief(name="Introduction", brief="State the problem and gap.", word_target=600),
        SectionBrief(name="Method", brief="Describe the proposed architecture.", word_target=800),
    ],
    reference_papers=[
        ReferencePaper(
            paper_id="openalex:W001",
            title="Attention Is All You Need",
            authors=["Jane Researcher"],
            year=2017,
            url="https://example.com/attention",
        )
    ],
)


class _MockPaperBlueprintStore:
    def get(self, blueprint_id: str):
        if blueprint_id == PAPER_BLUEPRINT_ID:
            return SAMPLE_PAPER_BLUEPRINT
        return None


class _MockWritingAgent:
    def draft_section_stream(self, context):
        yield "First sentence with citation [1]. "
        yield "Second sentence."

    def revise_section_stream(self, context):
        yield "Revised paragraph with citation [1] and "
        yield "better clarity."


def test_draft_store_save_and_versioning():
    from app.services.draft_store import SectionDraft

    store = DraftStore()
    first = store.save(
        SectionDraft(
            id="",
            paper_blueprint_id=PAPER_BLUEPRINT_ID,
            section_name="Introduction",
            content="Draft v1",
        )
    )
    second = store.save(
        SectionDraft(
            id="",
            paper_blueprint_id=PAPER_BLUEPRINT_ID,
            section_name="Introduction",
            content="Draft v2",
        )
    )
    assert first.version == 1
    assert second.version == 2
    latest = store.get_latest(PAPER_BLUEPRINT_ID, "Introduction")
    assert latest is not None
    assert latest.content == "Draft v2"


def test_stream_draft_section():
    app.dependency_overrides[get_paper_blueprint_store] = lambda: _MockPaperBlueprintStore()
    app.dependency_overrides[get_writing_agent] = lambda: _MockWritingAgent()
    app.dependency_overrides[get_draft_store] = lambda: DraftStore()
    try:
        with client.stream(
            "POST",
            "/api/v1/writing/draft/stream",
            json={"paper_blueprint_id": PAPER_BLUEPRINT_ID, "section_name": "Introduction"},
        ) as response:
            assert response.status_code == 200
            assert "text/event-stream" in response.headers.get("content-type", "")
            body = response.read().decode()
        assert '"type": "chunk"' in body
        assert '"type": "result"' in body
        assert "First sentence with citation [1]." in body
        assert "Second sentence." in body
        assert "Attention Is All You Need" in body
    finally:
        app.dependency_overrides.clear()


CORPUS_REFERENCES = [
    {
        "paper_id": "openalex:W001",
        "title": "Attention Is All You Need",
        "authors": ["Jane Researcher"],
        "year": 2017,
        "url": "https://example.com/attention",
    },
    {
        "paper_id": "openalex:W002",
        "title": "Efficient Attention Architecture for Long Documents",
        "authors": ["Jane Researcher"],
        "year": 2023,
        "url": "https://example.com/efficient",
    },
    {
        "paper_id": "openalex:W003",
        "title": "Survey of Prior Work in Document Modeling",
        "authors": ["Jane Researcher"],
        "year": 2020,
        "url": "https://example.com/survey",
    },
    {
        "paper_id": "openalex:W004",
        "title": "Benchmark Evaluation on Long-Context NLP Datasets",
        "authors": ["Jane Researcher"],
        "year": 2022,
        "url": "https://example.com/benchmark",
    },
]


def test_select_relevant_references_prefers_method_papers():
    selected = select_relevant_references(
        CORPUS_REFERENCES,
        topic="Efficient attention for long documents",
        section_name="Method",
        section_brief="Describe the proposed architecture.",
    )
    assert selected[0]["paper_id"] == "openalex:W002"


def test_select_relevant_references_prefers_surveys_for_related_work():
    selected = select_relevant_references(
        CORPUS_REFERENCES,
        topic="Efficient attention for long documents",
        section_name="Related Work",
        section_brief="Survey prior work and identify the gap.",
    )
    assert selected[0]["paper_id"] == "openalex:W003"


def test_select_relevant_references_prefers_benchmarks_for_experiments():
    selected = select_relevant_references(
        CORPUS_REFERENCES,
        topic="Efficient attention for long documents",
        section_name="Experiments",
        section_brief="Evaluate on standard benchmarks.",
    )
    assert selected[0]["paper_id"] == "openalex:W004"


def test_stream_draft_section_uses_section_relevant_references():
    paper_bp = PaperBlueprint(
        id=PAPER_BLUEPRINT_ID,
        style_blueprint_id="style-123",
        author_name="Jane Researcher",
        topic="Efficient attention for long documents",
        claims=["Linear time complexity"],
        target_venue="NeurIPS",
        sections=[
            SectionBrief(name="Method", brief="Describe the proposed architecture.", word_target=800),
        ],
        reference_papers=[
            ReferencePaper(**{**ref, "authors": ref["authors"]})
            for ref in CORPUS_REFERENCES
        ],
    )

    class _MultiRefPaperStore:
        def get(self, blueprint_id: str):
            if blueprint_id == PAPER_BLUEPRINT_ID:
                return paper_bp
            return None

    store = DraftStore()
    app.dependency_overrides[get_paper_blueprint_store] = lambda: _MultiRefPaperStore()
    app.dependency_overrides[get_writing_agent] = lambda: _MockWritingAgent()
    app.dependency_overrides[get_draft_store] = lambda: store
    try:
        with client.stream(
            "POST",
            "/api/v1/writing/draft/stream",
            json={"paper_blueprint_id": PAPER_BLUEPRINT_ID, "section_name": "Method"},
        ) as response:
            assert response.status_code == 200
            body = response.read().decode()
        assert '"selected_reference_count": 4' in body or '"selected_reference_count":4' in body.replace(" ", "")
        assert "allowed_references" in body
        latest = store.get_latest(PAPER_BLUEPRINT_ID, "Method")
        assert latest is not None
        assert latest.metadata["selected_reference_count"] == 4
        assert latest.metadata["total_reference_count"] == 4
        assert len(latest.metadata["allowed_references"]) == 4
        assert latest.references[0]["paper_id"] == "openalex:W002"
        assert latest.references[0]["citation_number"] == 1
    finally:
        app.dependency_overrides.clear()


def test_stream_draft_accepts_reference_override_when_blueprint_empty():
    empty_bp = PaperBlueprint(
        id=PAPER_BLUEPRINT_ID,
        style_blueprint_id="style-123",
        author_name="Jane Researcher",
        topic="Efficient attention for long documents",
        claims=["Linear time complexity"],
        target_venue="NeurIPS",
        sections=[
            SectionBrief(name="Introduction", brief="State the problem and gap.", word_target=600),
        ],
        reference_papers=[],
    )

    class _EmptyRefStore:
        def get(self, blueprint_id: str):
            if blueprint_id == PAPER_BLUEPRINT_ID:
                return empty_bp
            return None

    store = DraftStore()
    app.dependency_overrides[get_paper_blueprint_store] = lambda: _EmptyRefStore()
    app.dependency_overrides[get_writing_agent] = lambda: _MockWritingAgent()
    app.dependency_overrides[get_draft_store] = lambda: store
    try:
        with client.stream(
            "POST",
            "/api/v1/writing/draft/stream",
            json={
                "paper_blueprint_id": PAPER_BLUEPRINT_ID,
                "section_name": "Introduction",
                "reference_papers": [
                    {
                        "paper_id": "openalex:W999",
                        "title": "External Survey Paper",
                        "authors": ["Other Author"],
                        "year": 2024,
                        "url": "https://example.com/survey",
                    }
                ],
            },
        ) as response:
            assert response.status_code == 200
            body = response.read().decode()
        assert "External Survey Paper" in body
        latest = store.get_latest(PAPER_BLUEPRINT_ID, "Introduction")
        assert latest is not None
        assert latest.metadata["allowed_references"][0]["paper_id"] == "openalex:W999"
        assert latest.references[0]["paper_id"] == "openalex:W999"
        # Override is synced onto the blueprint for later drafts.
        assert empty_bp.reference_papers[0].paper_id == "openalex:W999"
    finally:
        app.dependency_overrides.clear()


def test_stream_draft_section_blueprint_not_found():
    app.dependency_overrides[get_paper_blueprint_store] = lambda: _MockPaperBlueprintStore()
    try:
        response = client.post(
            "/api/v1/writing/draft/stream",
            json={"paper_blueprint_id": "missing", "section_name": "Introduction"},
        )
        assert response.status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_stream_draft_section_missing_section():
    app.dependency_overrides[get_paper_blueprint_store] = lambda: _MockPaperBlueprintStore()
    app.dependency_overrides[get_writing_agent] = lambda: _MockWritingAgent()
    try:
        response = client.post(
            "/api/v1/writing/draft/stream",
            json={"paper_blueprint_id": PAPER_BLUEPRINT_ID, "section_name": "Conclusion"},
        )
        assert response.status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_revise_section():
    store = DraftStore()
    app.dependency_overrides[get_paper_blueprint_store] = lambda: _MockPaperBlueprintStore()
    app.dependency_overrides[get_writing_agent] = lambda: _MockWritingAgent()
    app.dependency_overrides[get_draft_store] = lambda: store
    try:
        response = client.post(
            "/api/v1/writing/revise",
            json={
                "paper_blueprint_id": PAPER_BLUEPRINT_ID,
                "section_name": "Introduction",
                "draft_text": "Old draft",
                "feedback": "Make it more precise.",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["section_name"] == "Introduction"
        assert data["content"] == "Revised paragraph with citation [1] and better clarity."
        assert data["version"] == 1
        assert data["citations"] == ["openalex:W001"]
        assert data["references"][0]["title"] == "Attention Is All You Need"
    finally:
        app.dependency_overrides.clear()


def test_revise_section_not_found():
    app.dependency_overrides[get_paper_blueprint_store] = lambda: _MockPaperBlueprintStore()
    app.dependency_overrides[get_writing_agent] = lambda: _MockWritingAgent()
    try:
        response = client.post(
            "/api/v1/writing/revise",
            json={
                "paper_blueprint_id": PAPER_BLUEPRINT_ID,
                "section_name": "Discussion",
                "draft_text": "Old draft",
                "feedback": "Improve it.",
            },
        )
        assert response.status_code == 404
    finally:
        app.dependency_overrides.clear()
