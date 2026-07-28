from app.main import create_app
from fastapi.testclient import TestClient


client = TestClient(create_app())


def test_convert_to_doctags():
    response = client.post(
        "/api/v1/discovery/doctags",
        json={
            "papers": [
                {
                    "title": "Machine Learning Survey",
                    "authors": ["Alice"],
                    "abstract": "A survey.",
                    "source": "arxiv",
                    "external_id": "1234",
                    "categories": ["cs.LG", "cs.AI"],
                    "url": "https://arxiv.org/abs/1234",
                    "pdf_url": "https://arxiv.org/pdf/1234.pdf",
                    "metadata": {"relevance_score": 0.9},
                }
            ]
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data["papers"]) == 1
    paper = data["papers"][0]
    assert paper["doctags_version"] == "1.0"
    assert paper["document_type"] == "research_paper"
    assert paper["title"] == "Machine Learning Survey"
    assert paper["source"] == "arxiv"
    assert paper["external_id"] == "1234"
    assert "arxiv" in paper["tags"]
    assert "cs.lg" in paper["tags"]
    assert paper["metadata"]["relevance_score"] == 0.9


def test_convert_to_doctags_missing_categories():
    response = client.post(
        "/api/v1/discovery/doctags",
        json={
            "papers": [
                {
                    "title": "Paper",
                    "source": "openalex",
                    "external_id": "W123",
                }
            ]
        },
    )
    assert response.status_code == 200
    data = response.json()
    paper = data["papers"][0]
    assert paper["tags"] == ["openalex"]
