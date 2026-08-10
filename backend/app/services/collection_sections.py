"""Extract and select PDF sections for papers inside a collection."""

from __future__ import annotations

import logging
from typing import Any

from app.services.collection_store import paper_match_id
from app.services.pdf_sections import SectionItem, extract_paper_sections

logger = logging.getLogger(__name__)

DEFAULT_SELECTED_KEYS = ("abstract", "conclusion")


def _ensure_abstract_item(
    items: list[dict[str, str]],
    *,
    source_abstract: str,
) -> list[dict[str, str]]:
    """Ensure an abstract section exists, using API abstract if PDF lacked one."""
    api_abs = (source_abstract or "").strip()
    has_abstract = any(
        it.get("key") == "abstract" or str(it.get("key", "")).startswith("abstract_")
        for it in items
    )
    if has_abstract or not api_abs:
        return items
    return [{"key": "abstract", "heading": "Abstract", "body": api_abs}, *items]


def _default_selected_keys(items: list[dict[str, str]]) -> list[str]:
    available = {it["key"] for it in items}
    selected = [key for key in DEFAULT_SELECTED_KEYS if key in available]
    if selected:
        return selected
    # Fall back to first abstract* key if present
    for it in items:
        if it["key"] == "abstract" or it["key"].startswith("abstract_"):
            return [it["key"]]
    return []


def _items_to_dicts(items: list[SectionItem]) -> list[dict[str, str]]:
    return [item.to_dict() for item in items]


def prepare_paper_without_pdf(paper: dict[str, Any]) -> dict[str, Any]:
    """Papers without pdf_url: expose abstract-only synthetic section."""
    abstract = (paper.get("abstract") or "").strip()
    items: list[dict[str, str]] = []
    if abstract:
        items = [{"key": "abstract", "heading": "Abstract", "body": abstract}]
    return {
        **paper,
        "section_items": items,
        "selected_section_keys": ["abstract"] if items else [],
        "sections_status": "no_pdf",
        "sections_error": None,
        "sections_warnings": ["No pdf_url; using abstract only."],
    }


def extract_sections_for_paper(paper: dict[str, Any]) -> dict[str, Any]:
    """Run PDF section extract for one paper and attach selection defaults."""
    pdf_url = paper.get("pdf_url")
    if not pdf_url:
        return prepare_paper_without_pdf(paper)

    title = paper.get("title") or ""
    paper_id = paper_match_id(paper)
    source_abstract = paper.get("abstract") or ""

    try:
        result = extract_paper_sections(
            pdf_url=pdf_url,
            title=title,
            paper_id=paper_id,
            source_abstract=source_abstract,
        )
        items = _items_to_dicts(result.section_items)
        items = _ensure_abstract_item(items, source_abstract=source_abstract)
        selected = _default_selected_keys(items)
        status = "ready" if items or result.ok else "error"
        error = None
        if not items and result.warnings:
            error = "; ".join(result.warnings)
            status = "error"
        return {
            **paper,
            "section_items": items,
            "selected_section_keys": selected,
            "sections_status": status,
            "sections_error": error,
            "sections_warnings": list(result.warnings or []),
        }
    except Exception as exc:  # noqa: BLE001 — isolate per-paper failures
        logger.warning("Section extract failed for %s: %s", paper_id, exc)
        fallback = prepare_paper_without_pdf(paper)
        fallback["sections_status"] = "error"
        fallback["sections_error"] = str(exc)
        fallback["sections_warnings"] = [str(exc)]
        return fallback


def extract_sections_for_collection(papers: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Extract sections sequentially; one failure does not abort the rest."""
    updated: list[dict[str, Any]] = []
    for paper in papers:
        updated.append(extract_sections_for_paper(paper))
    return updated


def apply_selected_section_keys(
    paper: dict[str, Any],
    selected_section_keys: list[str],
) -> dict[str, Any]:
    """Validate and set selected_section_keys on a paper."""
    items = paper.get("section_items") or []
    available = {it.get("key") for it in items if isinstance(it, dict)}
    unknown = [key for key in selected_section_keys if key not in available]
    if unknown:
        raise ValueError(f"Unknown section keys: {', '.join(unknown)}")
    # Preserve order of section_items for selected keys
    ordered = [it["key"] for it in items if it.get("key") in set(selected_section_keys)]
    return {
        **paper,
        "selected_section_keys": ordered,
    }
