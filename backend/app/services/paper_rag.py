from __future__ import annotations

from typing import Any


def build_paper_context(papers: list[dict[str, Any]], *, max_papers: int = 20) -> str:
    """Build LLM context from selected papers (title, authors, abstract)."""
    blocks: list[str] = []
    for index, paper in enumerate(papers[:max_papers], 1):
        authors = ", ".join(paper.get("authors") or [])
        abstract = (paper.get("abstract") or "").strip() or "No abstract available."
        blocks.append(
            f"[{index}] id={paper.get('id', 'unknown')}\n"
            f"Title: {paper.get('title', 'Untitled')}\n"
            f"Authors: {authors or 'Unknown'}\n"
            f"Abstract: {abstract}\n"
        )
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
