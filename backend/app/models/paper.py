from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any


class PaperSource(StrEnum):
    ARXIV = "arxiv"
    SEMANTIC_SCHOLAR = "semantic_scholar"
    OPENALEX = "openalex"
    ELICIT = "elicit"
    CONSENSUS = "consensus"


@dataclass
class Paper:
    """Source-agnostic research paper model."""

    source: PaperSource
    external_id: str
    title: str
    abstract: str
    authors: list[str] = field(default_factory=list)
    categories: list[str] = field(default_factory=list)
    published: datetime | None = None
    updated: datetime | None = None
    pdf_url: str | None = None
    url: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict, repr=False)

    @property
    def id(self) -> str:
        return f"{self.source.value}:{self.external_id}"
