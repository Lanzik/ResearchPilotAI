from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from sqlalchemy import Column, DateTime, Integer, String, Text, func

from app.db.base import Base


class PaperRecord(Base):
    """SQLite table for saved paper metadata."""

    __tablename__ = "papers"

    id = Column(Integer, primary_key=True, index=True)
    paper_id = Column(String, unique=True, index=True, nullable=False)
    source = Column(String, nullable=False)
    external_id = Column(String, nullable=False)
    title = Column(Text, nullable=False)
    abstract = Column(Text, default="")
    authors = Column(Text, default="[]")  # JSON list
    categories = Column(Text, default="[]")  # JSON list
    published = Column(DateTime, nullable=True)
    url = Column(String, nullable=True)
    pdf_url = Column(String, nullable=True)
    metadata_json = Column(Text, default="{}")  # JSON dict
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def set_authors(self, authors: list[str]) -> None:
        self.authors = json.dumps(authors, ensure_ascii=False)

    def get_authors(self) -> list[str]:
        return json.loads(self.authors or "[]")

    def set_categories(self, categories: list[str]) -> None:
        self.categories = json.dumps(categories, ensure_ascii=False)

    def get_categories(self) -> list[str]:
        return json.loads(self.categories or "[]")

    def set_metadata(self, metadata: dict[str, Any]) -> None:
        self.metadata_json = json.dumps(metadata, ensure_ascii=False)

    def get_metadata(self) -> dict[str, Any]:
        return json.loads(self.metadata_json or "{}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "paper_id": self.paper_id,
            "source": self.source,
            "external_id": self.external_id,
            "title": self.title,
            "abstract": self.abstract,
            "authors": self.get_authors(),
            "categories": self.get_categories(),
            "published": self.published.isoformat() if self.published else None,
            "url": self.url,
            "pdf_url": self.pdf_url,
            "metadata": self.get_metadata(),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
