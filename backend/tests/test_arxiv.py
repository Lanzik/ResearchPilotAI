from datetime import datetime
from unittest.mock import Mock, patch

from app.models.paper import Paper, PaperSource
from app.services.sources.arxiv import ArxivSource


def _mock_arxiv_result():
    result = Mock()
    result.get_short_id.return_value = "2501.00001"
    result.title = "  Retrieval Augmented Generation for Scientific Research  "
    result.summary = "  A survey of RAG methods.  "
    author = Mock()
    author.name = "Alice Researcher"
    result.authors = [author]
    result.categories = ["cs.CL", "cs.IR"]
    result.published = datetime(2025, 1, 1)
    result.updated = datetime(2025, 1, 15)
    result.pdf_url = "https://arxiv.org/pdf/2501.00001.pdf"
    result.entry_id = "https://arxiv.org/abs/2501.00001"
    result.primary_category = "cs.CL"
    return result


def test_arxiv_search():
    with patch("arxiv.Client.results") as mock_results:
        mock_results.return_value = [_mock_arxiv_result()]

        service = ArxivSource()
        papers = service.search(query="retrieval augmented generation", max_results=5)

    assert len(papers) == 1
    paper = papers[0]
    assert isinstance(paper, Paper)
    assert paper.source == PaperSource.ARXIV
    assert paper.external_id == "2501.00001"
    assert paper.title == "Retrieval Augmented Generation for Scientific Research"
    assert paper.abstract == "A survey of RAG methods."
    assert paper.authors == ["Alice Researcher"]
    assert paper.categories == ["cs.CL", "cs.IR"]
    assert paper.published is not None
    assert paper.updated is not None
    assert paper.pdf_url == "https://arxiv.org/pdf/2501.00001.pdf"
    assert paper.url == "https://arxiv.org/abs/2501.00001"
