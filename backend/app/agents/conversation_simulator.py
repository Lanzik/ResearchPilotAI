from __future__ import annotations

"""ConversationSimulator — STORM Phase 3: perspective-guided writer↔expert Q&A."""

import json
import logging
import re
import uuid
from collections.abc import Iterator
from typing import Any

from app.agents.base import AgentContext, AgentResult, BaseAgent
from app.agents.llm import FakeLLM
from app.services.paper_discovery import PaperDiscoveryService
from app.services.paper_rag import build_paper_context
from app.services.storm_store import Conversation, ConversationTurn, StormStore, storm_store

logger = logging.getLogger(__name__)


class ConversationSimulator(BaseAgent):
    """Simulate multi-turn writer↔expert interviews for one perspective.

    Expert answers must be grounded in retrieved paper abstracts/metadata.
    When evidence is insufficient, the expert explicitly states what is missing.

    Context keys
    ------------
    session_id      : str
    perspective_id  : str
    max_turns       : int (3–5)
    max_papers      : int
    retrieve_papers : bool
    store           : StormStore (optional)
    discovery       : PaperDiscoveryService (optional)
    """

    name = "conversation_simulator"
    role = "STORM Perspective Conversation Simulator"
    goal = (
        "Run challenging writer questions and grounded expert answers for one research perspective."
    )

    def __init__(
        self,
        llm=None,
        store: StormStore | None = None,
        discovery: PaperDiscoveryService | None = None,
    ) -> None:
        super().__init__(llm=llm)
        self.store = store or storm_store
        self.discovery = discovery or PaperDiscoveryService()

    def run(self, context: AgentContext) -> AgentResult:
        result_event: dict[str, Any] | None = None
        for event in self.run_stream(context):
            if event["type"] == "result":
                result_event = event
        if result_event is None:
            raise RuntimeError("Conversation stream ended without a result event")
        return AgentResult(
            agent_name=self.name,
            output=result_event["output"],
            metadata=result_event.get("metadata", {}),
        )

    def run_stream(self, context: AgentContext) -> Iterator[dict[str, Any]]:
        session_id = context.get("session_id") or ""
        perspective_id = context.get("perspective_id") or ""
        max_turns = max(3, min(5, int(context.get("max_turns", 4))))
        max_papers = max(0, int(context.get("max_papers", 8)))
        retrieve_papers = bool(context.get("retrieve_papers", True))

        session = self.store.get(session_id)
        if session is None:
            raise ValueError(f"STORM session not found: {session_id}")

        perspective = next((p for p in session.perspectives if p.id == perspective_id), None)
        if perspective is None:
            raise ValueError(f"Perspective not found: {perspective_id}")

        topic = session.topic
        yield {
            "type": "status",
            "message": f"Curious Writer ↔ Subject Matter Expert — {perspective.label}",
        }

        papers: list[dict[str, Any]] = []
        if retrieve_papers and max_papers > 0:
            yield {"type": "status", "message": "Retrieving papers for expert grounding…"}
            papers = self._retrieve_papers(topic, perspective.label, max_papers)
            yield {"type": "papers", "papers": papers, "perspective_id": perspective_id}

        conversation = Conversation(
            id=str(uuid.uuid4()),
            perspective_id=perspective_id,
            papers=papers,
        )

        questions = self._generate_questions(topic, perspective, max_turns, papers)
        for idx, question in enumerate(questions, 1):
            writer_turn = ConversationTurn(
                role="writer",
                perspective_id=perspective_id,
                content=question,
                citations=[],
                missing_evidence=[],
                confidence="high",
            )
            conversation.turns.append(writer_turn)
            yield {
                "type": "turn",
                "turn": writer_turn.to_dict(),
                "index": idx,
                "role": "writer",
            }

            answer = self._answer_as_expert(topic, perspective, question, papers, conversation.turns)
            expert_turn = ConversationTurn(
                role="expert",
                perspective_id=perspective_id,
                content=answer["content"],
                citations=answer.get("citations") or [],
                missing_evidence=answer.get("missing_evidence") or [],
                confidence=answer.get("confidence") or "medium",
            )
            conversation.turns.append(expert_turn)
            yield {
                "type": "turn",
                "turn": expert_turn.to_dict(),
                "index": idx,
                "role": "expert",
            }

        self.store.add_conversation(session_id, conversation)
        # Merge papers into session dossier
        session = self.store.get(session_id)
        if session is not None:
            existing_ids = {p.get("id") for p in session.papers}
            for paper in papers:
                if paper.get("id") not in existing_ids:
                    session.papers.append(paper)
            self.store.save(session)

        yield {
            "type": "result",
            "output": {
                "session_id": session_id,
                "conversation_id": conversation.id,
                "perspective_id": perspective_id,
                "turns": [t.to_dict() for t in conversation.turns],
                "papers_used": papers,
            },
            "metadata": {
                "turn_pairs": len(questions),
                "papers_used": len(papers),
                "llm_used": not isinstance(self.llm, FakeLLM),
            },
        }

    def _retrieve_papers(self, topic: str, perspective_label: str, max_papers: int) -> list[dict[str, Any]]:
        query = f"{topic} {perspective_label}"
        try:
            papers = self.discovery.search(query, max_results=max_papers)
        except Exception as exc:
            logger.warning("Paper retrieval failed for '%s': %s", query, exc)
            return []
        return [self._paper_to_dict(p) for p in papers]

    @staticmethod
    def _paper_to_dict(paper: Any) -> dict[str, Any]:
        if isinstance(paper, dict):
            return paper
        return {
            "id": getattr(paper, "id", ""),
            "source": getattr(paper, "source", ""),
            "title": getattr(paper, "title", ""),
            "authors": list(getattr(paper, "authors", []) or []),
            "abstract": getattr(paper, "abstract", "") or "",
            "year": getattr(paper, "year", None),
            "url": getattr(paper, "url", None),
            "citation_count": getattr(paper, "citation_count", None),
        }

    def _generate_questions(
        self,
        topic: str,
        perspective: Any,
        max_turns: int,
        papers: list[dict[str, Any]],
    ) -> list[str]:
        if isinstance(self.llm, FakeLLM):
            return self._heuristic_questions(topic, perspective.label, max_turns)

        paper_titles = "; ".join((p.get("title") or "")[:80] for p in papers[:5]) or "none retrieved"
        prompt = (
            "You are the Curious Writer in a Stanford STORM research interview.\n"
            "Ask probing, skeptical questions — do not answer the research topic yourself.\n"
            f"Topic: {topic}\n"
            f"Perspective: {perspective.label}\n"
            f"Perspective focus: {perspective.description}\n"
            f"Subject Matter Expert persona: {perspective.expert_persona}\n"
            f"Available paper titles: {paper_titles}\n\n"
            f"Generate exactly {max_turns} challenging research questions the Curious Writer should ask.\n"
            "Questions should probe evidence, assumptions, conflicts, and unknowns.\n"
            "Return ONLY valid JSON: {\"questions\": [\"...\"]}\n"
        )
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, "content") else str(response)
            parsed = _parse_json_block(content)
            questions = parsed.get("questions") if isinstance(parsed, dict) else None
            if isinstance(questions, list):
                cleaned = [str(q).strip() for q in questions if str(q).strip()]
                if len(cleaned) >= 3:
                    return cleaned[:max_turns]
        except Exception as exc:
            logger.warning("LLM question generation failed; using heuristics: %s", exc)

        return self._heuristic_questions(topic, perspective.label, max_turns)

    def _answer_as_expert(
        self,
        topic: str,
        perspective: Any,
        question: str,
        papers: list[dict[str, Any]],
        prior_turns: list[ConversationTurn],
    ) -> dict[str, Any]:
        if isinstance(self.llm, FakeLLM):
            return self._heuristic_answer(question, papers)

        paper_context = build_paper_context(papers, max_papers=12) if papers else "No papers retrieved."
        history = "\n".join(
            (
                f"Curious Writer: {t.content}"
                if t.role == "writer"
                else f"Subject Matter Expert: {t.content}"
            )
            for t in prior_turns[-6:]
        )
        prompt = (
            f"You are the Subject Matter Expert for this interview.\n"
            f"Expert identity: {perspective.expert_persona}.\n"
            f"Perspective: {perspective.label}\n"
            f"Research topic: {topic}\n\n"
            "You are talking with the Curious Writer.\n"
            "RULES:\n"
            "- Answer ONLY using the provided paper evidence.\n"
            "- Never invent citations or paper titles.\n"
            "- Distinguish facts from hypotheses.\n"
            "- State confidence (high/medium/low).\n"
            "- If evidence is insufficient, explicitly list missing information.\n"
            "- Prefer recommending which papers/data should be retrieved next over guessing.\n\n"
            f"EVIDENCE:\n{paper_context}\n\n"
            f"RECENT TURNS:\n{history}\n\n"
            f"CURIOUS WRITER QUESTION:\n{question}\n\n"
            "Return ONLY valid JSON:\n"
            "{\n"
            '  "content": "expert answer",\n'
            '  "citations": ["paper title or id from evidence"],\n'
            '  "missing_evidence": ["what is missing"],\n'
            '  "confidence": "high|medium|low"\n'
            "}\n"
        )
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, "content") else str(response)
            parsed = _parse_json_block(content)
            if isinstance(parsed, dict) and parsed.get("content"):
                return {
                    "content": str(parsed["content"]).strip(),
                    "citations": [str(c) for c in (parsed.get("citations") or [])][:8],
                    "missing_evidence": [str(m) for m in (parsed.get("missing_evidence") or [])][:8],
                    "confidence": _normalize_confidence(parsed.get("confidence")),
                }
        except Exception as exc:
            logger.warning("LLM expert answer failed; using heuristics: %s", exc)

        return self._heuristic_answer(question, papers)

    @staticmethod
    def _heuristic_questions(topic: str, perspective_label: str, max_turns: int) -> list[str]:
        templates = [
            f"What is the strongest existing evidence on '{topic}' from a {perspective_label} lens, and what does it actually establish?",
            f"Which assumptions are commonly left unstated when researchers approach '{topic}' via {perspective_label}?",
            f"Where do prior studies conflict regarding '{topic}' under the {perspective_label} perspective?",
            f"What experiment, dataset, or formal analysis is still missing to make progress on '{topic}' from {perspective_label}?",
            f"If we had to falsify the dominant claim about '{topic}' from a {perspective_label} view, what evidence would we need?",
        ]
        return templates[:max_turns]

    @staticmethod
    def _heuristic_answer(question: str, papers: list[dict[str, Any]]) -> dict[str, Any]:
        if not papers:
            return {
                "content": (
                    "Available evidence is insufficient to answer confidently. "
                    "No retrieved abstracts currently support a grounded response to: "
                    f"{question} "
                    "Missing: relevant peer-reviewed papers with methods, datasets, and reported results."
                ),
                "citations": [],
                "missing_evidence": [
                    "Peer-reviewed papers directly addressing the question",
                    "Datasets and evaluation protocols",
                    "Reproducible experimental results",
                ],
                "confidence": "low",
            }

        titles = [p.get("title") or "Untitled" for p in papers[:3]]
        citations = titles[:]
        snippets = []
        for paper in papers[:3]:
            abstract = (paper.get("abstract") or "").strip()
            if abstract:
                snippets.append(f"From '{paper.get('title', 'Untitled')}': {abstract[:220]}…")
        body = " ".join(snippets) if snippets else (
            "Retrieved papers provide titles/metadata but limited abstract detail."
        )
        return {
            "content": (
                f"Based only on retrieved sources, a provisional answer is: {body} "
                "This is evidence-limited; treat as a hypothesis pending fuller literature review. "
                f"Confidence: medium for descriptive claims, low for causal conclusions."
            ),
            "citations": citations,
            "missing_evidence": [
                "Full-text methods sections for cited papers",
                "Negative results and failed replications",
                "Direct comparative experiments across conflicting claims",
            ],
            "confidence": "medium" if snippets else "low",
        }


def _parse_json_block(content: str) -> dict[str, Any] | None:
    text = content.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fence:
        text = fence.group(1)
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        payload = json.loads(text[start : end + 1])
        return payload if isinstance(payload, dict) else None
    except json.JSONDecodeError:
        return None


def _normalize_confidence(value: Any) -> str:
    text = str(value or "medium").strip().lower()
    if text in {"high", "medium", "low"}:
        return text
    return "medium"
