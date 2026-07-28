from __future__ import annotations

from app.agents.base import AgentContext, AgentResult, BaseAgent
from app.agents.llm import FakeLLM


class SynthesisAgent(BaseAgent):
    """Agent that synthesizes prior research results into a structured report."""

    name = "synthesis_agent"
    role = "Synthesis Specialist"
    goal = "Combine discovered papers into a coherent overview with key takeaways and gaps."
    backstory = (
        "You are an expert at synthesizing academic literature into clear, "
        "actionable insights for researchers."
    )

    def run(self, context: AgentContext) -> AgentResult:
        papers = context.get("papers", [])
        query = context.query or context.get("query", "")

        synthesis = self._synthesize(query, papers)
        return AgentResult(
            agent_name=self.name,
            output={
                "query": query,
                "total_papers": len(papers),
                "synthesis": synthesis,
            },
            metadata={},
        )

    def _synthesize(self, query: str, papers: list) -> str:
        if not papers:
            return "No papers available to synthesize."

        if isinstance(self.llm, FakeLLM):
            themes = self._extract_themes(papers)
            return (
                f"Synthesis for '{query}': {len(papers)} papers were reviewed. "
                f"Common themes include: {themes}. "
                "Consider reading the top-cited papers and checking recent work for gaps."
            )

        prompt = self._build_prompt(query, papers)
        response = self.llm.invoke(prompt)
        return response.content if hasattr(response, "content") else str(response)

    def _extract_themes(self, papers: list) -> str:
        categories = set()
        for paper in papers:
            categories.update(paper.categories or [])
        return ", ".join(sorted(categories)[:5]) or "general research"

    def _build_prompt(self, query: str, papers: list) -> str:
        paper_texts = []
        for i, paper in enumerate(papers[:10], 1):
            paper_texts.append(
                f"{i}. {paper.title}\nAbstract: {paper.abstract}\n"
            )
        papers_block = "\n\n".join(paper_texts)

        return (
            f"You are a synthesis specialist. The research topic is: '{query}'.\n\n"
            f"Below are the discovered papers:\n\n{papers_block}\n\n"
            "Synthesize these papers into a structured report with:\n"
            "1. Key themes\n"
            "2. Major findings\n"
            "3. Methodological trends\n"
            "4. Gaps or opportunities for future research"
        )
