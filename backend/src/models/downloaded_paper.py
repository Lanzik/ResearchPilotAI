from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from enum import Enum
from .paper import PaperMetadata, PaperContent, Section
# models/downloaded_paper.py
from datetime import datetime
from typing import List, Optional
# Database schema (if using SQLAlchemy)
from sqlalchemy import Column, String, Text, DateTime, JSON, List as SQLList



class DownloadStatus(str, Enum):
    """Status of paper download and processing."""
    PENDING = "pending"
    DOWNLOADING = "downloading"
    DOWNLOADED = "downloaded"
    PARSING = "parsing"
    PARSED = "parsed"
    DOCTAGS_CONVERTED = "doctags_converted"
    SAVED = "saved"
    FAILED = "failed"


class DoctagsFormat(str, Enum):
    """Supported doctags output formats."""
    MARKDOWN = "markdown"
    JSON = "json"
    XML = "xml"
    HTML = "html"


class DownloadedPaper(BaseModel):
    """Database model for downloaded papers"""
    id: str
    title: str
    authors: List[str]
    abstract: str
    content: str  # Full text from PDF
    source_url: str
    download_date: datetime
    tags: List[str]
    
    # DocTags format
    doctags_data: Dict  # Structured doctags format
    
    # Metadata
    file_path: str
    status: str  # "downloaded", "processing", "completed", "error"
    error_message: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)


class DownloadedPaperDB(Base):
    __tablename__ = "downloaded_papers"
    
    id = Column(String, primary_key=True)
    title = Column(String)
    authors = Column(JSON)  # Store as JSON
    abstract = Column(Text)
    content = Column(Text)  # Full extracted text
    source_url = Column(String)
    download_date = Column(DateTime)
    tags = Column(JSON)
    doctags_data = Column(JSON)  # Structured DocTags format
    file_path = Column(String)
    status = Column(String, default="pending")
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


@dataclass
class DoctagsElement:
    """A single doctags element."""
    tag: str  # e.g., "title", "section", "paragraph", "figure", "table", "formula"
    content: str
    level: int = 0  # For hierarchical elements like sections
    attributes: dict = field(default_factory=dict)  # Additional attributes like id, class, etc.
    children: list['DoctagsElement'] = field(default_factory=list)


@dataclass
class DoctagsDocument:
    """A document in doctags format."""
    paper_id: str
    title: str
    authors: list[str]
    published: datetime
    abstract: str
    elements: list[DoctagsElement] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
    converted_at: datetime = field(default_factory=datetime.now)
    format_version: str = "1.0"


@dataclass
class DownloadedPaper:
    """A downloaded and processed paper stored in the database."""
    paper_id: str
    title: str
    authors: list[str]
    published: datetime
    abstract: str
    url: str
    source: str
    categories: list[str] = field(default_factory=list)
    
    # Download and processing info
    status: DownloadStatus = DownloadStatus.PENDING
    pdf_path: Optional[str] = None
    downloaded_at: Optional[datetime] = None
    parsed_at: Optional[datetime] = None
    doctags_converted_at: Optional[datetime] = None
    saved_at: Optional[datetime] = None
    error_message: Optional[str] = None
    
    # Content
    raw_text: Optional[str] = None
    sections: list[Section] = field(default_factory=list)
    doctags_document: Optional[DoctagsDocument] = None
    
    # Metadata
    citations_count: Optional[int] = None
    influence_score: Optional[float] = None
    tags: list[str] = field(default_factory=list)  # User-defined tags
    notes: str = ""  # User notes
    
    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "paper_id": self.paper_id,
            "title": self.title,
            "authors": self.authors,
            "published": self.published.isoformat() if self.published else None,
            "abstract": self.abstract,
            "url": self.url,
            "source": self.source,
            "categories": self.categories,
            "status": self.status.value,
            "pdf_path": self.pdf_path,
            "downloaded_at": self.downloaded_at.isoformat() if self.downloaded_at else None,
            "parsed_at": self.parsed_at.isoformat() if self.parsed_at else None,
            "doctags_converted_at": self.doctags_converted_at.isoformat() if self.doctags_converted_at else None,
            "saved_at": self.saved_at.isoformat() if self.saved_at else None,
            "error_message": self.error_message,
            "citations_count": self.citations_count,
            "influence_score": self.influence_score,
            "tags": self.tags,
            "notes": self.notes,
            "has_doctags": self.doctags_document is not None,
            "sections_count": len(self.sections),
        }
    
    @classmethod
    def from_paper_metadata(cls, metadata: PaperMetadata) -> 'DownloadedPaper':
        """Create a DownloadedPaper from PaperMetadata."""
        return cls(
            paper_id=metadata.paper_id,
            title=metadata.title,
            authors=metadata.authors,
            published=metadata.published,
            abstract=metadata.abstract,
            url=metadata.url,
            source=metadata.source.value,
            categories=metadata.categories,
            citations_count=metadata.citations_count,
            influence_score=metadata.influence_score,
        )
    
    @classmethod
    def from_dict(cls, data: dict) -> 'DownloadedPaper':
        """Create a DownloadedPaper from dictionary."""
        paper = cls(
            paper_id=data["paper_id"],
            title=data["title"],
            authors=data["authors"],
            published=datetime.fromisoformat(data["published"]) if data.get("published") else None,
            abstract=data["abstract"],
            url=data["url"],
            source=data["source"],
            categories=data.get("categories", []),
            status=DownloadStatus(data.get("status", "pending")),
            pdf_path=data.get("pdf_path"),
            downloaded_at=datetime.fromisoformat(data["downloaded_at"]) if data.get("downloaded_at") else None,
            parsed_at=datetime.fromisoformat(data["parsed_at"]) if data.get("parsed_at") else None,
            doctags_converted_at=datetime.fromisoformat(data["doctags_converted_at"]) if data.get("doctags_converted_at") else None,
            saved_at=datetime.fromisoformat(data["saved_at"]) if data.get("saved_at") else None,
            error_message=data.get("error_message"),
            citations_count=data.get("citations_count"),
            influence_score=data.get("influence_score"),
            tags=data.get("tags", []),
            notes=data.get("notes", ""),
        )
        return paper

