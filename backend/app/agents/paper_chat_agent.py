from __future__ import annotations

import logging
from collections.abc import Iterator
from typing import Any

from app.agents.base import AgentContext, AgentResult, BaseAgent
from app.agents.llm import FakeLLM
from app.services.paper_rag import build_paper_context, format_chat_history

logger = logging.getLogger(__name__)


class PaperChatAgent(BaseAgent):
    """Chat and synthesize over a fixed set of selected papers (simple RAG)."""

    name = "paper_chat_agent"
    role = "Research Paper Assistant"
    goal = "Answer questions and synthesize insights from selected papers only."
    backstory = (
        "You are a careful research assistant. You only use the provided papers. "
        "When possible, cite paper titles or ids. If the answer is not in the papers, say so."
    )

    def run(self, context: AgentContext) -> AgentResult:
        message = context.query or context.get("message", "")
        papers = context.get("papers") or []
        history = context.get("history") or []
        parts = list(self.chat_stream(message, papers, history))
        return AgentResult(
            agent_name=self.name,
            output={"reply": "".join(parts)},
            metadata={"paper_count": len(papers)},
        )

    def synthesize_stream(
        self,
        papers: list[dict[str, Any]],
        *,
        focus: str = "",
    ) -> Iterator[str]:
        if not papers:
            yield "No papers were selected."
            return

        if isinstance(self.llm, FakeLLM):
            titles = "; ".join(p.get("title", "") for p in papers[:5])
            text = f"Synthesis of {len(papers)} selected papers. Topics include: {titles}."
            yield text
            return

        context_block = build_paper_context(papers)
        focus_line = f"\nFocus: {focus}\n" if focus else ""
        prompt = (
            "You are a research assistant. Synthesize ONLY the selected papers below, "
            "using their imported sections.\n"
            f"{focus_line}\n"
            f"Papers:\n{context_block}\n\n"
            "Write a concise 3-paragraph summary covering: (1) main themes, "
            "(2) key methods or findings, and (3) gaps or open questions."
        )

        try:
            for chunk in self.llm.stream(prompt):
                content = chunk.content if hasattr(chunk, "content") else str(chunk)
                if content:
                    yield content
        except Exception as exc:
            logger.warning("Synthesis failed: %s", exc)
            yield f"Synthesis failed: {exc}"

    def chat_stream(
        self,
        message: str,
        papers: list[dict[str, Any]],
        history: list[dict[str, str]] | None = None,
    ) -> Iterator[str]:
        if not message.strip():
            yield "Please enter a message."
            return

        if not papers:
            yield "No papers were selected for this chat session."
            return

        history = history or []

        if isinstance(self.llm, FakeLLM):
            yield (
                f"Based on {len(papers)} selected paper(s), here is a placeholder reply "
                f"to: {message}"
            )
            return

        context_block = build_paper_context(papers)
        history_block = format_chat_history(history)
        history_section = f"\nConversation so far:\n{history_block}\n" if history_block else ""

        prompt = (
            "You are a research assistant answering questions about ONLY the papers below. "
            "Ground answers in the provided imported sections. Cite paper titles or ids when relevant. "
            "If the papers do not contain enough information, say so clearly.\n\n"
            f"Papers:\n{context_block}\n"
            f"{history_section}\n"
            f"User: {message}\n\n"
            "Assistant:"
        )

        try:
            for chunk in self.llm.stream(prompt):
                content = chunk.content if hasattr(chunk, "content") else str(chunk)
                if content:
                    yield content
        except Exception as exc:
            logger.warning("Chat failed: %s", exc)
            yield f"Chat failed: {exc}"
