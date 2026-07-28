from __future__ import annotations

import logging
import re
from typing import Any

logger = logging.getLogger(__name__)


class ChunkingService:
    """Split paper text into overlapping chunks for vector indexing."""

    def __init__(self, chunk_size: int = 512, overlap: int = 64):
        self.chunk_size = chunk_size
        self.overlap = overlap

    def chunk_text(self, text: str) -> list[str]:
        """Return text chunks separated by whitespace boundaries."""
        if not text or not text.strip():
            return []

        cleaned = re.sub(r"\s+", " ", text.strip())
        words = cleaned.split(" ")

        if len(words) <= self.chunk_size:
            return [cleaned] if cleaned else []

        chunks: list[str] = []
        step = max(1, self.chunk_size - self.overlap)
        for i in range(0, len(words), step):
            chunk = words[i : i + self.chunk_size]
            chunks.append(" ".join(chunk))
            if i + self.chunk_size >= len(words):
                break

        return chunks

    def chunk_paper(self, paper: dict[str, Any]) -> list[dict[str, Any]]:
        """Return chunks with paper metadata attached."""
        text_parts = [paper.get("title", ""), paper.get("abstract", "")]
        if paper.get("text"):
            text_parts.append(paper["text"])

        full_text = "\n\n".join(part for part in text_parts if part).strip()
        chunks = self.chunk_text(full_text)

        paper_id = paper.get("id") or f"{paper.get('source')}:{paper.get('external_id')}"
        return [
            {
                "paper_id": paper_id,
                "source": paper.get("source", ""),
                "external_id": paper.get("external_id", ""),
                "title": paper.get("title", ""),
                "chunk_index": idx,
                "text": chunk,
            }
            for idx, chunk in enumerate(chunks)
        ]
