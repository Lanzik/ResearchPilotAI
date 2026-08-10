from fastapi.testclient import TestClient

from app.main import create_app
from app.services.paper_rag import build_paper_context
from app.services.collection_sections import (
    apply_selected_section_keys,
    extract_sections_for_paper,
    prepare_paper_without_pdf,
)
from app.services.pdf_sections import ExtractedSections, SectionItem

app = create_app()
client = TestClient(app)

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


def test_create_collection():
    response = client.post("/api/v1/collections", json={"papers": [SAMPLE_PAPER]})
    assert response.status_code == 200
    data = response.json()
    assert data["paper_count"] == 1
    assert data["collection_id"]


def test_get_collection_metadata():
    create = client.post("/api/v1/collections", json={"papers": [SAMPLE_PAPER]})
    collection_id = create.json()["collection_id"]

    response = client.get(f"/api/v1/collections/{collection_id}/metadata")
    assert response.status_code == 200
    data = response.json()
    assert data["collection_id"] == collection_id
    assert len(data["records"]) == 1
    assert data["records"][0]["title"] == "Sample Paper"
    assert data["records"][0]["year"] == "2023"
    assert data["records"][0]["citation_count"] == 10


def test_synthesize_collection():
    create = client.post("/api/v1/collections", json={"papers": [SAMPLE_PAPER]})
    collection_id = create.json()["collection_id"]

    response = client.post(
        f"/api/v1/collections/{collection_id}/synthesize",
        json={"focus": "methods", "stream": False},
    )
    assert response.status_code == 200
    data = response.json()
    assert "Sample Paper" in data["synthesis"] or "1 selected" in data["synthesis"]


def test_chat_with_collection():
    create = client.post("/api/v1/collections", json={"papers": [SAMPLE_PAPER]})
    collection_id = create.json()["collection_id"]

    response = client.post(
        f"/api/v1/collections/{collection_id}/chat",
        json={"message": "What is this paper about?", "stream": False},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["reply"]


def test_collection_stream_chat():
    create = client.post("/api/v1/collections", json={"papers": [SAMPLE_PAPER]})
    collection_id = create.json()["collection_id"]

    with client.stream(
        "POST",
        f"/api/v1/collections/{collection_id}/chat/stream",
        json={"message": "Summarize these papers"},
    ) as response:
        assert response.status_code == 200
        body = response.read().decode()

    assert '"type": "chunk"' in body or '"type": "done"' in body


def test_collection_not_found():
    response = client.get("/api/v1/collections/missing-id/metadata")
    assert response.status_code == 404


def test_prepare_paper_without_pdf_uses_abstract():
    paper = {**SAMPLE_PAPER, "pdf_url": None}
    updated = prepare_paper_without_pdf(paper)
    assert updated["sections_status"] == "no_pdf"
    assert updated["selected_section_keys"] == ["abstract"]
    assert updated["section_items"][0]["body"] == SAMPLE_PAPER["abstract"]


def test_build_paper_context_uses_selected_sections_only():
    paper = {
        "id": "p1",
        "title": "T",
        "authors": ["A"],
        "abstract": "API abstract should not appear",
        "section_items": [
            {"key": "abstract", "heading": "Abstract", "body": "Selected abstract body"},
            {"key": "methods", "heading": "Methods", "body": "Method details"},
            {"key": "conclusion", "heading": "Conclusion", "body": "Selected conclusion body"},
        ],
        "selected_section_keys": ["abstract", "conclusion"],
    }
    ctx = build_paper_context([paper])
    assert "Selected abstract body" in ctx
    assert "Selected conclusion body" in ctx
    assert "Method details" not in ctx
    assert "API abstract should not appear" not in ctx


def test_build_paper_context_falls_back_to_abstract():
    paper = {
        "id": "p1",
        "title": "T",
        "authors": ["A"],
        "abstract": "Fallback abstract",
    }
    ctx = build_paper_context([paper])
    assert "Fallback abstract" in ctx


def test_apply_selected_section_keys_rejects_unknown():
    paper = {
        "section_items": [{"key": "abstract", "heading": "Abstract", "body": "A"}],
        "selected_section_keys": ["abstract"],
    }
    try:
        apply_selected_section_keys(paper, ["abstract", "missing"])
        assert False, "expected ValueError"
    except ValueError as exc:
        assert "missing" in str(exc)


def test_extract_sections_endpoint_defaults(monkeypatch):
    def fake_extract(**kwargs):
        return ExtractedSections(
            title=kwargs.get("title") or "",
            paper_id=kwargs.get("paper_id") or "",
            pdf_url=kwargs.get("pdf_url"),
            source_abstract=kwargs.get("source_abstract") or "",
            section_items=[
                SectionItem(key="abstract", heading="Abstract", body="Abs body"),
                SectionItem(key="introduction", heading="Introduction", body="Intro"),
                SectionItem(key="conclusion", heading="Conclusion", body="Conc body"),
            ],
            ok=True,
        )

    monkeypatch.setattr(
        "app.services.collection_sections.extract_paper_sections",
        fake_extract,
    )

    create = client.post("/api/v1/collections", json={"papers": [SAMPLE_PAPER]})
    collection_id = create.json()["collection_id"]

    response = client.post(f"/api/v1/collections/{collection_id}/extract-sections")
    assert response.status_code == 200
    data = response.json()
    paper = data["papers"][0]
    assert paper["sections_status"] == "ready"
    assert paper["selected_section_keys"] == ["abstract", "conclusion"]
    assert len(paper["section_items"]) == 3
    assert data["statuses"][0]["section_count"] == 3


def test_patch_sections_endpoint(monkeypatch):
    def fake_extract(**kwargs):
        return ExtractedSections(
            title="Sample Paper",
            paper_id="arxiv:2301.12345",
            pdf_url=SAMPLE_PAPER["pdf_url"],
            section_items=[
                SectionItem(key="abstract", heading="Abstract", body="Abs"),
                SectionItem(key="methods", heading="Methods", body="Meth"),
                SectionItem(key="conclusion", heading="Conclusion", body="Conc"),
            ],
            ok=True,
        )

    monkeypatch.setattr(
        "app.services.collection_sections.extract_paper_sections",
        fake_extract,
    )

    create = client.post("/api/v1/collections", json={"papers": [SAMPLE_PAPER]})
    collection_id = create.json()["collection_id"]
    client.post(f"/api/v1/collections/{collection_id}/extract-sections")

    response = client.patch(
        f"/api/v1/collections/{collection_id}/sections",
        json={
            "paper_id": "arxiv:2301.12345",
            "selected_section_keys": ["methods", "conclusion"],
        },
    )
    assert response.status_code == 200
    paper = response.json()["paper"]
    assert paper["selected_section_keys"] == ["methods", "conclusion"]

    detail = client.get(f"/api/v1/collections/{collection_id}")
    assert detail.json()["papers"][0]["selected_section_keys"] == ["methods", "conclusion"]


def test_extract_paper_without_pdf_via_helper():
    paper = {**SAMPLE_PAPER, "pdf_url": None}
    updated = extract_sections_for_paper(paper)
    assert updated["sections_status"] == "no_pdf"
    assert "abstract" in updated["selected_section_keys"]
