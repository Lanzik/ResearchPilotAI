from __future__ import annotations

import json
import logging
from collections.abc import Iterator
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
        result_event: dict[str, Any] | None = None
        for event in self.run_stream(context):
            if event["type"] == "result":
                result_event = event
        if result_event is None:
            raise RuntimeError("Agent stream ended without a result event")
        return AgentResult(
            agent_name=self.name,
            output=result_event["output"],
            metadata=result_event.get("metadata", {}),
        )

    def run_stream(self, context: AgentContext) -> Iterator[dict[str, Any]]:
        """Yield progress events, ending with a ``result`` event."""
        query = context.query or context.get("query", "")
        max_rounds = max(1, int(context.get("max_rounds", self.max_rounds)))
        follow_up_queries = max(0, int(context.get("follow_up_queries", self.follow_up_queries)))
        max_results_per_query = max(
            1, int(context.get("max_results_per_query", self.max_results_per_query))
        )
        initial_queries = max(1, int(context.get("initial_queries", self.initial_queries)))
        deep_search = bool(context.get("deep_search", False))
        skip_synthesis = bool(context.get("skip_synthesis", True))

        all_papers: list[Paper] = []
        search_log: list[dict[str, Any]] = []
        used_queries: list[str] = []

        yield {"type": "status", "message": "Planning search queries…"}

        planned = self._plan_search_queries(query, initial_queries)
        yield {"type": "planned_queries", "queries": planned}

        for planned_query in planned:
            if planned_query in used_queries:
                continue
            used_queries.append(planned_query)
            yield {
                "type": "search_start",
                "round": 1,
                "query": planned_query,
                "planned": True,
            }
            papers = self._safe_search(planned_query, max_results_per_query)
            all_papers.extend(papers)
            entry = {
                "round": 1,
                "query": planned_query,
                "papers_found": len(papers),
                "planned": True,
            }
            search_log.append(entry)
            yield {"type": "search", **entry}
            for paper in papers:
                yield {"type": "paper", "paper": self._paper_to_dict(paper)}

        for round_num in range(2, max_rounds + 1):
            if follow_up_queries == 0:
                break

            yield {
                "type": "status",
                "message": f"Generating follow-up queries (round {round_num})…",
            }
            follow_ups = self._generate_follow_up_queries(
                query,
                all_papers,
                follow_up_queries,
                include_abstracts=deep_search,
            )
            follow_ups = follow_ups[:follow_up_queries]
            if not follow_ups:
                break

            yield {"type": "follow_up_queries", "queries": follow_ups, "round": round_num}

            for follow_up in follow_ups:
                if follow_up in used_queries:
                    continue
                used_queries.append(follow_up)
                yield {
                    "type": "search_start",
                    "round": round_num,
                    "query": follow_up,
                    "planned": False,
                }
                papers = self._safe_search(follow_up, max_results_per_query)
                all_papers.extend(papers)
                entry = {
                    "round": round_num,
                    "query": follow_up,
                    "papers_found": len(papers),
                    "planned": False,
                }
                search_log.append(entry)
                yield {"type": "search", **entry}
                for paper in papers:
                    yield {"type": "paper", "paper": self._paper_to_dict(paper)}

        unique_papers = self._deduplicate(all_papers)
        context.add("papers", unique_papers)

        synthesis = ""
        if skip_synthesis:
            yield {
                "type": "status",
                "message": f"Found {len(unique_papers)} papers. Select papers to analyze.",
            }
        else:
            yield {
                "type": "status",
                "message": f"Synthesizing {len(unique_papers)} papers…",
            }

            synthesis_parts: list[str] = []
            for chunk in self._synthesize_stream(query, unique_papers, search_log):
                synthesis_parts.append(chunk)
                yield {"type": "synthesis_chunk", "chunk": chunk}

            synthesis = "".join(synthesis_parts)
        output = {
            "query": query,
            "planned_queries": [q for q in used_queries if q in planned],
            "total_papers": len(unique_papers),
            "search_log": search_log,
            "follow_up_queries": [q for q in used_queries if q not in planned],
            "papers": [self._paper_to_dict(p) for p in unique_papers],
            "synthesis": synthesis,
        }
        metadata = {
            "rounds": max_rounds,
            "sources_used": [s.name for s in self.discovery.sources],
            "deep_search": deep_search,
        }
        yield {"type": "result", "output": output, "metadata": metadata}

    def _paper_to_dict(self, paper: Paper) -> dict[str, Any]:
        return {
            "id": paper.id,
            "source": paper.source.value,
            "external_id": paper.external_id,
            "title": paper.title,
            "authors": paper.authors,
            "abstract": paper.abstract,
            "categories": paper.categories,
            "published": paper.published.isoformat() if paper.published else None,
            "url": paper.url,
            "pdf_url": paper.pdf_url,
            "metadata": paper.metadata,
        }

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
        self,
        original_query: str,
        papers: list[Paper],
        count: int,
        *,
        include_abstracts: bool = False,
    ) -> list[str]:
        if not papers or count == 0:
            return []

        if isinstance(self.llm, FakeLLM):
            return [
                f"{original_query} applications",
                f"{original_query} benchmarks",
            ][:count]

        if include_abstracts:
            paper_context = "\n\n".join(
                f"- Title: {p.title}\n  Abstract: {p.abstract or 'No abstract available.'}"
                for p in papers[:8]
            )
            context_label = "You found these papers and abstracts"
            guidance = (
                "Use both the titles and abstracts to suggest more targeted follow-up queries. "
            )
        else:
            paper_context = "\n".join(f"- {p.title}" for p in papers[:8])
            context_label = "You found these papers"
            guidance = "Use the titles to suggest concise follow-up queries. "

        prompt = (
            f"You are researching: '{original_query}'.\n\n"
            f"{context_label}:\n{paper_context}\n\n"
            f"Suggest {count} concise follow-up search queries that would "
            f"{guidance}uncover complementary or more recent work. Return only a JSON array of strings, "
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

    def _synthesize_stream(
        self, query: str, papers: list[Paper], search_log: list[dict]
    ) -> Iterator[str]:
        if not papers:
            yield "No papers were found for this query."
            return

        if isinstance(self.llm, FakeLLM):
            rounds = len({entry["round"] for entry in search_log})
            titles = "; ".join(p.title for p in papers[:5])
            text = (
                f"Iterative search over {rounds} round(s) found {len(papers)} papers "
                f"related to '{query}'. Top results include: {titles}."
            )
            chunk_size = max(1, len(text) // 4)
            for i in range(0, len(text), chunk_size):
                yield text[i:i + chunk_size]
            return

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
            for chunk in self.llm.stream(prompt):
                content = chunk.content if hasattr(chunk, "content") else str(chunk)
                if content:
                    yield content
        except Exception as exc:
            logger.warning("Failed to synthesize: %s", exc)
            yield f"Found {len(papers)} papers but synthesis failed: {exc}"
