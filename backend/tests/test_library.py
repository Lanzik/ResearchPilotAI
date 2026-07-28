import pytest
from sqlalchemy import create_engine, StaticPool
from sqlalchemy.orm import sessionmaker

from app.db.base import Base, get_db
from app.main import create_app
from fastapi.testclient import TestClient


@pytest.fixture
def test_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def client(test_db):
    app = create_app()

    def override_get_db():
        try:
            yield test_db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_save_paper(client):
    response = client.post(
        "/api/v1/library/papers",
        json={
            "source": "arxiv",
            "external_id": "1234",
            "title": "Test Paper",
            "authors": ["Alice"],
            "abstract": "Abstract",
            "categories": ["cs.LG"],
            "url": "https://arxiv.org/abs/1234",
            "pdf_url": "https://arxiv.org/pdf/1234.pdf",
            "metadata": {"relevance_score": 0.9},
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["paper_id"] == "arxiv:1234"
    assert data["title"] == "Test Paper"
    assert data["authors"] == ["Alice"]
    assert data["metadata"]["relevance_score"] == 0.9


def test_list_papers(client):
    client.post(
        "/api/v1/library/papers",
        json={
            "source": "arxiv",
            "external_id": "1234",
            "title": "Test Paper",
        },
    )
    response = client.get("/api/v1/library/papers")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert len(data["papers"]) == 1


def test_search_saved_papers(client):
    client.post(
        "/api/v1/library/papers",
        json={
            "source": "arxiv",
            "external_id": "1234",
            "title": "Machine Learning Survey",
            "abstract": "A survey of ML.",
        },
    )
    response = client.get("/api/v1/library/papers/search?query=Machine%20Learning")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["papers"][0]["title"] == "Machine Learning Survey"


def test_delete_paper(client):
    save_response = client.post(
        "/api/v1/library/papers",
        json={
            "source": "arxiv",
            "external_id": "1234",
            "title": "Test Paper",
        },
    )
    record_id = save_response.json()["id"]

    response = client.delete(f"/api/v1/library/papers/{record_id}")
    assert response.status_code == 200
    assert response.json()["deleted"] is True

    list_response = client.get("/api/v1/library/papers")
    assert list_response.json()["total"] == 0


def test_save_paper_is_idempotent(client):
    paper = {
        "source": "arxiv",
        "external_id": "1234",
        "title": "Original Title",
    }
    response1 = client.post("/api/v1/library/papers", json=paper)
    assert response1.status_code == 200

    paper["title"] = "Updated Title"
    response2 = client.post("/api/v1/library/papers", json=paper)
    assert response2.status_code == 200
    assert response2.json()["title"] == "Updated Title"

    list_response = client.get("/api/v1/library/papers")
    assert list_response.json()["total"] == 1


def test_save_arxiv_paper_with_published_date(client):
    """Regression test: arXiv papers have a published ISO datetime string."""
    paper = {
        "id": "arxiv:1201.0490",
        "source": "arxiv",
        "external_id": "1201.0490",
        "title": "Scikit-learn: Machine Learning in Python",
        "abstract": "Scikit-learn is a Python module for machine learning.",
        "authors": ["Fabian Pedregosa", "Gaël Varoquaux"],
        "categories": ["cs.LG"],
        "published": "2012-01-03T00:00:00",
        "url": "https://arxiv.org/abs/1201.0490",
        "pdf_url": "https://arxiv.org/pdf/1201.0490.pdf",
        "metadata": {"primary_category": "cs.LG"},
    }
    response = client.post("/api/v1/library/papers", json=paper)
    assert response.status_code == 200
    data = response.json()
    assert data["paper_id"] == "arxiv:1201.0490"
    assert data["published"] == "2012-01-03T00:00:00"

    list_response = client.get("/api/v1/library/papers")
    assert list_response.json()["total"] == 1
