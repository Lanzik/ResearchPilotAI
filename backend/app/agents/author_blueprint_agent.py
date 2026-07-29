from __future__ import annotations

import json
import logging
from collections import Counter
from dataclasses import asdict
from typing import Any

from app.agents.base import AgentContext, AgentResult, BaseAgent
from app.agents.llm import FakeLLM
from app.models.paper import Paper
from app.services.paper_discovery import PaperDiscoveryService

logger = logging.getLogger(__name__)


class AuthorBlueprintAgent(BaseAgent):
    """Build an author writing blueprint from the author's discovered papers."""

    name = "author_blueprint_agent"
    role = "Author Style Analyst"
    goal = "Extract writing and structure patterns from an author's paper corpus."

    def __init__(self, discovery: PaperDiscoveryService | None = None, llm=None):
        super().__init__(llm=llm)
        self.discovery = discovery or PaperDiscoveryService()

    def run(self, context: AgentContext) -> AgentResult:
        author_name = (context.get("author_name") or context.query or "").strip()
        if not author_name:
            raise ValueError("author_name is required")

        max_papers = max(5, int(context.get("max_papers", 30)))
        papers = self.discovery.search_by_author(author_name=author_name, max_results=max_papers)
        top_papers = papers[: min(12, len(papers))]

        blueprint = self._build_blueprint(author_name=author_name, papers=top_papers)
        output = {
            "author_name": author_name,
            "total_papers": len(papers),
            "top_papers": [self._paper_to_dict(p) for p in top_papers],
            "blueprint": blueprint,
        }
        return AgentResult(agent_name=self.name, output=output, metadata={"max_papers": max_papers})

    def _build_blueprint(self, author_name: str, papers: list[Paper]) -> dict[str, Any]:
        if not papers:
            return {
                "voice_profile": "No papers found for this author.",
                "section_blueprint": ["Introduction", "Related Work", "Method", "Experiments", "Conclusion"],
                "writing_guidelines": [
                    "Collect more papers for stronger style estimation.",
                ],
                "keywords": [],
            }

        if isinstance(self.llm, FakeLLM):
            return self._heuristic_blueprint(author_name, papers)

        prompt = self._build_prompt(author_name, papers)
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, "content") else str(response)
            parsed = self._parse_json_block(content)
            if parsed:
                return parsed
        except Exception as exc:
            logger.warning("LLM blueprint generation failed; falling back to heuristics: %s", exc)
        return self._heuristic_blueprint(author_name, papers)

    def _build_prompt(self, author_name: str, papers: list[Paper]) -> str:
        paper_lines = []
        for idx, paper in enumerate(papers[:12], start=1):
            paper_lines.append(
                f"{idx}. Title: {paper.title}\n"
                f"   Abstract: {paper.abstract or 'No abstract'}\n"
                f"   Categories: {', '.join(paper.categories[:5])}\n"
            )
        papers_block = "\n".join(paper_lines)
        return (
            "You are an academic writing analyst.\n"
            f"Build a writing blueprint for author: {author_name}\n\n"
            "Given these papers:\n"
            f"{papers_block}\n\n"
            "Return ONLY valid JSON with keys:\n"
            "{\n"
            '  "voice_profile": "short paragraph",\n'
            '  "section_blueprint": ["section 1", "section 2", "..."],\n'
            '  "writing_guidelines": ["guideline 1", "guideline 2", "..."],\n'
            '  "keywords": ["keyword1", "keyword2", "..."]\n'
            "}\n"
            "Guidelines: focus on style, structure, argument flow, and methodological framing."
        )

    @staticmethod
    def _parse_json_block(content: str) -> dict[str, Any] | None:
        text = content.strip()
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            return None
        try:
            payload = json.loads(text[start : end + 1])
            if isinstance(payload, dict):
                return payload
        except json.JSONDecodeError:
            return None
        return None

    def _heuristic_blueprint(self, author_name: str, papers: list[Paper]) -> dict[str, Any]:
        tokens = Counter()
        category_counter = Counter()
        for paper in papers:
            for category in paper.categories:
                if category:
                    category_counter[category] += 1
            for word in (paper.title or "").lower().replace(":", " ").replace("-", " ").split():
                token = word.strip(".,()[]{}")
                if len(token) >= 5 and token.isalpha():
                    tokens[token] += 1

        common_keywords = [word for word, _ in tokens.most_common(8)]
        common_categories = [name for name, _ in category_counter.most_common(5)]

        voice = (
            f"{author_name}'s papers tend to emphasize "
            f"{', '.join(common_categories[:3]) if common_categories else 'clear technical framing'} "
            "with concise, method-focused narratives and evidence-driven claims."
        )

        guidelines = [
            "Start with a concrete problem statement and explicit research gap.",
            "Define method contributions early and keep terminology consistent.",
            "Use quantitative evidence and comparisons in each key section.",
            "End sections with practical implications and limitations.",
        ]
        if common_keywords:
            guidelines.append(f"Reinforce recurring concepts: {', '.join(common_keywords[:5])}.")

        return {
            "voice_profile": voice,
            "section_blueprint": [
                "Problem Framing",
                "Related Work and Gap",
                "Method and Design Choices",
                "Evaluation and Evidence",
                "Discussion, Limits, and Next Steps",
            ],
            "writing_guidelines": guidelines,
            "keywords": common_keywords,
        }

    @staticmethod
    def _paper_to_dict(paper: Paper) -> dict[str, Any]:
        payload = asdict(paper)
        payload["source"] = paper.source.value
        payload["published"] = paper.published.isoformat() if paper.published else None
        payload["updated"] = paper.updated.isoformat() if paper.updated else None
        return payload
