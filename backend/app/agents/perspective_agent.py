from __future__ import annotations

"""PerspectiveAgent — STORM Phase 1–2: research goal + multi-perspective discovery."""

import json
import logging
import re
import uuid
from typing import Any

from app.agents.base import AgentContext, AgentResult, BaseAgent
from app.agents.llm import FakeLLM
from app.services.storm_store import Perspective, StormStore, storm_store

logger = logging.getLogger(__name__)

_DEFAULT_PERSPECTIVES: list[dict[str, str]] = [
    {
        "label": "Technical / Methods",
        "description": "Algorithms, architectures, implementation choices, and evaluation metrics.",
        "why_it_matters": "Method design determines what claims can be supported and reproduced.",
        "expert_persona": "Senior ML systems researcher focused on rigorous experimental methodology",
    },
    {
        "label": "Theoretical",
        "description": "Formal foundations, assumptions, guarantees, and limits of existing theory.",
        "why_it_matters": "Theory clarifies when results generalize beyond a single benchmark.",
        "expert_persona": "Theoretical computer scientist specializing in learning theory",
    },
    {
        "label": "Practical / Applied",
        "description": "Real-world deployment constraints, usability, and integration into workflows.",
        "why_it_matters": "Lab results often fail under production constraints and data drift.",
        "expert_persona": "Applied research engineer with production ML experience",
    },
    {
        "label": "Economic",
        "description": "Cost, compute budgets, incentives, and resource trade-offs.",
        "why_it_matters": "Feasibility and adoption depend on cost-effectiveness at scale.",
        "expert_persona": "Research economist studying compute markets and AI productivity",
    },
    {
        "label": "Ethical",
        "description": "Fairness, consent, dual-use risks, and societal impact.",
        "why_it_matters": "Overlooked ethical failure modes can invalidate research impact.",
        "expert_persona": "AI ethics researcher specializing in responsible research practice",
    },
    {
        "label": "Security & Robustness",
        "description": "Adversarial threats, privacy leakage, reliability under attack or noise.",
        "why_it_matters": "Security flaws can make otherwise strong methods unsafe to deploy.",
        "expert_persona": "Security researcher focused on ML robustness and privacy",
    },
    {
        "label": "Historical / Prior Art",
        "description": "Lineage of ideas, earlier attempts, and how the framing evolved.",
        "why_it_matters": "Avoids reinventing known approaches and situates novelty claims.",
        "expert_persona": "Historian of science and technology with CS survey expertise",
    },
    {
        "label": "Legal / Policy",
        "description": "Regulation, IP, compliance, and governance constraints.",
        "why_it_matters": "Legal constraints shape what research can be published or commercialized.",
        "expert_persona": "Technology policy analyst specializing in AI governance",
    },
    {
        "label": "Environmental",
        "description": "Energy use, carbon cost, and sustainability of proposed approaches.",
        "why_it_matters": "Environmental cost is increasingly a first-class research constraint.",
        "expert_persona": "Sustainability researcher measuring compute and energy footprints",
    },
    {
        "label": "Evaluation Critique",
        "description": "Benchmark validity, leakage, statistical rigor, and reporting standards.",
        "why_it_matters": "Weak evaluation can inflate claims and mislead the research roadmap.",
        "expert_persona": "Meta-science researcher specializing in evaluation methodology",
    },
]


class PerspectiveAgent(BaseAgent):
    """Discover research perspectives for a topic (Stanford STORM-style).

    Context keys
    ------------
    topic             : str
    max_perspectives  : int (5–10)
    session_id        : str | None
    store             : StormStore (optional)
    """

    name = "perspective_agent"
    role = "STORM Perspective Discoverer"
    goal = (
        "Understand the research goal and identify diverse perspectives that should "
        "guide multi-viewpoint question asking before drafting answers."
    )
    backstory = (
        "You are a STORM research planner. You do not answer the user's question. "
        "You clarify goals, surface assumptions, and discover complementary research perspectives."
    )

    def __init__(self, llm=None, store: StormStore | None = None) -> None:
        super().__init__(llm=llm)
        self.store = store or storm_store

    def run(self, context: AgentContext) -> AgentResult:
        topic = (context.get("topic") or context.query or "").strip()
        if not topic:
            raise ValueError("'topic' is required for perspective discovery.")

        max_perspectives = int(context.get("max_perspectives", 7))
        max_perspectives = max(5, min(10, max_perspectives))
        session_id = context.get("session_id")

        research_goal = self._understand_goal(topic)
        perspectives = self._discover_perspectives(topic, research_goal, max_perspectives)

        session = self.store.get(session_id) if session_id else None
        if session is None:
            session = self.store.create_session(topic, session_id=session_id)
        else:
            session.topic = topic

        session.research_goal = research_goal
        session.perspectives = perspectives
        self.store.save(session)

        return AgentResult(
            agent_name=self.name,
            output={
                "session_id": session.id,
                "research_goal": research_goal,
                "perspectives": [p.to_dict() for p in perspectives],
            },
            metadata={
                "perspective_count": len(perspectives),
                "llm_used": not isinstance(self.llm, FakeLLM),
            },
        )

    def _understand_goal(self, topic: str) -> dict[str, Any]:
        if isinstance(self.llm, FakeLLM):
            return self._heuristic_goal(topic)

        prompt = (
            "You are a STORM research planner. Analyze the research request.\n"
            "Do NOT answer the research question. Clarify the goal only.\n\n"
            f"User request: {topic}\n\n"
            "Return ONLY valid JSON with keys:\n"
            "{\n"
            '  "topic": "normalized topic statement",\n'
            '  "domain": "research domain",\n'
            '  "intended_outcome": "what success looks like (survey, experiment plan, etc.)",\n'
            '  "assumptions": ["assumption 1", "..."],\n'
            '  "ambiguous_terms": ["term 1", "..."],\n'
            '  "confidence": "high|medium|low"\n'
            "}\n"
        )
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, "content") else str(response)
            parsed = _parse_json_block(content)
            if parsed and isinstance(parsed.get("assumptions"), list):
                return {
                    "topic": str(parsed.get("topic") or topic),
                    "domain": str(parsed.get("domain") or ""),
                    "intended_outcome": str(parsed.get("intended_outcome") or ""),
                    "assumptions": [str(a) for a in parsed.get("assumptions", [])][:8],
                    "ambiguous_terms": [str(t) for t in parsed.get("ambiguous_terms", [])][:8],
                    "confidence": _normalize_confidence(parsed.get("confidence")),
                }
        except Exception as exc:
            logger.warning("LLM research-goal analysis failed; using heuristics: %s", exc)

        return self._heuristic_goal(topic)

    def _discover_perspectives(
        self,
        topic: str,
        research_goal: dict[str, Any],
        max_perspectives: int,
    ) -> list[Perspective]:
        if isinstance(self.llm, FakeLLM):
            return self._heuristic_perspectives(topic, max_perspectives)

        prompt = (
            "You are implementing Stanford STORM perspective discovery.\n"
            "Identify diverse research perspectives for exploring the topic.\n"
            "Do NOT write an article or answer. Focus on viewpoints to investigate.\n\n"
            f"Topic: {topic}\n"
            f"Domain: {research_goal.get('domain', '')}\n"
            f"Intended outcome: {research_goal.get('intended_outcome', '')}\n\n"
            f"Return ONLY valid JSON with a 'perspectives' array of {max_perspectives} items.\n"
            "Each item must have:\n"
            "{\n"
            '  "label": "short perspective name",\n'
            '  "description": "what this perspective investigates",\n'
            '  "why_it_matters": "why this lens is important",\n'
            '  "expert_persona": "one-line expert identity",\n'
            '  "priority": 1\n'
            "}\n"
            "Cover complementary lenses (technical, theoretical, practical, ethical, etc.).\n"
        )
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, "content") else str(response)
            parsed = _parse_json_block(content)
            items = parsed.get("perspectives") if isinstance(parsed, dict) else None
            if isinstance(items, list) and items:
                return self._normalize_perspective_list(items, max_perspectives)
        except Exception as exc:
            logger.warning("LLM perspective discovery failed; using heuristics: %s", exc)

        return self._heuristic_perspectives(topic, max_perspectives)

    @staticmethod
    def _heuristic_goal(topic: str) -> dict[str, Any]:
        lower = topic.lower()
        domain = "general research"
        if any(k in lower for k in ("llm", "language model", "nlp", "retrieval", "rag")):
            domain = "natural language processing / machine learning"
        elif any(k in lower for k in ("climate", "carbon", "energy")):
            domain = "environmental science / sustainability"
        elif any(k in lower for k in ("health", "medical", "clinical", "drug")):
            domain = "biomedical / health research"
        elif any(k in lower for k in ("security", "privacy", "attack", "adversarial")):
            domain = "security and privacy"

        ambiguous = []
        for term in ("better", "optimal", "efficient", "safe", "fair", "state-of-the-art", "sota"):
            if term in lower:
                ambiguous.append(term)

        assumptions = [
            "Academic literature is the primary evidence source for this investigation.",
            "The topic is researchable with currently published papers and abstracts.",
        ]
        if "?" in topic:
            assumptions.append("The user wants a research plan rather than a direct answer.")

        return {
            "topic": topic,
            "domain": domain,
            "intended_outcome": (
                "A multi-perspective research dossier with knowledge gaps and a prioritized roadmap"
            ),
            "assumptions": assumptions,
            "ambiguous_terms": ambiguous or ["scope of the topic", "success criteria"],
            "confidence": "medium",
        }

    @staticmethod
    def _heuristic_perspectives(topic: str, max_perspectives: int) -> list[Perspective]:
        selected = _DEFAULT_PERSPECTIVES[:max_perspectives]
        # Prefer security/env/legal when topic cues match.
        lower = topic.lower()
        boosted: list[dict[str, str]] = []
        remaining = list(_DEFAULT_PERSPECTIVES)
        cue_map = [
            (("ethic", "fair", "bias"), "Ethical"),
            (("security", "privacy", "attack", "adversarial"), "Security & Robustness"),
            (("law", "legal", "policy", "regulation"), "Legal / Policy"),
            (("climate", "carbon", "energy", "sustainab"), "Environmental"),
            (("cost", "economic", "market", "pricing"), "Economic"),
        ]
        for cues, label in cue_map:
            if any(c in lower for c in cues):
                for item in remaining:
                    if item["label"] == label and item not in boosted:
                        boosted.append(item)
                        break
        for item in remaining:
            if item not in boosted:
                boosted.append(item)
        selected = boosted[:max_perspectives]

        perspectives: list[Perspective] = []
        for idx, item in enumerate(selected, 1):
            perspectives.append(
                Perspective(
                    id=str(uuid.uuid4()),
                    label=item["label"],
                    description=f"{item['description']} Applied to: {topic}",
                    why_it_matters=item["why_it_matters"],
                    priority=idx,
                    expert_persona=item["expert_persona"],
                )
            )
        return perspectives

    @staticmethod
    def _normalize_perspective_list(items: list[Any], max_perspectives: int) -> list[Perspective]:
        perspectives: list[Perspective] = []
        for idx, item in enumerate(items[:max_perspectives], 1):
            if not isinstance(item, dict):
                continue
            label = str(item.get("label") or f"Perspective {idx}").strip()
            if not label:
                continue
            perspectives.append(
                Perspective(
                    id=str(uuid.uuid4()),
                    label=label,
                    description=str(item.get("description") or "").strip(),
                    why_it_matters=str(item.get("why_it_matters") or "").strip(),
                    priority=int(item.get("priority") or idx),
                    expert_persona=str(item.get("expert_persona") or f"Expert on {label}").strip(),
                )
            )
        if len(perspectives) < 5:
            return PerspectiveAgent._heuristic_perspectives(
                perspectives[0].description if perspectives else "research topic",
                max_perspectives,
            )
        return perspectives


def _parse_json_block(content: str) -> dict[str, Any] | None:
    text = content.strip()
    # Prefer fenced JSON if present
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
