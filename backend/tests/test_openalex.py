from unittest.mock import Mock, patch

from app.models.paper import Paper, PaperSource
from app.services.sources.openalex import OpenAlexSource


def test_openalex_search():
    mock_data = {
        "results": [
            {
                "id": "https://openalex.org/W1234567890",
                "display_name": "Retrieval Augmented Generation for Science",
                "abstract_inverted_index": {
                    "Retrieval": [0],
                    "augmented": [1],
                    "generation": [2],
                    "helps": [3],
                    "scientists": [4],
                },
                "authorships": [
                    {"author": {"display_name": "Alice Researcher"}},
                    {"author": {"display_name": "Bob Scientist"}},
                ],
                "concepts": [{"display_name": "Computer Science"}],
                "publication_date": "2024-06-01",
                "publication_year": 2024,
                "open_access": {"oa_url": "https://example.com/pdf.pdf"},
                "primary_location": {"landing_page_url": "https://example.com/paper"},
                "cited_by_count": 99,
                "type": "article",
            }
        ]
    }

    with patch("httpx.Client.get") as mock_get:
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.headers = {}
        mock_response.json.return_value = mock_data
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response

        service = OpenAlexSource(api_key="", mailto="")
        papers = service.search(query="retrieval augmented generation", max_results=1)

    assert len(papers) == 1
    paper = papers[0]
    assert isinstance(paper, Paper)
    assert paper.source == PaperSource.OPENALEX
    assert paper.external_id == "W1234567890"
    assert paper.title == "Retrieval Augmented Generation for Science"
    assert paper.abstract == "Retrieval augmented generation helps scientists"
    assert paper.authors == ["Alice Researcher", "Bob Scientist"]
    assert paper.categories == ["Computer Science"]
    assert paper.pdf_url == "https://example.com/pdf.pdf"
    assert paper.url == "https://example.com/paper"
    assert paper.metadata["cited_by_count"] == 99
    assert paper.metadata["year"] == 2024


def test_openalex_pdf_from_best_oa_location():
    item = {
        "id": "https://openalex.org/W1",
        "display_name": "OA via location",
        "authorships": [],
        "concepts": [],
        "open_access": {},
        "best_oa_location": {"pdf_url": "https://cdn.example.com/paper.pdf"},
        "primary_location": {},
        "ids": {},
    }
    paper = OpenAlexSource(api_key="", mailto="")._to_paper(item)
    assert paper.pdf_url == "https://cdn.example.com/paper.pdf"


def test_openalex_reconstruct_abstract_empty():
    assert OpenAlexSource._reconstruct_abstract(None) == ""
    assert OpenAlexSource._reconstruct_abstract({}) == ""
