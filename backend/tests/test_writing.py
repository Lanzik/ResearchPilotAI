from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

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
