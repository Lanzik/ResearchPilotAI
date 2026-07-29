from __future__ import annotations

from fastapi.testclient import TestClient

from app.api.v1.endpoints.authors import get_author_discovery_service
from app.main import create_app
from app.services.author_discovery import AuthorDiscoveryService, AuthorPaperRecord, AuthorRecord

app = create_app()
client = TestClient(app)

SAMPLE_AUTHOR = AuthorRecord(
    author_id="openalex:A1234567",
    display_name="Jane Researcher",
    source="openalex",
    paper_count=42,
    institution="MIT",
    metadata={"cited_by_count": 1500, "openalex_id": "A1234567"},
)

SAMPLE_PAPER = AuthorPaperRecord(
    paper_id="openalex:W9876543",
    source="openalex",
    title="Attention Is All You Need",
    authors=["Jane Researcher", "Co Author"],
    year=2017,
    abstract="We propose a new architecture.",
    citation_count=50000,
    pdf_url="https://example.com/paper.pdf",
    url="https://example.com/paper",
    categories=["cs.LG", "cs.CL"],
)


class _MockAuthorDiscoveryService:
    def search_authors(self, query: str, max_results: int = 10) -> list[AuthorRecord]:
        return [SAMPLE_AUTHOR]

    def get_author_papers(self, author_id: str, max_results: int = 50) -> list[AuthorPaperRecord]:
        return [SAMPLE_PAPER]


def _mock_service() -> AuthorDiscoveryService:
    return _MockAuthorDiscoveryService()  # type: ignore[return-value]


def test_search_authors():
    app.dependency_overrides[get_author_discovery_service] = _mock_service
    try:
        response = client.get("/api/v1/authors/search", params={"q": "Jane Researcher"})
        assert response.status_code == 200
        data = response.json()
        assert data["query"] == "Jane Researcher"
        assert data["total"] == 1
        author = data["authors"][0]
        assert author["author_id"] == "openalex:A1234567"
        assert author["display_name"] == "Jane Researcher"
        assert author["source"] == "openalex"
        assert author["paper_count"] == 42
        assert author["institution"] == "MIT"
    finally:
        app.dependency_overrides.pop(get_author_discovery_service, None)


def test_search_authors_missing_query():
    response = client.get("/api/v1/authors/search")
    assert response.status_code == 422


def test_get_author_papers():
    app.dependency_overrides[get_author_discovery_service] = _mock_service
    try:
        response = client.get(
            "/api/v1/authors/openalex:A1234567/papers",
            params={"max_results": 10},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["author_id"] == "openalex:A1234567"
        assert data["total_papers"] == 1
        paper = data["papers"][0]
        assert paper["paper_id"] == "openalex:W9876543"
        assert paper["title"] == "Attention Is All You Need"
        assert paper["year"] == 2017
        assert paper["citation_count"] == 50000
        assert "Jane Researcher" in paper["authors"]
    finally:
        app.dependency_overrides.pop(get_author_discovery_service, None)


def test_get_author_papers_s2_prefix():
    class _S2MockService:
        def get_author_papers(self, author_id: str, max_results: int = 50) -> list[AuthorPaperRecord]:
            assert author_id == "s2:987654"
            return []

    app.dependency_overrides[get_author_discovery_service] = lambda: _S2MockService()
    try:
        response = client.get("/api/v1/authors/s2:987654/papers")
        assert response.status_code == 200
        assert response.json()["total_papers"] == 0
    finally:
        app.dependency_overrides.pop(get_author_discovery_service, None)


def test_author_discovery_service_search_empty(monkeypatch):
    """Service returns empty list when both sources fail."""
    import httpx

    def _mock_get(*args, **kwargs):
        raise httpx.ConnectError("offline")

    service = AuthorDiscoveryService()
    monkeypatch.setattr(httpx.Client, "get", _mock_get)

    result = service.search_authors("Nobody", max_results=5)
    assert result == []


def test_author_discovery_service_papers_empty(monkeypatch):
    """Service returns empty list when both sources fail."""
    import httpx

    def _mock_get(*args, **kwargs):
        raise httpx.ConnectError("offline")

    service = AuthorDiscoveryService()
    monkeypatch.setattr(httpx.Client, "get", _mock_get)

    result = service.get_author_papers("openalex:A999", max_results=5)
    assert result == []
