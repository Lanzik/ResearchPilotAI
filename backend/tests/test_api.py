from fastapi.testclient import TestClient

from app.api.v1.endpoints.agents import (
    get_iterative_research_agent,
    get_research_agent,
    get_synthesis_agent,
)
from app.api.v1.endpoints.discovery import (
    get_arxiv_source,
    get_discovery_service,
    get_pdf_service,
    get_ranker,
)
from app.api.v1.endpoints.vector import get_vector_index_service
from app.main import create_app
from app.services.paper_discovery import PaperDiscoveryService
from app.services.sources.arxiv import ArxivSource
from app.services.sources.base import BasePaperSource
from app.models.paper import Paper, PaperSource
from app.services.vector_index import VectorIndexService


class _FakeSource(BasePaperSource):
    name = "fake"

    def search(self, query: str, max_results: int = 10) -> list[Paper]:
        return [
            Paper(
                source=PaperSource.ARXIV,
                external_id="123",
                title=f"Result for {query}",
                abstract="Abstract",
                authors=["Author"],
                pdf_url="https://example.com/pdf.pdf",
                url="https://example.com/paper",
            )
        ]


app = create_app()
app.dependency_overrides[get_discovery_service] = lambda: PaperDiscoveryService(
    sources=[_FakeSource()]
)
client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_list_sources():
    response = client.get("/api/v1/discovery/sources")
    assert response.status_code == 200
    data = response.json()
    names = {s["name"] for s in data["sources"]}
    assert "arxiv" in names
    assert "openalex" in names
    assert "semantic_scholar" in names


def test_search_papers_with_selected_sources():
    from app.api.v1.endpoints import discovery as discovery_module

    class _FakeArxivSource(BasePaperSource):
        name = "arxiv"

        def search(self, query: str, max_results: int = 10) -> list[Paper]:
            return [
                Paper(
                    source=PaperSource.ARXIV,
                    external_id="123",
                    title=f"ArXiv result for {query}",
                    abstract="Abstract",
                    authors=["Author"],
                )
            ]

    original_map = discovery_module._SOURCE_MAP
    discovery_module._SOURCE_MAP = {"arxiv": _FakeArxivSource}
    try:
        response = client.post(
            "/api/v1/discovery/search",
            json={"query": "machine learning", "max_results": 5, "sources": ["arxiv"]},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["query"] == "machine learning"
        assert data["total"] == 1
        assert data["papers"][0]["source"] == "arxiv"
    finally:
        discovery_module._SOURCE_MAP = original_map


def test_search_papers():
    response = client.post(
        "/api/v1/discovery/search",
        json={"query": "machine learning", "max_results": 5},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["query"] == "machine learning"
    assert data["total"] == 1
    assert data["papers"][0]["title"] == "Result for machine learning"


def test_fetch_arxiv_content():
    mock_arxiv = ArxivSource()
    mock_arxiv.fetch_pdf_text = lambda arxiv_id: {  # type: ignore[method-assign]
        "paper": Paper(
            source=PaperSource.ARXIV,
            external_id="2501.00001",
            title="Sample Paper",
            abstract="Abstract",
            authors=["Author"],
            pdf_url="https://arxiv.org/pdf/2501.00001.pdf",
            url="https://arxiv.org/abs/2501.00001",
        ),
        "text": "Extracted text from PDF",
    }
    app.dependency_overrides[get_arxiv_source] = lambda: mock_arxiv

    response = client.get("/api/v1/discovery/arxiv/2501.00001/content")
    assert response.status_code == 200
    data = response.json()
    assert data["paper"]["title"] == "Sample Paper"
    assert data["text"] == "Extracted text from PDF"
    assert data["word_count"] == 4

    app.dependency_overrides.pop(get_arxiv_source, None)


def test_agent_status():
    response = client.get("/api/v1/agents/status")
    assert response.status_code == 200
    data = response.json()
    assert "llm_enabled" in data
    assert "available_agents" in data


def test_run_research_agent():
    class _MockResearchAgent:
        name = "research_agent"

        def run(self, context):
            from app.agents.base import AgentResult

            return AgentResult(
                agent_name=self.name,
                output={"total_papers": 3, "summary": "Test summary"},
            )

    app.dependency_overrides[get_research_agent] = _MockResearchAgent

    response = client.post(
        "/api/v1/agents/research",
        json={"query": "machine learning", "max_results": 5},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["query"] == "machine learning"
    assert data["final_output"]["total_papers"] == 3

    app.dependency_overrides.pop(get_research_agent, None)


def test_run_synthesis_agent():
    class _MockResearchAgent:
        name = "research_agent"

        def run(self, context):
            from app.agents.base import AgentResult

            return AgentResult(
                agent_name=self.name,
                output={"total_papers": 2, "papers": []},
            )

    class _MockSynthesisAgent:
        name = "synthesis_agent"

        def run(self, context):
            from app.agents.base import AgentResult

            return AgentResult(
                agent_name=self.name,
                output={"total_papers": 2, "synthesis": "Test synthesis"},
            )

    app.dependency_overrides[get_research_agent] = _MockResearchAgent
    app.dependency_overrides[get_synthesis_agent] = _MockSynthesisAgent

    response = client.post(
        "/api/v1/agents/synthesize",
        json={"query": "machine learning", "max_results": 5},
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data["steps"]) == 2
    assert data["final_output"]["synthesis"] == "Test synthesis"

    app.dependency_overrides.pop(get_research_agent, None)
    app.dependency_overrides.pop(get_synthesis_agent, None)


def test_run_iterative_research_agent():
    class _MockIterativeAgent:
        name = "iterative_research_agent"

        def run(self, context):
            from app.agents.base import AgentResult

            return AgentResult(
                agent_name=self.name,
                output={
                    "query": context.query,
                    "planned_queries": ["ml methods", "ml survey"],
                    "total_papers": 4,
                    "search_log": [
                        {"round": 1, "query": "ml methods", "papers_found": 2}
                    ],
                    "follow_up_queries": ["survey", "applications"],
                    "papers": [],
                    "synthesis": "Iterative synthesis",
                },
            )

    app.dependency_overrides[get_iterative_research_agent] = _MockIterativeAgent

    response = client.post(
        "/api/v1/agents/research/iterative",
        json={"query": "machine learning", "max_rounds": 2, "follow_up_queries": 2},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["query"] == "machine learning"
    assert data["total_papers"] == 4
    assert data["synthesis"] == "Iterative synthesis"
    assert data["follow_up_queries"] == ["survey", "applications"]
    assert data["planned_queries"] == ["ml methods", "ml survey"]

    app.dependency_overrides.pop(get_iterative_research_agent, None)


def test_rank_papers():
    class _MockRanker:
        def rank(self, query, papers):
            for i, paper in enumerate(papers):
                paper.metadata["relevance_score"] = 1.0 - i * 0.1
            return papers

    app.dependency_overrides[get_ranker] = _MockRanker

    response = client.post(
        "/api/v1/discovery/rank",
        json={
            "query": "machine learning",
            "papers": [
                {"title": "Paper A", "abstract": "Abstract A"},
                {"title": "Paper B", "abstract": "Abstract B"},
            ],
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["query"] == "machine learning"
    assert len(data["papers"]) == 2
    assert data["papers"][0]["relevance_score"] == 1.0
    assert data["papers"][1]["relevance_score"] == 0.9

    app.dependency_overrides.pop(get_ranker, None)


def test_parse_pdf():
    class _MockPdfService:
        def parse(self, url):
            return {
                "url": url,
                "text": "Parsed PDF text",
                "word_count": 3,
                "page_count": 2,
                "metadata": {"Creator": "Test"},
            }

    app.dependency_overrides[get_pdf_service] = _MockPdfService

    response = client.post(
        "/api/v1/discovery/pdf/parse",
        json={"url": "https://example.com/paper.pdf"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["url"] == "https://example.com/paper.pdf"
    assert data["text"] == "Parsed PDF text"
    assert data["word_count"] == 3
    assert data["page_count"] == 2
    assert data["metadata"] == {"Creator": "Test"}

    app.dependency_overrides.pop(get_pdf_service, None)


class _FakeVectorEmbeddingFunction:
    def __init__(self, dimensions: int = 4):
        self.dimensions = dimensions

    def __call__(self, input: list[str]) -> list[list[float]]:
        return self.embed_documents(input)

    def embed_documents(self, input: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in input]

    def embed_query(self, input: str | list[str]) -> list[float] | list[list[float]]:
        texts = [input] if isinstance(input, str) else input
        return [self._embed(text) for text in texts]

    def _embed(self, text: str) -> list[float]:
        base = [0.0] * self.dimensions
        for i, char in enumerate(text[: self.dimensions]):
            base[i] = (ord(char) % 255) / 255.0
        return base

    def name(self) -> str:
        return "fake_vector_embedding_function"

    @property
    def is_legacy(self) -> bool:
        return False


def _make_vector_service(tmp_path):
    from pathlib import Path
    import tempfile
    import uuid

    chroma_dir = Path(tempfile.gettempdir()) / f"researchpilot_test_chroma_{uuid.uuid4().hex}"
    return VectorIndexService(
        chroma_dir=chroma_dir,
        collection_name="api_test_papers",
        embedding_function=_FakeVectorEmbeddingFunction(dimensions=4),
    )


def test_vector_index_and_search():
    import tempfile
    from pathlib import Path

    chroma_dir = Path(tempfile.mkdtemp()) / "chroma"
    service = VectorIndexService(
        chroma_dir=chroma_dir,
        collection_name="api_test_papers",
        embedding_function=_FakeVectorEmbeddingFunction(dimensions=4),
    )
    app.dependency_overrides[get_vector_index_service] = lambda: service

    response = client.post(
        "/api/v1/vector/index",
        json={
            "paper": {
                "source": "arxiv",
                "external_id": "1234",
                "title": "Neural Networks for Cats",
                "abstract": "We study cats using neural networks. Cats are interesting animals.",
                "text": "",
            }
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["paper_id"] == "arxiv:1234"
    assert data["chunks_indexed"] > 0

    response = client.post(
        "/api/v1/vector/search",
        json={"query": "cats and neural networks", "top_k": 3},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["query"] == "cats and neural networks"
    assert len(data["results"]) > 0
    assert any("cat" in r["text"].lower() for r in data["results"])

    app.dependency_overrides.pop(get_vector_index_service, None)


def test_vector_stats():
    import tempfile
    from pathlib import Path

    chroma_dir = Path(tempfile.mkdtemp()) / "chroma"
    service = VectorIndexService(
        chroma_dir=chroma_dir,
        collection_name="api_test_papers",
        embedding_function=_FakeVectorEmbeddingFunction(dimensions=4),
    )
    app.dependency_overrides[get_vector_index_service] = lambda: service

    response = client.get("/api/v1/vector/stats")
    assert response.status_code == 200
    data = response.json()
    assert "indexed_chunks" in data

    app.dependency_overrides.pop(get_vector_index_service, None)
