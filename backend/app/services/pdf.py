from __future__ import annotations

import io
import logging
from typing import Any
from urllib.parse import urlparse

import httpx
from pypdf import PdfReader

logger = logging.getLogger(__name__)


class PdfService:
    """Download and parse PDFs from public URLs."""

    def __init__(
        self,
        timeout: float = 60,
        max_size_bytes: int = 50 * 1024 * 1024,
        allowed_schemes: tuple[str, ...] = ("http", "https"),
    ):
        self.timeout = timeout
        self.max_size_bytes = max_size_bytes
        self.allowed_schemes = allowed_schemes

    def parse(self, url: str) -> dict[str, Any]:
        """Download a PDF and extract text + metadata.

        Returns a dict with:
            - url: requested URL
            - text: extracted full text
            - word_count: number of words
            - page_count: number of pages
            - metadata: PDF metadata dict
        """
        self._validate_url(url)
        content = self._download(url)
        return self._extract(content, url)

    def _validate_url(self, url: str) -> None:
        parsed = urlparse(url)
        if parsed.scheme not in self.allowed_schemes:
            raise ValueError(f"URL scheme not allowed: {parsed.scheme}")
        if not parsed.netloc:
            raise ValueError("Invalid URL: missing host")

    def _download(self, url: str) -> bytes:
        with httpx.Client(timeout=self.timeout, follow_redirects=True) as client:
            with client.stream("GET", url) as response:
                response.raise_for_status()
                content_type = response.headers.get("content-type", "")
                if "application/pdf" not in content_type and "octet-stream" not in content_type:
                    logger.warning(
                        "Unexpected content-type for PDF: %s", content_type
                    )

                chunks: list[bytes] = []
                total_size = 0
                for chunk in response.iter_bytes(chunk_size=65536):
                    total_size += len(chunk)
                    if total_size > self.max_size_bytes:
                        raise ValueError(
                            f"PDF exceeds maximum size of {self.max_size_bytes} bytes"
                        )
                    chunks.append(chunk)

        return b"".join(chunks)

    def _extract(self, content: bytes, url: str) -> dict[str, Any]:
        try:
            reader = PdfReader(io.BytesIO(content))
        except Exception as exc:
            raise ValueError(f"Failed to parse PDF: {exc}") from exc

        pages = []
        for page in reader.pages:
            try:
                text = page.extract_text() or ""
            except Exception as exc:
                logger.warning("Failed to extract text from page: %s", exc)
                text = ""
            pages.append(text)

        full_text = "\n\n".join(pages).strip()

        return {
            "url": url,
            "text": full_text,
            "word_count": len(full_text.split()),
            "page_count": len(reader.pages),
            "metadata": dict(reader.metadata or {}),
        }
