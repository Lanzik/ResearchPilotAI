from __future__ import annotations

from enum import StrEnum
from typing import Any

from crewai import Agent, Crew, Process, Task

from app.agents.llm import get_llm
from app.agents.paper_chat_agent import PaperChatAgent
from app.orchestrator.crew_llm import get_crew_llm
from app.orchestrator.state import OrchestratorState
from app.orchestrator.tools import build_orchestrator_tools, default_search_agent


class OrchestratorWorkflow(StrEnum):
    SEARCH = "search"
    ANALYZE = "analyze"
    FULL = "full"


class ResearchCrewOrchestrator:
    """CrewAI orchestrator for ResearchPilot agent workflows."""

    def __init__(
        self,
        *,
        llm: Any | None = None,
        sources: list[str] | None = None,
    ) -> None:
        self._llm = llm or get_llm()
        self._crew_llm = get_crew_llm(self._llm)
        self._sources = sources
        self._search_agent = default_search_agent(sources=sources, llm=self._llm)
        self._chat_agent = PaperChatAgent(llm=self._llm)

    def run(
        self,
        workflow: OrchestratorWorkflow | str,
        *,
        query: str,
        papers: list[dict[str, Any]] | None = None,
        focus: str = "",
        message: str = "",
        max_rounds: int = 2,
        follow_up_queries: int = 2,
        max_results_per_query: int = 5,
        initial_queries: int = 3,
        deep_search: bool = False,
    ) -> dict[str, Any]:
        workflow_value = OrchestratorWorkflow(str(workflow))
        state = OrchestratorState(
            query=query,
            papers=list(papers or []),
            focus=focus,
            search_max_rounds=max_rounds,
            search_follow_up_queries=follow_up_queries,
            search_max_results_per_query=max_results_per_query,
            search_initial_queries=initial_queries,
            search_deep_search=deep_search,
        )
        tools = build_orchestrator_tools(
            state,
            search_agent=self._search_agent,
            chat_agent=self._chat_agent,
        )

        if workflow_value is OrchestratorWorkflow.SEARCH:
            crew_output = self._run_search_crew(state, tools)
            self._ensure_search_state(state, tools)
        elif workflow_value is OrchestratorWorkflow.ANALYZE:
            crew_output = self._run_analyze_crew(state, tools)
            self._ensure_analyze_state(state, tools)
        else:
            crew_output = self._run_full_crew(state, tools)
            self._ensure_search_state(state, tools)
            self._ensure_analyze_state(state, tools)

        if workflow_value in {OrchestratorWorkflow.ANALYZE, OrchestratorWorkflow.FULL} and message:
            state.chat_history = []
            chat_reply = "".join(self._chat_agent.chat_stream(message, state.papers, []))
            return {
                "workflow": workflow_value.value,
                "crew_output": crew_output,
                "chat_reply": chat_reply,
                **state.to_dict(),
            }

        return {
            "workflow": workflow_value.value,
            "crew_output": crew_output,
            **state.to_dict(),
        }

    def _run_search_crew(self, state: OrchestratorState, tools: list[Any]) -> str:
        search_agent = Agent(
            role="Paper Search Specialist",
            goal="Find the most relevant academic papers for the research question.",
            backstory=(
                "You are an expert research librarian who plans targeted database "
                "searches across arXiv, OpenAlex, and Semantic Scholar."
            ),
            tools=[tools[0]],
            llm=self._crew_llm,
            verbose=False,
            allow_delegation=False,
        )
        search_task = Task(
            description=(
                "Search academic databases for papers about: {query}. "
                "Use the search_academic_papers tool and summarize how many papers were found."
            ),
            expected_output="A short summary with paper count and top titles.",
            agent=search_agent,
        )
        crew = Crew(
            agents=[search_agent],
            tasks=[search_task],
            process=Process.sequential,
            verbose=False,
        )
        return str(crew.kickoff(inputs={"query": state.query}))

    def _run_analyze_crew(self, state: OrchestratorState, tools: list[Any]) -> str:
        metadata_agent = Agent(
            role="Metadata Analyst",
            goal="Extract clean bibliographic metadata for selected papers.",
            backstory="You normalize scholarly metadata into structured records.",
            tools=[tools[1]],
            llm=self._crew_llm,
            verbose=False,
            allow_delegation=False,
        )
        synthesis_agent = Agent(
            role="Synthesis Writer",
            goal="Summarize selected papers for the researcher.",
            backstory=(
                "You write concise research syntheses grounded only in the selected papers."
            ),
            tools=[tools[2]],
            llm=self._crew_llm,
            verbose=False,
            allow_delegation=False,
        )
        metadata_task = Task(
            description=(
                "Extract metadata for the selected papers in the current session using "
                "the extract_paper_metadata tool."
            ),
            expected_output="Structured metadata records for each selected paper.",
            agent=metadata_agent,
        )
        synthesis_task = Task(
            description=(
                "Create a synthesis of the selected papers. Focus: {focus}. "
                "Use the synthesize_selected_papers tool."
            ),
            expected_output="A concise multi-paragraph synthesis.",
            agent=synthesis_agent,
            context=[metadata_task],
        )
        crew = Crew(
            agents=[metadata_agent, synthesis_agent],
            tasks=[metadata_task, synthesis_task],
            process=Process.sequential,
            verbose=False,
        )
        return str(crew.kickoff(inputs={"focus": state.focus or "general themes and methods"}))

    def _run_full_crew(self, state: OrchestratorState, tools: list[Any]) -> str:
        search_agent = Agent(
            role="Paper Search Specialist",
            goal="Find relevant papers for the research question.",
            backstory="Expert at academic database search and query planning.",
            tools=[tools[0]],
            llm=self._crew_llm,
            verbose=False,
            allow_delegation=False,
        )
        metadata_agent = Agent(
            role="Metadata Analyst",
            goal="Extract bibliographic metadata for discovered papers.",
            backstory="You produce clean metadata tables for researchers.",
            tools=[tools[1]],
            llm=self._crew_llm,
            verbose=False,
            allow_delegation=False,
        )
        synthesis_agent = Agent(
            role="Synthesis Writer",
            goal="Summarize the discovered papers.",
            backstory="You synthesize themes, methods, and gaps from paper abstracts.",
            tools=[tools[2]],
            llm=self._crew_llm,
            verbose=False,
            allow_delegation=False,
        )
        manager = Agent(
            role="Research Orchestrator",
            goal="Coordinate search, metadata extraction, and synthesis for the user.",
            backstory=(
                "You manage a research crew and ensure each specialist completes their task."
            ),
            llm=self._crew_llm,
            verbose=False,
            allow_delegation=True,
        )

        search_task = Task(
            description="Search for papers about: {query}.",
            expected_output="Paper search summary with count and top titles.",
            agent=search_agent,
        )
        metadata_task = Task(
            description="Extract metadata for the papers found in the search step.",
            expected_output="Metadata records for all discovered papers.",
            agent=metadata_agent,
            context=[search_task],
        )
        synthesis_task = Task(
            description="Synthesize the discovered papers. Focus: {focus}.",
            expected_output="A concise research synthesis.",
            agent=synthesis_agent,
            context=[metadata_task],
        )

        crew = Crew(
            agents=[search_agent, metadata_agent, synthesis_agent],
            tasks=[search_task, metadata_task, synthesis_task],
            process=Process.hierarchical,
            manager_agent=manager,
            verbose=False,
        )
        return str(
            crew.kickoff(
                inputs={
                    "query": state.query,
                    "focus": state.focus or "main themes and methods",
                }
            )
        )

    def _ensure_search_state(self, state: OrchestratorState, tools: list[Any]) -> None:
        if not state.papers and state.query:
            tools[0].run(state.query)

    def _ensure_analyze_state(self, state: OrchestratorState, tools: list[Any]) -> None:
        if state.papers and not state.metadata:
            tools[1].run()
        if state.papers and not state.synthesis:
            tools[2].run(state.focus or "general themes and methods")
