from __future__ import annotations

"""WritingAgent — Phase 3.3 outline mode.

Given a topic, optional claims, and a StyleBlueprint, produces a PaperBlueprint:
a structured list of SectionBrief objects that describes what each section should say.
"""

import json
import logging
import uuid
from typing import Any

from app.agents.base import AgentContext, AgentResult, BaseAgent
from app.agents.llm import FakeLLM
from app.services.blueprint_store import (
    PaperBlueprint,
    PaperBlueprintStore,
    SectionBrief,
    StyleBlueprint,
    paper_blueprint_store,
)

logger = logging.getLogger(__name__)

# Default section names used when no style blueprint is available.
_DEFAULT_SECTIONS = [
    "Abstract",
    "Introduction",
    "Related Work",
    "Method",
    "Experiments",
    "Discussion",
    "Conclusion",
]

# Approximate word targets per section (used in heuristic mode).
_WORD_TARGETS: dict[str, int] = {
    "Abstract": 200,
    "Introduction": 600,
    "Related Work": 500,
    "Method": 800,
    "Experiments": 700,
    "Discussion": 400,
    "Conclusion": 300,
}


class WritingAgent(BaseAgent):
    """Turn a topic + style blueprint into a structured paper outline.

    Context keys
    ------------
    topic            : str   — paper topic / research question (required)
    claims           : list[str]  — key claims / contributions (optional)
    target_venue     : str   — conference or journal (optional)
    style_blueprint  : dict  — serialised StyleBlueprint (optional but recommended)
    author_name      : str   — carried through for attribution
    style_blueprint_id : str
    store            : PaperBlueprintStore (injected; falls back to singleton)
    """

    name = "writing_agent"
    role = "Academic Paper Outliner"
    goal = "Produce a structured paper outline aligned with an author's writing style."

    def __init__(self, llm=None, store: PaperBlueprintStore | None = None) -> None:
        super().__init__(llm=llm)
        self.store = store or paper_blueprint_store

    # ------------------------------------------------------------------ #
    # Public                                                               #
    # ------------------------------------------------------------------ #

    def run(self, context: AgentContext) -> AgentResult:
        topic: str = context.get("topic") or context.query or ""
        if not topic.strip():
            raise ValueError("'topic' is required to generate a paper blueprint.")

        claims: list[str] = context.get("claims") or []
        target_venue: str = context.get("target_venue") or ""
        author_name: str = context.get("author_name") or ""
        style_blueprint_id: str = context.get("style_blueprint_id") or ""
        style_bp_dict: dict[str, Any] = context.get("style_blueprint") or {}

        sections = self._outline(
            topic=topic,
            claims=claims,
            target_venue=target_venue,
            style_bp=style_bp_dict,
        )

        paper_bp = self.store.create(
            PaperBlueprint(
                id=str(uuid.uuid4()),
                style_blueprint_id=style_blueprint_id,
                author_name=author_name,
                topic=topic,
                claims=claims,
                target_venue=target_venue,
                sections=sections,
                metadata={
                    "llm_used": not isinstance(self.llm, FakeLLM),
                    "section_count": len(sections),
                },
            )
        )

        return AgentResult(
            agent_name=self.name,
            output={
                "blueprint_id": paper_bp.id,
                "blueprint": _paper_bp_to_dict(paper_bp),
            },
            metadata={"section_count": len(sections)},
        )

    # ------------------------------------------------------------------ #
    # Outline generation                                                   #
    # ------------------------------------------------------------------ #

    def _outline(
        self,
        topic: str,
        claims: list[str],
        target_venue: str,
        style_bp: dict[str, Any],
    ) -> list[SectionBrief]:
        if isinstance(self.llm, FakeLLM):
            return self._heuristic_outline(topic, claims, style_bp)

        prompt = self._build_prompt(topic, claims, target_venue, style_bp)
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, "content") else str(response)
            parsed = _parse_sections_json(content)
            if parsed:
                return parsed
        except Exception as exc:
            logger.warning("LLM outline generation failed; using heuristics: %s", exc)

        return self._heuristic_outline(topic, claims, style_bp)

    @staticmethod
    def _build_prompt(
        topic: str,
        claims: list[str],
        target_venue: str,
        style_bp: dict[str, Any],
    ) -> str:
        claims_block = ""
        if claims:
            claims_block = "Key claims / contributions:\n" + "\n".join(f"- {c}" for c in claims) + "\n\n"

        venue_line = f"Target venue: {target_venue}\n\n" if target_venue else ""

        style_block = ""
        if style_bp:
            style_block = (
                "Author style blueprint:\n"
                f"- Section patterns: {'; '.join(style_bp.get('section_patterns', []))}\n"
                f"- Tone: {style_bp.get('tone', '')}\n"
                f"- Contribution framing: {style_bp.get('contribution_framing', '')}\n"
                f"- Citation style: {style_bp.get('citation_style_notes', '')}\n\n"
            )

        return (
            "You are an expert academic writing coach.\n"
            f"Generate a detailed paper outline for the following topic:\n\n"
            f"Topic: {topic}\n\n"
            f"{claims_block}"
            f"{venue_line}"
            f"{style_block}"
            "Return ONLY valid JSON — a list of section objects:\n"
            '[\n'
            '  {"name": "Abstract", "brief": "one sentence describing what this section covers", "word_target": 200},\n'
            '  {"name": "Introduction", "brief": "...", "word_target": 600},\n'
            '  ...\n'
            ']\n'
            "Include 5–8 sections. Each brief should be 1–3 sentences describing the section's specific content "
            "for this paper. No extra text outside the JSON array."
        )

    @staticmethod
    def _heuristic_outline(
        topic: str,
        claims: list[str],
        style_bp: dict[str, Any],
    ) -> list[SectionBrief]:
        # Derive section names from style blueprint if available.
        raw_patterns = style_bp.get("section_patterns", [])
        section_names: list[str] = []
        if raw_patterns:
            # Try splitting the first pattern on → or commas.
            pattern = raw_patterns[0]
            for sep in (" → ", " -> ", ",", ";"):
                if sep in pattern:
                    section_names = [s.strip() for s in pattern.split(sep) if s.strip()]
                    break
        if not section_names:
            section_names = _DEFAULT_SECTIONS

        tone_hint = style_bp.get("tone", "")
        framing_hint = style_bp.get("contribution_framing", "")
        claim_line = "; ".join(claims[:3]) if claims else "novel findings and methodology"

        briefs: dict[str, str] = {
            "Abstract": f"Summarise the motivation, approach, and key results for '{topic}'.",
            "Introduction": (
                f"State the problem and research gap addressed by '{topic}'. "
                f"{framing_hint or 'Frame contributions as a numbered list.'}"
            ),
            "Related Work": f"Survey prior work relevant to '{topic}'; highlight what is missing.",
            "Method": f"Describe the proposed approach for '{topic}' in detail: {claim_line}.",
            "Experiments": f"Evaluate the method on relevant benchmarks; compare with baselines.",
            "Discussion": f"Analyse results, limitations, and implications for '{topic}'.",
            "Conclusion": f"Summarise contributions and suggest future directions.",
            "Background": f"Introduce foundational concepts and notation needed for '{topic}'.",
            "Evaluation": f"Present quantitative and qualitative results for '{topic}'.",
            "Results": f"Report experimental outcomes and compare against baselines.",
        }

        sections: list[SectionBrief] = []
        for name in section_names:
            brief = briefs.get(name, f"Cover the {name} aspect of '{topic}'.")
            if tone_hint and name == "Introduction":
                brief += f" Tone: {tone_hint}."
            sections.append(
                SectionBrief(
                    name=name,
                    brief=brief,
                    word_target=_WORD_TARGETS.get(name, 400),
                )
            )
        return sections


# ---------------------------------------------------------------------- #
# Helpers                                                                 #
# ---------------------------------------------------------------------- #

def _parse_sections_json(content: str) -> list[SectionBrief] | None:
    text = content.strip()
    start = text.find("[")
    end = text.rfind("]")
    if start == -1 or end <= start:
        return None
    try:
        raw = json.loads(text[start: end + 1])
        if not isinstance(raw, list):
            return None
        sections: list[SectionBrief] = []
        for item in raw:
            if not isinstance(item, dict) or not item.get("name"):
                continue
            sections.append(
                SectionBrief(
                    name=str(item["name"]),
                    brief=str(item.get("brief", "")),
                    word_target=int(item.get("word_target", 400)),
                )
            )
        return sections if sections else None
    except (json.JSONDecodeError, ValueError):
        return None


def _paper_bp_to_dict(bp: PaperBlueprint) -> dict[str, Any]:
    return {
        "id": bp.id,
        "style_blueprint_id": bp.style_blueprint_id,
        "author_name": bp.author_name,
        "topic": bp.topic,
        "claims": bp.claims,
        "target_venue": bp.target_venue,
        "sections": [
            {"name": s.name, "brief": s.brief, "word_target": s.word_target}
            for s in bp.sections
        ],
        "metadata": bp.metadata,
    }
