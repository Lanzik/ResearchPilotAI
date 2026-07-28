import pytest

from app.services.chunking import ChunkingService
from app.services.vector_index import VectorIndexService


class FakeEmbeddingFunction:
    """Deterministic fake embedding function for tests."""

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
        return "fake_embedding_function"

    @property
    def is_legacy(self) -> bool:
        return False


@pytest.fixture
def vector_service(tmp_path):
    return VectorIndexService(
        chroma_dir=tmp_path / "chroma",
        collection_name="test_papers",
        embedding_function=FakeEmbeddingFunction(dimensions=4),
    )


def test_chunking_service_splits_text():
    service = ChunkingService(chunk_size=10, overlap=2)
    text = " ".join([f"word{i}" for i in range(25)])
    chunks = service.chunk_text(text)
    assert len(chunks) > 1
    assert all(len(chunk.split()) <= 10 for chunk in chunks)


def test_chunking_service_paper_chunks(vector_service):
    paper = {
        "id": "arxiv:1234",
        "source": "arxiv",
        "external_id": "1234",
        "title": "Paper title",
        "abstract": " ".join([f"abstract{i}" for i in range(1000)]),
    }
    chunks = vector_service.chunking_service.chunk_paper(paper)
    assert len(chunks) > 1
    assert chunks[0]["paper_id"] == "arxiv:1234"
    assert chunks[0]["chunk_index"] == 0


def test_index_and_search(vector_service):
    paper = {
        "id": "arxiv:1234",
        "source": "arxiv",
        "external_id": "1234",
        "title": "Neural Networks for Cats",
        "abstract": "We study cats using neural networks. Cats are interesting animals.",
    }
    result = vector_service.index_paper(paper)
    assert result["chunks_indexed"] > 0

    results = vector_service.search("cats and neural networks", top_k=3)
    assert len(results) > 0
    assert any("cat" in r["text"].lower() for r in results)


def test_delete_paper(vector_service):
    paper = {
        "id": "arxiv:5678",
        "source": "arxiv",
        "external_id": "5678",
        "title": "Delete me",
        "abstract": "This paper should be removed from the index.",
    }
    vector_service.index_paper(paper)
    assert vector_service.count() > 0

    deleted = vector_service.delete_paper("arxiv:5678")
    assert deleted > 0
    assert vector_service.count() == 0


def test_search_no_results(vector_service):
    results = vector_service.search("quantum gravity", top_k=5)
    assert results == []
