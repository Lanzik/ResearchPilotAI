from unittest.mock import Mock, patch

from app.models.paper import Paper, PaperSource
from app.services.sources.semantic_scholar import SemanticScholarSource


def test_semantic_scholar_search():
    mock_data = {
        "data": [
            {
                "paperId": "abc123",
                "title": "Retrieval Augmented Generation for Science",
                "abstract": "A survey of RAG methods.",
                "authors": [{"name": "Alice Researcher"}, {"name": "Bob Scientist"}],
                "year": 2024,
                "citationCount": 42,
                "referenceCount": 10,
                "openAccessPdf": {"url": "https://example.com/pdf.pdf"},
                "url": "https://example.com/paper",
                "fieldsOfStudy": ["Computer Science"],
            }
        ]
    }

    with patch("httpx.Client.get") as mock_get:
        mock_response = Mock()
        mock_response.json.return_value = mock_data
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response

        service = SemanticScholarSource()
        papers = service.search(query="retrieval augmented generation", max_results=1)

    assert len(papers) == 1
    paper = papers[0]
    assert isinstance(paper, Paper)
    assert paper.source == PaperSource.SEMANTIC_SCHOLAR
    assert paper.external_id == "abc123"
    assert paper.title == "Retrieval Augmented Generation for Science"
    assert paper.authors == ["Alice Researcher", "Bob Scientist"]
    assert paper.pdf_url == "https://example.com/pdf.pdf"
    assert paper.url == "https://example.com/paper"
    assert paper.metadata["citation_count"] == 42
