from __future__ import annotations

"""WritingAgent — Phase 3.3/3.4 writing support.

Given a topic, optional claims, and a StyleBlueprint, produces a PaperBlueprint.
Also supports section drafting and revision for guided writing.
"""

import json
import logging
import re
import uuid
from collections.abc import Iterator
from typing import Any

from app.agents.base import AgentContext, AgentResult, BaseAgent
from app.agents.llm import FakeLLM
from app.services.blueprint_store import (
    PaperBlueprint,
    PaperBlueprintStore,
    ReferencePaper,
    SectionBrief,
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

# Max references passed to draft/revise prompts for a single section.
MAX_SECTION_REFS = 5

# Title keywords that boost relevance for common section types.
_SECTION_TITLE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "related work": ("survey", "review", "prior", "baseline", "comparison", "related"),
    "background": ("survey", "overview", "introduction", "foundation"),
    "method": ("method", "architecture", "model", "approach", "algorithm", "framework", "network"),
    "methods": ("method", "architecture", "model", "approach", "algorithm", "framework"),
    "experiments": ("experiment", "evaluation", "benchmark", "dataset", "empirical"),
    "evaluation": ("experiment", "evaluation", "benchmark", "dataset", "empirical"),
    "results": ("result", "evaluation", "benchmark", "performance", "accuracy"),
    "discussion": ("analysis", "limitation", "implication"),
    "introduction": ("problem", "motivation", "gap"),
}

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
        reference_papers = [
            ReferencePaper(
                paper_id=paper.get("paper_id", ""),
                title=paper.get("title", ""),
                authors=paper.get("authors") or [],
                year=paper.get("year"),
                url=paper.get("url"),
            )
            for paper in (context.get("reference_papers") or [])
        ]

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
                reference_papers=reference_papers,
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

    def draft_section_stream(self, context: AgentContext) -> Iterator[str]:
        section_name: str = context.get("section_name") or ""
        if not section_name.strip():
            raise ValueError("'section_name' is required to draft a section.")

        topic: str = context.get("topic") or context.query or ""
        if not topic.strip():
            raise ValueError("'topic' is required to draft a section.")

        section_brief: str = context.get("section_brief") or ""
        style_bp: dict[str, Any] = context.get("style_blueprint") or {}
        claims: list[str] = context.get("claims") or []
        existing_text: str = context.get("existing_text") or ""
        references: list[dict[str, Any]] = context.get("reference_papers") or []

        if isinstance(self.llm, FakeLLM):
            text = self._heuristic_draft(
                topic=topic,
                section_name=section_name,
                section_brief=section_brief,
                claims=claims,
                style_bp=style_bp,
                existing_text=existing_text,
                references=references,
            )
            yield from _chunk_text(text)
            return

        prompt = self._build_section_draft_prompt(
            topic=topic,
            section_name=section_name,
            section_brief=section_brief,
            claims=claims,
            style_bp=style_bp,
            existing_text=existing_text,
            references=references,
        )
        try:
            for chunk in self.llm.stream(prompt):
                content = chunk.content if hasattr(chunk, "content") else str(chunk)
                if content:
                    yield content
            return
        except Exception as exc:
            logger.warning("LLM section drafting failed; using heuristic fallback: %s", exc)

        text = self._heuristic_draft(
            topic=topic,
            section_name=section_name,
            section_brief=section_brief,
            claims=claims,
            style_bp=style_bp,
            existing_text=existing_text,
            references=references,
        )
        yield from _chunk_text(text)

    def revise_section_stream(self, context: AgentContext) -> Iterator[str]:
        section_name: str = context.get("section_name") or ""
        draft_text: str = context.get("draft_text") or ""
        feedback: str = context.get("feedback") or ""
        topic: str = context.get("topic") or context.query or ""
        style_bp: dict[str, Any] = context.get("style_blueprint") or {}
        references: list[dict[str, Any]] = context.get("reference_papers") or []

        if not section_name.strip():
            raise ValueError("'section_name' is required to revise a section.")
        if not draft_text.strip():
            raise ValueError("'draft_text' is required to revise a section.")
        if not feedback.strip():
            raise ValueError("'feedback' is required to revise a section.")

        if isinstance(self.llm, FakeLLM):
            text = self._heuristic_revision(section_name, draft_text, feedback, topic, style_bp, references)
            yield from _chunk_text(text)
            return

        prompt = self._build_revision_prompt(
            section_name=section_name,
            draft_text=draft_text,
            feedback=feedback,
            topic=topic,
            style_bp=style_bp,
            references=references,
        )
        try:
            for chunk in self.llm.stream(prompt):
                content = chunk.content if hasattr(chunk, "content") else str(chunk)
                if content:
                    yield content
            return
        except Exception as exc:
            logger.warning("LLM revision failed; using heuristic fallback: %s", exc)

        text = self._heuristic_revision(section_name, draft_text, feedback, topic, style_bp, references)
        yield from _chunk_text(text)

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
    def _build_section_draft_prompt(
        topic: str,
        section_name: str,
        section_brief: str,
        claims: list[str],
        style_bp: dict[str, Any],
        existing_text: str,
        references: list[dict[str, Any]],
    ) -> str:
        claims_block = "\n".join(f"- {c}" for c in claims) if claims else "- No explicit claims provided"
        style_block = (
            f"Tone: {style_bp.get('tone', '')}\n"
            f"Contribution framing: {style_bp.get('contribution_framing', '')}\n"
            f"Sample phrases: {', '.join(style_bp.get('sample_phrases', [])[:4])}\n"
            if style_bp
            else ""
        )
        references_block = ""
        citation_instruction = (
            "Do not invent citation markers; no reference list was provided for this section."
        )
        if references:
            references_block = "Allowed references:\n" + "\n".join(
                f"[{idx + 1}] {paper.get('authors', ['Unknown'])[0]} et al. "
                f"\"{paper.get('title', 'Untitled')}\" ({paper.get('year') or 'n.d.'})"
                for idx, paper in enumerate(references[:10])
            ) + "\n\n"
            citation_instruction = (
                "Use inline numeric citation markers like [1], [2] only from the allowed references list above."
            )
        existing_block = f"\nExisting text to continue from:\n{existing_text}\n" if existing_text else ""
        return (
            "You are drafting one section of an academic paper.\n"
            f"Topic: {topic}\n"
            f"Section: {section_name}\n"
            f"Section brief: {section_brief}\n"
            f"Claims:\n{claims_block}\n"
            f"{style_block}"
            f"{references_block}"
            f"{existing_block}\n"
            "Write a polished section draft in plain text only. Keep it coherent, specific, and aligned with the section brief. "
            f"{citation_instruction}"
        )

    @staticmethod
    def _build_revision_prompt(
        section_name: str,
        draft_text: str,
        feedback: str,
        topic: str,
        style_bp: dict[str, Any],
        references: list[dict[str, Any]],
    ) -> str:
        style_block = f"Tone: {style_bp.get('tone', '')}\n" if style_bp else ""
        references_block = ""
        citation_instruction = (
            "Do not invent new citation markers; no reference list was provided."
        )
        if references:
            references_block = "Allowed references:\n" + "\n".join(
                f"[{idx + 1}] {paper.get('title', 'Untitled')}"
                for idx, paper in enumerate(references[:10])
            ) + "\n"
            citation_instruction = (
                "Preserve valid inline citations such as [1], [2] and only cite from the allowed references."
            )
        return (
            "You are revising an academic paper section.\n"
            f"Topic: {topic}\n"
            f"Section: {section_name}\n"
            f"{style_block}"
            f"{references_block}"
            f"Current draft:\n{draft_text}\n\n"
            f"Revision feedback:\n{feedback}\n\n"
            f"Return the improved section in plain text only. {citation_instruction}"
        )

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

    @staticmethod
    def _heuristic_draft(
        topic: str,
        section_name: str,
        section_brief: str,
        claims: list[str],
        style_bp: dict[str, Any],
        existing_text: str = "",
        references: list[dict[str, Any]] | None = None,
    ) -> str:
        tone = style_bp.get("tone", "formal and evidence-driven")
        sample_phrase = (style_bp.get("sample_phrases") or ["We propose"])[0]
        claim_sentence = ""
        if claims:
            claim_sentence = " Key contributions include " + "; ".join(claims[:3]) + "."
        citation_hint = ""
        if references:
            cited_numbers = ", ".join(f"[{idx + 1}]" for idx, _ in enumerate(references[:2]))
            citation_hint = f" This section should ground its claims in prior work {cited_numbers}."

        lead = existing_text.strip()
        if lead:
            lead += "\n\n"

        return (
            f"{lead}{sample_phrase} a study on {topic}. "
            f"This {section_name.lower()} focuses on {section_brief or f'the main ideas behind {topic}'}. "
            f"The writing should remain {tone}.{claim_sentence}{citation_hint} "
            f"It should connect the problem motivation, the methodological choices, and the expected empirical evidence in a clear research narrative."
        )

    @staticmethod
    def _heuristic_revision(
        section_name: str,
        draft_text: str,
        feedback: str,
        topic: str,
        style_bp: dict[str, Any],
        references: list[dict[str, Any]] | None = None,
    ) -> str:
        tone = style_bp.get("tone", "formal and clear")
        citation_hint = ""
        if references:
            citation_hint = " Preserve the inline citation markers already present and add new ones only when supported by the allowed references."
        return (
            f"{draft_text.strip()}\n\n"
            f"[Revision applied for {section_name} in '{topic}': {feedback}. "
            f"The updated wording should remain {tone} while improving clarity, specificity, and argumentative flow.{citation_hint}]"
        )


# ---------------------------------------------------------------------- #
# Helpers                                                                 #
# ---------------------------------------------------------------------- #

def _tokenize(text: str) -> set[str]:
    return {token.lower() for token in re.findall(r"[a-zA-Z]{3,}", text or "")}


def select_relevant_references(
    references: list[dict[str, Any]],
    *,
    topic: str,
    section_name: str,
    section_brief: str = "",
    max_refs: int = MAX_SECTION_REFS,
) -> list[dict[str, Any]]:
    """Rank corpus references by section/topic relevance and return the top subset."""
    if not references:
        return []

    topic_tokens = _tokenize(topic)
    brief_tokens = _tokenize(section_brief)
    section_key = (section_name or "").strip().lower()
    section_keywords = _SECTION_TITLE_KEYWORDS.get(section_key, ())

    scored: list[tuple[float, int, dict[str, Any]]] = []
    for index, paper in enumerate(references):
        title = paper.get("title") or ""
        title_lower = title.lower()
        title_tokens = _tokenize(title)

        score = 0.0
        score += 2.0 * len(topic_tokens & title_tokens)
        score += 1.5 * len(brief_tokens & title_tokens)
        for keyword in section_keywords:
            if keyword in title_lower:
                score += 3.0
        for token in brief_tokens:
            if len(token) >= 5 and token in title_lower:
                score += 2.5
        if section_key in {"related work", "background"}:
            score += 0.5

        scored.append((score, index, paper))

    scored.sort(key=lambda item: (-item[0], item[1]))
    return [paper for _, _, paper in scored[:max_refs]]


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
        "reference_papers": [
            {
                "paper_id": paper.paper_id,
                "title": paper.title,
                "authors": paper.authors,
                "year": paper.year,
                "url": paper.url,
            }
            for paper in bp.reference_papers
        ],
        "metadata": bp.metadata,
    }


def _chunk_text(text: str, pieces: int = 4) -> Iterator[str]:
    if not text:
        return
    chunk_size = max(1, len(text) // pieces)
    for i in range(0, len(text), chunk_size):
        yield text[i:i + chunk_size]
