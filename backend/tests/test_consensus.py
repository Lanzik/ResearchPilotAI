from app.models.paper import Paper, PaperSource
from app.services.sources.consensus import ConsensusSource


def test_consensus_returns_demo_data_without_api_key():
    service = ConsensusSource(api_key=None)
    papers = service.search(query="climate change", max_results=2)

    assert len(papers) == 2
    for paper in papers:
        assert isinstance(paper, Paper)
        assert paper.source == PaperSource.CONSENSUS
        assert paper.title.startswith("Consensus demo result")
        assert paper.metadata.get("consensus_meter") is not None
