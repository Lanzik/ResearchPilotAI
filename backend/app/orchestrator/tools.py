from __future__ import annotations

import json
from typing import Any

from crewai.tools import tool

from app.agents.base import AgentContext
from app.agents.iterative_research_agent import IterativeResearchAgent
from app.agents.paper_chat_agent import PaperChatAgent
from app.services.metadata_extractor import extract_collection_metadata
from app.services.paper_discovery import PaperDiscoveryService


def build_orchestrator_tools(
    state: Any,
    *,
    search_agent: IterativeResearchAgent,
    chat_agent: PaperChatAgent,
) -> list[Any]:
    """Create CrewAI tools bound to a shared orchestrator state."""

    @tool("search_academic_papers")
    def search_academic_papers(query: str) -> str:
        """Search arXiv, OpenAlex, and Semantic Scholar for papers matching the query."""
        context = AgentContext(
            query=query,
            data={
                "max_rounds": state.search_max_rounds,
                "follow_up_queries": state.search_follow_up_queries,
                "max_results_per_query": state.search_max_results_per_query,
                "initial_queries": state.search_initial_queries,
                "deep_search": state.search_deep_search,
                "skip_synthesis": True,
            },
        )
        result = search_agent.run(context)
        output = result.output
        state.query = query
        state.papers = output.get("papers", [])
        state.search_log = output.get("search_log", [])
        state.planned_queries = output.get("planned_queries", [])
        state.follow_up_queries = output.get("follow_up_queries", [])
        return json.dumps(
            {
                "total_papers": len(state.papers),
                "planned_queries": state.planned_queries,
                "titles": [paper.get("title", "") for paper in state.papers[:10]],
            }
        )

    @tool("extract_paper_metadata")
    def extract_paper_metadata() -> str:
        """Extract normalized bibliographic metadata for the papers in the current session."""
        if not state.papers:
            return json.dumps({"records": [], "message": "No papers in session."})
        state.metadata = extract_collection_metadata(state.papers)
        return json.dumps({"records": state.metadata, "count": len(state.metadata)})

    @tool("synthesize_selected_papers")
    def synthesize_selected_papers(focus: str = "") -> str:
        """Synthesize insights from the papers currently loaded in the session."""
        if not state.papers:
            return "No papers were selected for synthesis."
        focus_value = focus or state.focus
        state.synthesis = "".join(
            chat_agent.synthesize_stream(state.papers, focus=focus_value)
        )
        return state.synthesis

    @tool("chat_about_selected_papers")
    def chat_about_selected_papers(message: str) -> str:
        """Answer a question using only the papers currently loaded in the session."""
        if not state.papers:
            return "No papers were selected for chat."
        reply = "".join(chat_agent.chat_stream(message, state.papers, state.chat_history))
        state.chat_history.append({"role": "user", "content": message})
        state.chat_history.append({"role": "assistant", "content": reply})
        return reply

    return [
        search_academic_papers,
        extract_paper_metadata,
        synthesize_selected_papers,
        chat_about_selected_papers,
    ]


def default_search_agent(sources: list[str] | None = None, llm: Any | None = None) -> IterativeResearchAgent:
    from app.agents.llm import get_llm
    from app.services.discovery_factory import build_discovery_service

    discovery = (
        build_discovery_service(sources)
        if sources
        else PaperDiscoveryService()
    )
    return IterativeResearchAgent(discovery=discovery, llm=llm or get_llm())
