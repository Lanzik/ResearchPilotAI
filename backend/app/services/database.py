from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import PaperRecord


class DatabaseService:
    """CRUD service for saved paper metadata."""

    def __init__(self, db: Session):
        self.db = db

    @staticmethod
    def _parse_published(value: str | datetime | None) -> datetime | None:
        if value is None or value == "":
            return None
        if isinstance(value, datetime):
            return value
        return datetime.fromisoformat(value)

    def save_paper(self, paper: dict[str, Any]) -> PaperRecord:
        paper_id = paper.get("id") or f"{paper.get('source')}:{paper.get('external_id')}"
        existing = self.get_by_paper_id(paper_id)
        if existing:
            return self.update_paper(existing.id, paper)

        record = PaperRecord(
            paper_id=paper_id,
            source=paper.get("source", ""),
            external_id=paper.get("external_id", ""),
            title=paper.get("title", ""),
            abstract=paper.get("abstract", ""),
            published=self._parse_published(paper.get("published")),
            url=paper.get("url"),
            pdf_url=paper.get("pdf_url"),
        )
        record.set_authors(paper.get("authors", []))
        record.set_categories(paper.get("categories", []))
        record.set_metadata(paper.get("metadata", {}))

        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        return record

    def update_paper(self, record_id: int, paper: dict[str, Any]) -> PaperRecord:
        record = self.db.query(PaperRecord).filter(PaperRecord.id == record_id).first()
        if not record:
            raise ValueError(f"Paper not found: {record_id}")

        record.title = paper.get("title", record.title)
        record.abstract = paper.get("abstract", record.abstract)
        record.url = paper.get("url", record.url)
        record.pdf_url = paper.get("pdf_url", record.pdf_url)
        if "published" in paper:
            record.published = self._parse_published(paper["published"])
        if "authors" in paper:
            record.set_authors(paper["authors"])
        if "categories" in paper:
            record.set_categories(paper["categories"])
        if "metadata" in paper:
            record.set_metadata(paper["metadata"])

        self.db.commit()
        self.db.refresh(record)
        return record

    def get_by_paper_id(self, paper_id: str) -> PaperRecord | None:
        return self.db.query(PaperRecord).filter(PaperRecord.paper_id == paper_id).first()

    def get_by_id(self, record_id: int) -> PaperRecord | None:
        return self.db.query(PaperRecord).filter(PaperRecord.id == record_id).first()

    def list_papers(self, limit: int = 100, offset: int = 0) -> list[PaperRecord]:
        return (
            self.db.query(PaperRecord)
            .order_by(PaperRecord.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )

    def search_papers(self, query: str, limit: int = 100) -> list[PaperRecord]:
        like = f"%{query}%"
        return (
            self.db.query(PaperRecord)
            .filter(
                PaperRecord.title.ilike(like)
                | PaperRecord.abstract.ilike(like)
                | PaperRecord.source.ilike(like)
            )
            .order_by(PaperRecord.created_at.desc())
            .limit(limit)
            .all()
        )

    def delete_paper(self, record_id: int) -> bool:
        record = self.get_by_id(record_id)
        if not record:
            return False
        self.db.delete(record)
        self.db.commit()
        return True

    def count(self) -> int:
        return self.db.query(PaperRecord).count()
