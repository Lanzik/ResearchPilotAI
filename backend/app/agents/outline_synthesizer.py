from __future__ import annotations

"""OutlineSynthesizer — draft + refine STORM outlines from conversation dossiers."""

import json
import logging
import re
import uuid
from typing import Any

from app.agents.base import AgentContext, AgentResult, BaseAgent
from app.agents.llm import FakeLLM
from app.services.storm_store import OutlineSection, StormOutline, StormStore, storm_store

logger = logging.getLogger(__name__)


class OutlineSynthesizer(BaseAgent):
    """Build a hierarchical outline from topic prior, then refine with dossier evidence.

    Context keys
    ------------
    session_id : str
    refine     : bool
    store      : StormStore (optional)
    """

    name = "outline_synthesizer"
    role = "STORM Outline Synthesizer"
    goal = "Produce a topic outline grounded in multi-perspective research conversations."

    def __init__(self, llm=None, store: StormStore | None = None) -> None:
        super().__init__(llm=llm)
        self.store = store or storm_store

    def run(self, context: AgentContext) -> AgentResult:
        session_id = context.get("session_id") or ""
        refine = bool(context.get("refine", True))
        session = self.store.get(session_id)
        if session is None:
            raise ValueError(f"STORM session not found: {session_id}")

        draft = self._draft_outline(session.topic, session.perspectives)
        if refine and session.conversations:
            draft = self._refine_outline(session.topic, draft, session)

        outline = StormOutline(
            id=str(uuid.uuid4()),
            topic=session.topic,
            sections=draft,
            source_conversation_ids=[c.id for c in session.conversations],
        )
        self.store.set_outline(session_id, outline)

        return AgentResult(
            agent_name=self.name,
            output={"session_id": session_id, "outline": outline.to_dict()},
            metadata={
                "section_count": len(outline.sections),
                "refined": refine and bool(session.conversations),
                "llm_used": not isinstance(self.llm, FakeLLM),
            },
        )

    def _draft_outline(self, topic: str, perspectives: list[Any]) -> list[OutlineSection]:
        if isinstance(self.llm, FakeLLM):
            return self._heuristic_outline(topic, perspectives)

        perspective_lines = "\n".join(
            f"- {p.label}: {p.description}" for p in perspectives
        )
        prompt = (
            "You are writing a STORM-style hierarchical outline for a research article.\n"
            "Do not write the article. Produce an outline only.\n\n"
            f"Topic: {topic}\n"
            f"Perspectives:\n{perspective_lines}\n\n"
            "Return ONLY valid JSON:\n"
            '{"sections":[{"name":"...","brief":"...","children":[{"name":"...","brief":"...","children":[]}]}]}\n'
        )
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, "content") else str(response)
            parsed = _parse_json_block(content)
            sections = parsed.get("sections") if isinstance(parsed, dict) else None
            if isinstance(sections, list) and sections:
                return self._normalize_sections(sections)
        except Exception as exc:
            logger.warning("LLM outline draft failed; using heuristics: %s", exc)
        return self._heuristic_outline(topic, perspectives)

    def _refine_outline(
        self,
        topic: str,
        draft: list[OutlineSection],
        session: Any,
    ) -> list[OutlineSection]:
        if isinstance(self.llm, FakeLLM):
            return self._heuristic_refine(draft, session)

        dossier_bits: list[str] = []
        for convo in session.conversations[:8]:
            for turn in convo.turns[:6]:
                dossier_bits.append(f"[{turn.role}] {turn.content[:240]}")
        dossier = "\n".join(dossier_bits[:40])
        draft_json = json.dumps([s.to_dict() for s in draft], ensure_ascii=False)

        prompt = (
            "Refine this STORM outline using evidence and open questions from research conversations.\n"
            "Keep hierarchy. Add missing sections suggested by unresolved gaps.\n"
            "Never invent citations.\n\n"
            f"Topic: {topic}\n"
            f"Draft outline JSON:\n{draft_json}\n\n"
            f"Conversation dossier excerpts:\n{dossier}\n\n"
            "Return ONLY valid JSON with key 'sections' in the same schema as the draft.\n"
        )
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, "content") else str(response)
            parsed = _parse_json_block(content)
            sections = parsed.get("sections") if isinstance(parsed, dict) else None
            if isinstance(sections, list) and sections:
                return self._normalize_sections(sections)
        except Exception as exc:
            logger.warning("LLM outline refine failed; using heuristics: %s", exc)
        return self._heuristic_refine(draft, session)

    @staticmethod
    def _heuristic_outline(topic: str, perspectives: list[Any]) -> list[OutlineSection]:
        perspective_children = [
            OutlineSection(
                name=p.label,
                brief=p.why_it_matters or p.description,
            )
            for p in perspectives[:8]
        ]
        return [
            OutlineSection(
                name="Introduction",
                brief=f"Motivate the problem and define the scope of '{topic}'.",
                children=[
                    OutlineSection(name="Problem statement", brief="What is being researched and why now."),
                    OutlineSection(name="Ambiguities and assumptions", brief="Terms and assumptions that need clarification."),
                ],
            ),
            OutlineSection(
                name="Background and related work",
                brief="Situate the topic in prior literature without inventing citations.",
            ),
            OutlineSection(
                name="Multi-perspective analysis",
                brief="Synthesize findings across discovered perspectives.",
                children=perspective_children,
            ),
            OutlineSection(
                name="Knowledge gaps",
                brief="Unanswered questions, conflicts, and missing evidence.",
            ),
            OutlineSection(
                name="Research roadmap",
                brief="Prioritized next studies, datasets, and experiments.",
            ),
            OutlineSection(
                name="Conclusion",
                brief="Summarize open problems and recommended next retrievals.",
            ),
        ]

    @staticmethod
    def _heuristic_refine(draft: list[OutlineSection], session: Any) -> list[OutlineSection]:
        # Attach open questions from expert missing_evidence into Knowledge gaps children.
        unknowns: list[str] = []
        for convo in session.conversations:
            for turn in convo.turns:
                if turn.role == "expert":
                    unknowns.extend(turn.missing_evidence or [])
        unique = []
        for item in unknowns:
            if item and item not in unique:
                unique.append(item)
        if not unique:
            return draft

        refined = [OutlineSection(name=s.name, brief=s.brief, children=list(s.children)) for s in draft]
        for section in refined:
            if section.name.lower().startswith("knowledge"):
                section.children = [
                    OutlineSection(name=f"Gap: {u[:80]}", brief=u) for u in unique[:6]
                ]
                break
        return refined

    @classmethod
    def _normalize_sections(cls, items: list[Any]) -> list[OutlineSection]:
        sections: list[OutlineSection] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").strip()
            if not name:
                continue
            children_raw = item.get("children") or []
            children = cls._normalize_sections(children_raw) if isinstance(children_raw, list) else []
            sections.append(
                OutlineSection(
                    name=name,
                    brief=str(item.get("brief") or "").strip(),
                    children=children,
                )
            )
        return sections or [
            OutlineSection(name="Introduction", brief="Topic overview"),
            OutlineSection(name="Analysis", brief="Multi-perspective findings"),
            OutlineSection(name="Open questions", brief="Gaps and next steps"),
        ]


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
