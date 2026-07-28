from app.models.paper import Paper, PaperSource
from app.services.sources.elicit import ElicitSource


def test_elicit_returns_demo_data_without_api_key():
    service = ElicitSource(api_key=None)
    papers = service.search(query="machine learning", max_results=2)

    assert len(papers) == 2
    for paper in papers:
        assert isinstance(paper, Paper)
        assert paper.source == PaperSource.ELICIT
        assert paper.title.startswith("Elicit demo result")
        assert paper.metadata.get("sample_size") is not None
