from unittest.mock import Mock, patch

from app.models.paper import PaperSource
from app.services.sources.arxiv import ArxivSource


def _mock_arxiv_result():
    result = Mock()
    result.get_short_id.return_value = "2501.00001"
    result.title = "Sample Paper"
    result.summary = "Abstract here."
    author = Mock()
    author.name = "Alice Researcher"
    result.authors = [author]
    result.categories = ["cs.CL"]
    result.published = None
    result.updated = None
    result.pdf_url = "https://arxiv.org/pdf/2501.00001.pdf"
    result.entry_id = "https://arxiv.org/abs/2501.00001"
    result.primary_category = "cs.CL"
    return result


def test_get_by_id():
    with patch("arxiv.Client.results") as mock_results:
        mock_results.return_value = [_mock_arxiv_result()]

        source = ArxivSource()
        paper = source.get_by_id("2501.00001")

    assert paper is not None
    assert paper.source == PaperSource.ARXIV
    assert paper.external_id == "2501.00001"
    assert paper.title == "Sample Paper"


def test_get_by_id_not_found():
    with patch("arxiv.Client.results") as mock_results:
        mock_results.return_value = []

        source = ArxivSource()
        paper = source.get_by_id("0000.00000")

    assert paper is None


def test_fetch_pdf_text():
    fake_pdf_bytes = b"fake-pdf-bytes"
    mock_page = Mock()
    mock_page.extract_text.return_value = "This is the extracted text from the PDF."
    mock_reader = Mock()
    mock_reader.pages = [mock_page]
    mock_reader.metadata = {}

    with (
        patch("arxiv.Client.results") as mock_results,
        patch("httpx.Client.stream") as mock_stream,
        patch("app.services.pdf.PdfReader", return_value=mock_reader) as mock_reader_cls,
    ):
        mock_results.return_value = [_mock_arxiv_result()]

        mock_response = Mock()
        mock_response.headers = {"content-type": "application/pdf"}
        mock_response.iter_bytes.return_value = [fake_pdf_bytes]
        mock_response.raise_for_status.return_value = None
        mock_response.__enter__ = Mock(return_value=mock_response)
        mock_response.__exit__ = Mock(return_value=False)
        mock_stream.return_value = mock_response

        source = ArxivSource()
        result = source.fetch_pdf_text("2501.00001")

    assert result["paper"].external_id == "2501.00001"
    assert result["text"] == "This is the extracted text from the PDF."
    mock_reader_cls.assert_called_once()
