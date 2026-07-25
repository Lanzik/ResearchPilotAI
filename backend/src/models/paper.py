from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from enum import Enum


class PaperSource(str, Enum):
    ARXIV = "arxiv"
    SEMANTIC_SCHOLAR = "semantic_scholar"


@dataclass
class PaperMetadata:
    """Metadata about a research paper."""
    paper_id: str
    title: str
    authors: list[str]
    published: datetime
    abstract: str
    url: str
    source: PaperSource
    categories: list[str] = field(default_factory=list)
    citations_count: Optional[int] = None
    influence_score: Optional[float] = None
    rank_score: Optional[float] = None  # Set after ranking


@dataclass
class PaperContent:
    """Parsed content of a paper."""
    paper_id: str
    title: str
    raw_text: str
    sections: list['Section'] = field(default_factory=list)
    pdf_path: Optional[str] = None
    parsed_at: datetime = field(default_factory=datetime.now)


@dataclass
class Section:
    """A section within a paper."""
    section_id: str
    paper_id: str
    title: str
    level: int  # 0 for top-level, 1 for subsections, etc.
    content: str
    parent_section_id: Optional[str] = None
    subsections: list['Section'] = field(default_factory=list)
    tags: dict[str, list[str]] = field(default_factory=dict)  # e.g., {"concepts": [...], "methods": [...]}


@dataclass
class RetrievalResult:
    """Result from a retrieval operation."""
    paper_metadata: PaperMetadata
    content: Optional[PaperContent] = None
    retrieval_method: str = ""  # "semantic", "bm25", "metadata"
    score: float = 0.0
    evidence_sections: list[Section] = field(default_factory=list)
