from __future__ import annotations

import json
import logging
import uuid
from collections import Counter
from typing import Any

from app.agents.base import AgentContext, AgentResult, BaseAgent
from app.agents.llm import FakeLLM
from app.services.blueprint_store import (
    BlueprintStore,
    ReferencePaper,
    StyleBlueprint,
    blueprint_store,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------- #
# Paper dict shape expected as input                                      #
# {title, abstract, authors, categories, paper_id/id, ...}               #
# ---------------------------------------------------------------------- #


class StyleBlueprintAgent(BaseAgent):
    """Analyse a set of papers and extract an author style blueprint.

    Context keys
    ------------
    author_id    : str   canonical author id (openalex:… / s2:…)
    author_name  : str
    papers       : list[dict]  — title + abstract + categories at minimum
    store        : BlueprintStore  (injected; falls back to global singleton)
    """

    name = "style_blueprint_agent"
    role = "Academic Style Analyst"
    goal = "Extract the writing patterns, tone, and structure of a researcher from their papers."

    def __init__(self, llm=None, store: BlueprintStore | None = None) -> None:
        super().__init__(llm=llm)
        self.store = store or blueprint_store

    # ------------------------------------------------------------------ #
    # Public                                                               #
    # ------------------------------------------------------------------ #

    def run(self, context: AgentContext) -> AgentResult:
        author_id: str = context.get("author_id", "")
        author_name: str = context.get("author_name") or context.query or ""
        papers: list[dict[str, Any]] = context.get("papers", [])

        if not papers:
            raise ValueError("At least one paper is required to build a style blueprint.")

        paper_ids = [p.get("paper_id") or p.get("id") or f"unknown:{i}" for i, p in enumerate(papers)]
        reference_papers = [
            ReferencePaper(
                paper_id=p.get("paper_id") or p.get("id") or f"unknown:{i}",
                title=p.get("title", ""),
                authors=p.get("authors") or [],
                year=p.get("year"),
                url=p.get("url"),
            )
            for i, p in enumerate(papers)
        ]

        analysis = self._analyse(author_name=author_name, papers=papers)

        blueprint = self.store.create(
            StyleBlueprint(
                id=str(uuid.uuid4()),
                author_id=author_id,
                author_name=author_name,
                paper_ids=paper_ids,
                section_patterns=analysis["section_patterns"],
                tone=analysis["tone"],
                contribution_framing=analysis["contribution_framing"],
                citation_style_notes=analysis["citation_style_notes"],
                sample_phrases=analysis["sample_phrases"],
                keywords=analysis["keywords"],
                reference_papers=reference_papers,
                metadata={"paper_count": len(papers), "llm_used": not isinstance(self.llm, FakeLLM)},
            )
        )

        return AgentResult(
            agent_name=self.name,
            output={"blueprint_id": blueprint.id, "blueprint": self._to_dict(blueprint)},
            metadata={"paper_count": len(papers)},
        )

    # ------------------------------------------------------------------ #
    # Analysis                                                             #
    # ------------------------------------------------------------------ #

    def _analyse(self, author_name: str, papers: list[dict[str, Any]]) -> dict[str, Any]:
        if isinstance(self.llm, FakeLLM):
            return self._heuristic_analysis(author_name, papers)

        prompt = self._build_prompt(author_name, papers)
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, "content") else str(response)
            parsed = _parse_json_block(content)
            if parsed and _valid_analysis(parsed):
                return parsed
        except Exception as exc:
            logger.warning("LLM style analysis failed; falling back to heuristics: %s", exc)

        return self._heuristic_analysis(author_name, papers)

    @staticmethod
    def _build_prompt(author_name: str, papers: list[dict[str, Any]]) -> str:
        lines: list[str] = []
        for idx, paper in enumerate(papers[:15], 1):
            title = paper.get("title", "")
            abstract = (paper.get("abstract") or "")[:600]
            cats = ", ".join((paper.get("categories") or [])[:4])
            lines.append(f"{idx}. Title: {title}\n   Abstract: {abstract}\n   Fields: {cats}")

        papers_block = "\n\n".join(lines)
        return (
            "You are an academic writing analyst.\n"
            f"Analyse the following papers by {author_name} and return a style blueprint.\n\n"
            f"{papers_block}\n\n"
            "Return ONLY valid JSON with exactly these keys:\n"
            "{\n"
            '  "section_patterns": ["pattern 1", "..."],\n'
            '  "tone": "short description of writing tone",\n'
            '  "contribution_framing": "how the author frames contributions",\n'
            '  "citation_style_notes": "notes on citation and comparison style",\n'
            '  "sample_phrases": ["phrase 1", "phrase 2", "..."],\n'
            '  "keywords": ["kw1", "kw2", "..."]\n'
            "}\n"
            "Be specific and evidence-based. No extra text outside the JSON block."
        )

    @staticmethod
    def _heuristic_analysis(author_name: str, papers: list[dict[str, Any]]) -> dict[str, Any]:
        token_counter: Counter[str] = Counter()
        category_counter: Counter[str] = Counter()
        phrase_seeds = [
            "we propose", "we introduce", "we present", "our approach",
            "our method", "in this paper", "we show", "we demonstrate",
        ]
        found_phrases: list[str] = []

        for paper in papers:
            for cat in (paper.get("categories") or []):
                if cat:
                    category_counter[cat] += 1
            combined = f"{paper.get('title', '')} {paper.get('abstract', '')}".lower()
            for phrase in phrase_seeds:
                if phrase in combined and phrase not in found_phrases:
                    found_phrases.append(phrase)
            for word in combined.replace(":", " ").replace("-", " ").split():
                token = word.strip(".,()[]{};:'\"")
                if len(token) >= 5 and token.isalpha():
                    token_counter[token] += 1

        top_cats = [c for c, _ in category_counter.most_common(4)]
        top_keywords = [w for w, _ in token_counter.most_common(10)]

        section_pattern = "Abstract → Introduction → Related Work → Method → Experiments → Conclusion"
        tone = (
            f"Formal, third-person or first-person plural ('we'), "
            f"evidence-driven. Primary fields: {', '.join(top_cats) if top_cats else 'N/A'}."
        )
        contribution_framing = (
            "Contributions are framed as numbered lists in the introduction, "
            "emphasising novelty over prior baselines."
        )
        citation_style = (
            "Substantial related-work section; 3–5 baseline comparisons in experiments."
        )

        return {
            "section_patterns": [section_pattern],
            "tone": tone,
            "contribution_framing": contribution_framing,
            "citation_style_notes": citation_style,
            "sample_phrases": found_phrases[:6] or ["We propose...", "Our main contribution is..."],
            "keywords": top_keywords,
        }

    # ------------------------------------------------------------------ #
    # Serialisation                                                        #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _to_dict(bp: StyleBlueprint) -> dict[str, Any]:
        return {
            "id": bp.id,
            "author_id": bp.author_id,
            "author_name": bp.author_name,
            "paper_ids": bp.paper_ids,
            "section_patterns": bp.section_patterns,
            "tone": bp.tone,
            "contribution_framing": bp.contribution_framing,
            "citation_style_notes": bp.citation_style_notes,
            "sample_phrases": bp.sample_phrases,
            "keywords": bp.keywords,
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


# ---------------------------------------------------------------------- #
# Helpers                                                                 #
# ---------------------------------------------------------------------- #

def _parse_json_block(content: str) -> dict[str, Any] | None:
    text = content.strip()
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        payload = json.loads(text[start: end + 1])
        return payload if isinstance(payload, dict) else None
    except json.JSONDecodeError:
        return None


_REQUIRED_KEYS = {"section_patterns", "tone", "contribution_framing",
                  "citation_style_notes", "sample_phrases", "keywords"}


def _valid_analysis(data: dict[str, Any]) -> bool:
    return _REQUIRED_KEYS.issubset(data.keys())
