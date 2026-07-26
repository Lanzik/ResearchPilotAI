import sqlite3
import json
import os
from datetime import datetime
from typing import List, Optional, Dict, Any
from ..models.downloaded_paper import DownloadedPaper, DownloadStatus, DoctagsDocument, DoctagsElement

class PaperDatabase:
    """SQLite database for storing downloaded papers and their doctags."""
    
    def __init__(self, db_path: str = "backend/data/papers.db"):
        self.db_path = db_path
        # Ensure directory exists
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_db()
    
    def _get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def _init_db(self):
        """Initialize the database schema."""
        with self._get_connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS papers (
                    paper_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    authors TEXT,
                    published TEXT,
                    abstract TEXT,
                    url TEXT,
                    source TEXT,
                    categories TEXT,
                    status TEXT,
                    pdf_path TEXT,
                    downloaded_at TEXT,
                    parsed_at TEXT,
                    doctags_converted_at TEXT,
                    saved_at TEXT,
                    error_message TEXT,
                    citations_count INTEGER,
                    influence_score REAL,
                    tags TEXT,
                    notes TEXT,
                    raw_text TEXT,
                    doctags_json TEXT
                )
            """)
            conn.commit()
    
    def save_paper(self, paper: DownloadedPaper):
        """Save or update a paper in the database."""
        paper_dict = paper.to_dict()
        
        # Prepare data for SQLite
        data = {
            "paper_id": paper.paper_id,
            "title": paper.title,
            "authors": json.dumps(paper.authors),
            "published": paper.published.isoformat() if paper.published else None,
            "abstract": paper.abstract,
            "url": paper.url,
            "source": paper.source,
            "categories": json.dumps(paper.categories),
            "status": paper.status.value,
            "pdf_path": paper.pdf_path,
            "downloaded_at": paper.downloaded_at.isoformat() if paper.downloaded_at else None,
            "parsed_at": paper.parsed_at.isoformat() if paper.parsed_at else None,
            "doctags_converted_at": paper.doctags_converted_at.isoformat() if paper.doctags_converted_at else None,
            "saved_at": datetime.now().isoformat(),
            "error_message": paper.error_message,
            "citations_count": paper.citations_count,
            "influence_score": paper.influence_score,
            "tags": json.dumps(paper.tags),
            "notes": paper.notes,
            "raw_text": paper.raw_text,
            "doctags_json": self._doctags_to_json(paper.doctags_document) if paper.doctags_document else None
        }
        
        columns = ", ".join(data.keys())
        placeholders = ", ".join(["?" for _ in data])
        updates = ", ".join([f"{k} = EXCLUDED.{k}" for k in data.keys() if k != "paper_id"])
        
        query = f"""
            INSERT INTO papers ({columns})
            VALUES ({placeholders})
            ON CONFLICT(paper_id) DO UPDATE SET {updates}
        """
        
        with self._get_connection() as conn:
            conn.execute(query, list(data.values()))
            conn.commit()
            
    def get_paper(self, paper_id: str) -> Optional[DownloadedPaper]:
        """Retrieve a paper by its ID."""
        with self._get_connection() as conn:
            row = conn.execute("SELECT * FROM papers WHERE paper_id = ?", (paper_id,)).fetchone()
            if row:
                return self._row_to_paper(row)
        return None
    
    def list_papers(self, status: Optional[DownloadStatus] = None) -> List[DownloadedPaper]:
        """List all papers, optionally filtered by status."""
        query = "SELECT * FROM papers"
        params = []
        if status:
            query += " WHERE status = ?"
            params.append(status.value)
        
        query += " ORDER BY saved_at DESC"
        
        with self._get_connection() as conn:
            rows = conn.execute(query, params).fetchall()
            return [self._row_to_paper(row) for row in rows]
    
    def delete_paper(self, paper_id: str):
        """Delete a paper from the database."""
        with self._get_connection() as conn:
            conn.execute("SELECT pdf_path FROM papers WHERE paper_id = ?", (paper_id,))
            row = conn.fetchone()
            if row and row['pdf_path'] and os.path.exists(row['pdf_path']):
                try:
                    os.remove(row['pdf_path'])
                except:
                    pass
            conn.execute("DELETE FROM papers WHERE paper_id = ?", (paper_id,))
            conn.commit()

    def _doctags_to_json(self, doc: DoctagsDocument) -> str:
        def element_to_dict(elem: DoctagsElement) -> dict:
            return {
                "tag": elem.tag,
                "content": elem.content,
                "level": elem.level,
                "attributes": elem.attributes,
                "children": [element_to_dict(c) for c in elem.children]
            }
        
        data = {
            "paper_id": doc.paper_id,
            "title": doc.title,
            "authors": doc.authors,
            "published": doc.published.isoformat() if doc.published else None,
            "abstract": doc.abstract,
            "elements": [element_to_dict(e) for e in doc.elements],
            "metadata": doc.metadata,
            "converted_at": doc.converted_at.isoformat(),
            "format_version": doc.format_version,
        }
        return json.dumps(data)

    def _json_to_doctags(self, json_str: str) -> DoctagsDocument:
        data = json.loads(json_str)
        
        def dict_to_element(d: dict) -> DoctagsElement:
            return DoctagsElement(
                tag=d["tag"],
                content=d["content"],
                level=d["level"],
                attributes=d["attributes"],
                children=[dict_to_element(c) for c in d["children"]]
            )
        
        return DoctagsDocument(
            paper_id=data["paper_id"],
            title=data["title"],
            authors=data["authors"],
            published=datetime.fromisoformat(data["published"]) if data["published"] else None,
            abstract=data["abstract"],
            elements=[dict_to_element(e) for e in data["elements"]],
            metadata=data["metadata"],
            converted_at=datetime.fromisoformat(data["converted_at"]),
            format_version=data["format_version"]
        )

    def _row_to_paper(self, row: sqlite3.Row) -> DownloadedPaper:
        paper = DownloadedPaper(
            paper_id=row["paper_id"],
            title=row["title"],
            authors=json.loads(row["authors"]) if row["authors"] else [],
            published=datetime.fromisoformat(row["published"]) if row["published"] else None,
            abstract=row["abstract"],
            url=row["url"],
            source=row["source"],
            categories=json.loads(row["categories"]) if row["categories"] else [],
            status=DownloadStatus(row["status"]),
            pdf_path=row["pdf_path"],
            downloaded_at=datetime.fromisoformat(row["downloaded_at"]) if row["downloaded_at"] else None,
            parsed_at=datetime.fromisoformat(row["parsed_at"]) if row["parsed_at"] else None,
            doctags_converted_at=datetime.fromisoformat(row["doctags_converted_at"]) if row["doctags_converted_at"] else None,
            saved_at=datetime.fromisoformat(row["saved_at"]) if row["saved_at"] else None,
            error_message=row["error_message"],
            citations_count=row["citations_count"],
            influence_score=row["influence_score"],
            tags=json.loads(row["tags"]) if row["tags"] else [],
            notes=row["notes"],
            raw_text=row["raw_text"]
        )
        if row["doctags_json"]:
            paper.doctags_document = self._json_to_doctags(row["doctags_json"])
        return paper
