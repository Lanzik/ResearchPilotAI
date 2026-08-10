from app.models.paper import Paper, PaperSource
from app.services.paper_discovery import PaperDiscoveryService
from app.services.sources.base import BasePaperSource


class _FakeSource(BasePaperSource):
    name = "fake"

    def __init__(self, source: PaperSource = PaperSource.ARXIV):
        self._source = source

    def search(self, query: str, max_results: int = 10) -> list[Paper]:
        return [
            Paper(
                source=self._source,
                external_id="123",
                title=f"Result from {self._source.value} for {query}",
                abstract="Abstract",
                authors=["Author"],
            )
        ]

    def search_by_author(self, author_name: str, max_results: int = 25) -> list[Paper]:
        return self.search(author_name, max_results=max_results)


def test_discovery_service_searches_all_sources():
    service = PaperDiscoveryService(
        sources=[
            _FakeSource(PaperSource.ARXIV),
            _FakeSource(PaperSource.SEMANTIC_SCHOLAR),
            _FakeSource(PaperSource.OPENALEX),
        ]
    )
    papers = service.search(query="machine learning", max_results=8)

    assert isinstance(papers, list)
    assert len(papers) == 3
    for paper in papers:
        assert isinstance(paper, Paper)
        assert paper.source in PaperSource


def test_discovery_service_records_source_errors():
    class _FailingSource(BasePaperSource):
        name = "broken"

        def search(self, query: str, max_results: int = 10) -> list[Paper]:
            raise RuntimeError("rate limited")

        def search_by_author(self, author_name: str, max_results: int = 25) -> list[Paper]:
            raise RuntimeError("rate limited")

    service = PaperDiscoveryService(sources=[_FailingSource()])
    papers = service.search(query="anything", max_results=5)
    assert papers == []
    assert service.source_errors
    assert "broken" in service.source_errors[0]
    assert "rate limited" in service.source_errors[0]


def test_discovery_service_deduplicates_by_title():
    source_a = _FakeSource(PaperSource.ARXIV)
    source_a.search = lambda query, max_results: [  # type: ignore[method-assign]
        Paper(
            source=PaperSource.ARXIV,
            external_id="1",
            title="  Unique Paper Title  ",
            abstract="Abstract A",
        )
    ]
    source_b = _FakeSource(PaperSource.OPENALEX)
    source_b.search = lambda query, max_results: [  # type: ignore[method-assign]
        Paper(
            source=PaperSource.OPENALEX,
            external_id="2",
            title="unique paper title",
            abstract="Abstract B",
        )
    ]

    service = PaperDiscoveryService(sources=[source_a, source_b])
    papers = service.search(query="anything", max_results=10)

    assert len(papers) == 1
    assert papers[0].title == "  Unique Paper Title  "
