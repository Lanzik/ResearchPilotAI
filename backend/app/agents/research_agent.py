from __future__ import annotations

import json
import logging

from app.agents.base import AgentContext, AgentResult, BaseAgent
from app.agents.llm import FakeLLM
from app.services.paper_discovery import PaperDiscoveryService

logger = logging.getLogger(__name__)


class ResearchAgent(BaseAgent):
    """Agent that plans search queries, discovers papers, and summarizes them."""

    name = "research_agent"
    role = "Research Assistant"
    goal = "Find the most relevant papers for a given query and summarize their contributions."
    backstory = (
        "You are a meticulous research assistant with expertise in searching and "
        "summarizing academic literature across multiple sources."
    )

    def __init__(self, discovery: PaperDiscoveryService | None = None, llm=None):
        super().__init__(llm=llm)
        self.discovery = discovery or PaperDiscoveryService()

    def run(self, context: AgentContext) -> AgentResult:
        query = context.query or context.get("query", "")
        max_results = context.get("max_results", 10)
        query_count = max(1, min(3, int(context.get("initial_queries", 2))))

        planned_queries = self._plan_search_queries(query, query_count)
        papers = []
        seen: set[str] = set()
        per_query = max(1, max_results // len(planned_queries))

        for planned in planned_queries:
            for paper in self.discovery.search(query=planned, max_results=per_query):
                key = " ".join(paper.title.lower().split())
                if key and key not in seen:
                    seen.add(key)
                    papers.append(paper)

        papers = papers[:max_results]
        context.add("papers", papers)

        summary = self._summarize(query, papers)
        return AgentResult(
            agent_name=self.name,
            output={
                "query": query,
                "planned_queries": planned_queries,
                "total_papers": len(papers),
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
                    for p in papers
                ],
                "summary": summary,
            },
            metadata={"sources_used": [s.name for s in self.discovery.sources]},
        )

    def _plan_search_queries(self, research_question: str, count: int) -> list[str]:
        if isinstance(self.llm, FakeLLM):
            return [research_question][:count]

        prompt = (
            "You are a research librarian agent. Convert the research question into "
            f"{count} concise academic search queries for paper databases.\n"
            "Return ONLY a JSON array of strings. Prefer short topic/method phrases.\n\n"
            f"Research question: {research_question}"
        )
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, "content") else str(response)
            queries = self._parse_query_list(content)
            if queries:
                return queries[:count]
        except Exception as exc:
            logger.warning("Failed to plan search queries: %s", exc)
        return [research_question]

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
            if line.strip()
        ]

    def _summarize(self, query: str, papers: list) -> str:
        if not papers:
            return "No papers were found for this query."

        if isinstance(self.llm, FakeLLM):
            titles = "; ".join(p.title for p in papers[:5])
            return f"Found {len(papers)} papers related to '{query}'. Top results include: {titles}."

        prompt = self._build_prompt(query, papers)
        response = self.llm.invoke(prompt)
        return response.content if hasattr(response, "content") else str(response)

    def _build_prompt(self, query: str, papers: list) -> str:
        paper_texts = []
        for i, paper in enumerate(papers[:10], 1):
            paper_texts.append(
                f"{i}. {paper.title}\nAuthors: {', '.join(paper.authors)}\n"
                f"Abstract: {paper.abstract}\n"
            )
        papers_block = "\n\n".join(paper_texts)

        return (
            f"You are a research assistant. The user asked: '{query}'.\n\n"
            f"Below are relevant academic papers:\n\n{papers_block}\n\n"
            "Please provide a concise 2-paragraph summary of the key themes, methods, "
            "and findings across these papers."
        )
