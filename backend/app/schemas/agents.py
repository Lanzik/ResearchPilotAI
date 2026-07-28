from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class AgentRunRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Research query or topic")
    max_results: int = Field(10, ge=1, le=50, description="Maximum papers to discover")
    sources: list[str] = Field(
        default_factory=list,
        description="Optional source filter (arxiv, semantic_scholar, openalex)",
    )


class AgentStepResponse(BaseModel):
    agent_name: str
    output: Any
    metadata: dict = {}


class AgentRunResponse(BaseModel):
    query: str
    steps: list[AgentStepResponse]
    final_output: Any


class AgentStatusResponse(BaseModel):
    llm_enabled: bool
    llm_provider: str | None = None
    llm_model: str | None = None
    available_agents: list[str]


class IterativeResearchRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Research question (natural language)")
    max_rounds: int = Field(2, ge=1, le=4, description="Number of search rounds")
    follow_up_queries: int = Field(2, ge=0, le=5, description="Follow-up queries per round")
    max_results_per_query: int = Field(5, ge=1, le=20, description="Papers per search")
    initial_queries: int = Field(
        3, ge=1, le=5, description="LLM-planned queries in the first round"
    )
    sources: list[str] = Field(
        default_factory=list,
        description="Optional source filter (arxiv, semantic_scholar, openalex)",
    )


class IterativeResearchResponse(BaseModel):
    query: str
    planned_queries: list[str] = []
    total_papers: int
    search_log: list[dict]
    follow_up_queries: list[str]
    papers: list[dict]
    synthesis: str
