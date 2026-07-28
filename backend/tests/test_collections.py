from fastapi.testclient import TestClient

from app.main import create_app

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
