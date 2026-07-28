from unittest.mock import Mock, patch

import pytest

from app.services.pdf import PdfService


def _mock_stream_response(content: bytes):
    response = Mock()
    response.headers = {"content-type": "application/pdf"}
    response.iter_bytes.return_value = [content]
    response.raise_for_status.return_value = None
    response.__enter__ = Mock(return_value=response)
    response.__exit__ = Mock(return_value=False)
    return response


def _mock_reader(text: str = "Extracted PDF text"):
    page = Mock()
    page.extract_text.return_value = text
    reader = Mock()
    reader.pages = [page]
    reader.metadata = {"Creator": "Test"}
    return reader


def test_pdf_service_parse():
    fake_pdf = b"fake-pdf-content"

    with (
        patch("httpx.Client.stream") as mock_stream,
        patch("app.services.pdf.PdfReader", return_value=_mock_reader()) as mock_reader,
    ):
        mock_stream.return_value = _mock_stream_response(fake_pdf)

        service = PdfService()
        result = service.parse("https://example.com/paper.pdf")

    assert result["url"] == "https://example.com/paper.pdf"
    assert result["text"] == "Extracted PDF text"
    assert result["word_count"] == 3
    assert result["page_count"] == 1
    assert result["metadata"] == {"Creator": "Test"}
    mock_reader.assert_called_once()


def test_pdf_service_rejects_invalid_url_scheme():
    service = PdfService()
    with pytest.raises(ValueError, match="URL scheme not allowed"):
        service.parse("ftp://example.com/paper.pdf")


def test_pdf_service_rejects_missing_host():
    service = PdfService()
    with pytest.raises(ValueError, match="Invalid URL"):
        service.parse("http:///paper.pdf")
