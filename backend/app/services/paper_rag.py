from __future__ import annotations

from typing import Any
import logging

logging.basicConfig(level=logging.INFO)

logger = logging.getLogger(__name__)


def _section_body_map(paper: dict[str, Any]) -> dict[str, dict[str, str]]:
    items = paper.get("section_items") or []
    out: dict[str, dict[str, str]] = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        key = item.get("key")
        if not key:
            continue
        out[str(key)] = {
            "heading": str(item.get("heading") or key),
            "body": str(item.get("body") or "").strip(),
        }
    return out


def build_paper_context(papers: list[dict[str, Any]], *, max_papers: int = 20) -> str:
    """Build LLM context from selected imported sections (or abstract fallback)."""
    blocks: list[str] = []
    for index, paper in enumerate(papers[:max_papers], 1):
        authors = ", ".join(paper.get("authors") or [])
        header = (
            f"[{index}] id={paper.get('id', 'unknown')}\n"
            f"Title: {paper.get('title', 'Untitled')}\n"
            f"Authors: {authors or 'Unknown'}\n"
        )

        section_map = _section_body_map(paper)
        selected_keys = paper.get("selected_section_keys") or []
        if selected_keys and section_map:
            parts: list[str] = [header]
            for key in selected_keys:
                item = section_map.get(key)
                if not item:
                    continue
                body = item["body"] or "(empty)"
                parts.append(f"## {item['heading']}\n{body}")
            if len(parts) > 1:
                blocks.append("\n".join(parts))
                continue

        # Fallback for collections without imported sections
        abstract = (paper.get("abstract") or "").strip() or "No abstract available."
        conclusion = (paper.get("conclusion") or "").strip()
        fallback = (
            f"{header}"
            f"Abstract: {abstract}\n"
        )
        if conclusion:
            fallback += f"Conclusion: {conclusion}\n"
        blocks.append(fallback)

    logger.info("Built paper context for %d papers", len(blocks))
    return "\n".join(blocks)


def format_chat_history(history: list[dict[str, str]], *, max_turns: int = 8) -> str:
    if not history:
        return ""
    recent = history[-max_turns:]
    lines = []
    for message in recent:
        role = message.get("role", "user").capitalize()
        content = message.get("content", "").strip()
        if content:
            lines.append(f"{role}: {content}")
    return "\n".join(lines)
