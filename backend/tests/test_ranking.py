from unittest.mock import Mock

import numpy as np

from app.models.paper import Paper, PaperSource
from app.services.paper_discovery import PaperDiscoveryService
from app.services.ranking import RelevanceRanker
from app.services.sources.base import BasePaperSource


class _FakeSource(BasePaperSource):
    name = "fake"

    def __init__(self, papers: list[Paper]):
        self._papers = papers

    def search(self, query: str, max_results: int = 10) -> list[Paper]:
        return self._papers


def _make_paper(title: str, abstract: str = "") -> Paper:
    return Paper(
        source=PaperSource.ARXIV,
        external_id="123",
        title=title,
        abstract=abstract,
        authors=["Author"],
    )


def test_keyword_ranker_orders_by_overlap():
    ranker = RelevanceRanker()
    papers = [
        _make_paper("Neural Networks for Cats", "Dogs are not covered."),
        _make_paper("Deep Learning for Cats", "A survey of cat classification."),
    ]
    ranked = ranker.rank("cat classification", papers)

    assert ranked[0].title == "Deep Learning for Cats"
    assert ranked[0].metadata["relevance_score"] > ranked[1].metadata["relevance_score"]


def test_embedding_ranker_with_mock_embeddings():
    mock_embeddings = Mock()
    # Query embedding
    mock_embeddings.embed_query.return_value = [1.0, 0.0, 0.0]
    # Paper embeddings: first very similar, second orthogonal
    mock_embeddings.embed_documents.return_value = [
        [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0],
    ]

    ranker = RelevanceRanker()
    ranker.embeddings = mock_embeddings

    papers = [
        _make_paper("Relevant Paper", "About the query topic."),
        _make_paper("Unrelated Paper", "Something else entirely."),
    ]
    ranked = ranker.rank("query topic", papers)

    assert ranked[0].title == "Relevant Paper"
    assert ranked[0].metadata["relevance_score"] > ranked[1].metadata["relevance_score"]
    mock_embeddings.embed_query.assert_called_once()
    mock_embeddings.embed_documents.assert_called_once()


def test_ranker_empty_papers():
    ranker = RelevanceRanker()
    assert ranker.rank("query", []) == []


def test_discovery_service_with_ranker():
    papers = [
        _make_paper("Cat Classification with Deep Learning", "Survey of cat models."),
        _make_paper("Dog Behavior Analysis", "Study of dog behavior."),
    ]
    ranker = RelevanceRanker()
    service = PaperDiscoveryService(sources=[_FakeSource(papers)], ranker=ranker)
    ranked = service.search(query="cat classification", max_results=5)

    assert ranked[0].title == "Cat Classification with Deep Learning"
    assert "relevance_score" in ranked[0].metadata
