from __future__ import annotations

import json
import logging
from typing import Any

from app.agents.base import AgentContext, AgentResult, BaseAgent
from app.agents.llm import FakeLLM
from app.models.paper import Paper
from app.services.paper_discovery import PaperDiscoveryService

logger = logging.getLogger(__name__)


class IterativeResearchAgent(BaseAgent):
    """Agentic paper search: LLM plans queries, searches, refines, and synthesizes."""

    name = "iterative_research_agent"
    role = "Iterative Researcher"
    goal = "Refine a research query through multiple search rounds and synthesize findings."
    backstory = (
        "You are a thorough research strategist. You turn a research question into "
        "targeted academic search queries, analyze results, generate follow-ups, and "
        "combine discoveries into a structured report."
    )

    def __init__(
        self,
        discovery: PaperDiscoveryService | None = None,
        llm=None,
        max_rounds: int = 2,
        follow_up_queries: int = 2,
        max_results_per_query: int = 5,
        initial_queries: int = 3,
    ):
        super().__init__(llm=llm)
        self.discovery = discovery or PaperDiscoveryService()
        self.max_rounds = max(1, max_rounds)
        self.follow_up_queries = max(0, follow_up_queries)
        self.max_results_per_query = max(1, max_results_per_query)
        self.initial_queries = max(1, initial_queries)

    def run(self, context: AgentContext) -> AgentResult:
        query = context.query or context.get("query", "")
        max_rounds = max(1, int(context.get("max_rounds", self.max_rounds)))
        follow_up_queries = max(0, int(context.get("follow_up_queries", self.follow_up_queries)))
        max_results_per_query = max(
            1, int(context.get("max_results_per_query", self.max_results_per_query))
        )
        initial_queries = max(1, int(context.get("initial_queries", self.initial_queries)))

        all_papers: list[Paper] = []
        search_log: list[dict[str, Any]] = []
        used_queries: list[str] = []

        # Round 1: LLM plans search queries from the research question (agentic)
        planned = self._plan_search_queries(query, initial_queries)
        for planned_query in planned:
            if planned_query in used_queries:
                continue
            used_queries.append(planned_query)
            papers = self._safe_search(planned_query, max_results_per_query)
            all_papers.extend(papers)
            search_log.append(
                {
                    "round": 1,
                    "query": planned_query,
                    "papers_found": len(papers),
                    "planned": True,
                }
            )

        # Follow-up rounds driven by the LLM
        for round_num in range(2, max_rounds + 1):
            if follow_up_queries == 0:
                break

            follow_ups = self._generate_follow_up_queries(
                query, all_papers, follow_up_queries
            )
            follow_ups = follow_ups[:follow_up_queries]
            if not follow_ups:
                break

            for follow_up in follow_ups:
                if follow_up in used_queries:
                    continue
                used_queries.append(follow_up)
                papers = self._safe_search(follow_up, max_results_per_query)
                all_papers.extend(papers)
                search_log.append(
                    {
                        "round": round_num,
                        "query": follow_up,
                        "papers_found": len(papers),
                        "planned": False,
                    }
                )

        unique_papers = self._deduplicate(all_papers)
        context.add("papers", unique_papers)

        synthesis = self._synthesize(query, unique_papers, search_log)

        return AgentResult(
            agent_name=self.name,
            output={
                "query": query,
                "planned_queries": [q for q in used_queries if q in planned],
                "total_papers": len(unique_papers),
                "search_log": search_log,
                "follow_up_queries": [q for q in used_queries if q not in planned],
                "papers": [
                    {
                        "id": p.id,
                        "source": p.source.value,
                        "external_id": p.external_id,
                        "title": p.title,
                        "authors": p.authors,
                        "abstract": p.abstract,
                        "categories": p.categories,
                        "published": p.published.isoformat() if p.published else None,
                        "url": p.url,
                        "pdf_url": p.pdf_url,
                        "metadata": p.metadata,
                    }
                    for p in unique_papers
                ],
                "synthesis": synthesis,
            },
            metadata={
                "rounds": max_rounds,
                "sources_used": [s.name for s in self.discovery.sources],
            },
        )

    def _safe_search(self, query: str, max_results: int) -> list[Paper]:
        try:
            return self.discovery.search(query=query, max_results=max_results)
        except Exception as exc:
            logger.warning("Search failed for '%s': %s", query, exc)
            return []

    def _plan_search_queries(self, research_question: str, count: int) -> list[str]:
        """Use the LLM to turn a research question into academic search queries."""
        if isinstance(self.llm, FakeLLM):
            # Deterministic stubs for tests / offline mode
            stubs = [
                research_question,
                f"{research_question} survey",
                f"{research_question} methods",
            ]
            return stubs[:count]

        prompt = (
            "You are a research librarian agent. Convert the research question into "
            f"{count} concise academic search queries for paper databases "
            "(arXiv, Semantic Scholar, OpenAlex).\n\n"
            "Rules:\n"
            "- Do NOT paste the full question as a single keyword string.\n"
            "- Prefer short topic/method phrases that match titles and abstracts.\n"
            "- Cover complementary angles (core topic, methods, applications).\n"
            "- Return ONLY a JSON array of strings.\n\n"
            f"Research question: {research_question}"
        )

        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, "content") else str(response)
            queries = self._parse_query_list(content)
            queries = [q.strip() for q in queries if isinstance(q, str) and q.strip()]
            if queries:
                return queries[:count]
        except Exception as exc:
            logger.warning("Failed to plan search queries: %s", exc)

        return [research_question]

    def _generate_follow_up_queries(
        self, original_query: str, papers: list[Paper], count: int
    ) -> list[str]:
        if not papers or count == 0:
            return []

        if isinstance(self.llm, FakeLLM):
            return [
                f"{original_query} applications",
                f"{original_query} benchmarks",
            ][:count]

        titles = "\n".join(f"- {p.title}" for p in papers[:8])
        prompt = (
            f"You are researching: '{original_query}'.\n\n"
            f"You found these papers:\n{titles}\n\n"
            f"Suggest {count} concise follow-up search queries that would "
            "uncover complementary or more recent work. Return only a JSON array of strings, "
            'for example: ["query 1", "query 2"].'
        )

        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, "content") else str(response)
            return self._parse_query_list(content)[:count]
        except Exception as exc:
            logger.warning("Failed to generate follow-up queries: %s", exc)
            return []

    @staticmethod
    def _parse_query_list(text: str) -> list[str]:
        text = text.strip()
        if "[" in text and "]" in text:
            start = text.index("[")
            end = text.rindex("]") + 1
            try:
                parsed = json.loads(text[start:end])
                if isinstance(parsed, list):
                    return [str(item).strip() for item in parsed if str(item).strip()]
            except json.JSONDecodeError:
                pass
        return [
            line.strip("- *1234567890. ")
            for line in text.splitlines()
            if line.strip() and not line.strip().startswith("{")
        ]

    @staticmethod
    def _deduplicate(papers: list[Paper]) -> list[Paper]:
        seen: set[str] = set()
        unique: list[Paper] = []
        for paper in papers:
            key = " ".join(paper.title.lower().split())
            if key and key not in seen:
                seen.add(key)
                unique.append(paper)
        return unique

    def _synthesize(
        self, query: str, papers: list[Paper], search_log: list[dict]
    ) -> str:
        if not papers:
            return "No papers were found for this query."

        if isinstance(self.llm, FakeLLM):
            rounds = len({entry["round"] for entry in search_log})
            titles = "; ".join(p.title for p in papers[:5])
            return (
                f"Iterative search over {rounds} round(s) found {len(papers)} papers "
                f"related to '{query}'. Top results include: {titles}."
            )

        paper_texts = []
        for i, paper in enumerate(papers[:10], 1):
            paper_texts.append(
                f"{i}. {paper.title}\nAuthors: {', '.join(paper.authors)}\n"
                f"Abstract: {paper.abstract}\n"
            )
        papers_block = "\n\n".join(paper_texts)

        prompt = (
            f"You are a research assistant. The user asked: '{query}'.\n\n"
            f"You performed {len(search_log)} searches and found these papers:\n\n"
            f"{papers_block}\n\n"
            "Please provide a concise 3-paragraph synthesis covering: (1) the main themes, "
            "(2) key methods or findings, and (3) gaps or future directions."
        )

        try:
            response = self.llm.invoke(prompt)
            return response.content if hasattr(response, "content") else str(response)
        except Exception as exc:
            logger.warning("Failed to synthesize: %s", exc)
            return f"Found {len(papers)} papers but synthesis failed: {exc}"
