from __future__ import annotations

from typing import Any


def extract_paper_metadata(paper: dict[str, Any]) -> dict[str, Any]:
    """Normalize a paper dict into a bibliographic metadata record."""
    published = paper.get("published")
    year = None
    if published:
        year = str(published)[:4]

    meta = paper.get("metadata") or {}
    citation_count = meta.get("citation_count")
    if isinstance(citation_count, dict):
        citation_count = sum(citation_count.values())

    return {
        "id": paper.get("id"),
        "source": paper.get("source"),
        "external_id": paper.get("external_id"),
        "title": paper.get("title"),
        "authors": paper.get("authors") or [],
        "abstract": paper.get("abstract"),
        "categories": paper.get("categories") or [],
        "year": year,
        "published": published,
        "url": paper.get("url"),
        "pdf_url": paper.get("pdf_url"),
        "citation_count": citation_count,
        "metadata": meta,
    }


def extract_collection_metadata(papers: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [extract_paper_metadata(paper) for paper in papers]
