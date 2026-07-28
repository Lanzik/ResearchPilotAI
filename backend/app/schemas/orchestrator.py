from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class OrchestratorRunRequest(BaseModel):
    workflow: Literal["search", "analyze", "full"] = Field(
        ...,
        description="Crew workflow: search papers, analyze selected papers, or full pipeline",
    )
    query: str = Field(..., min_length=1, description="Research question or analysis topic")
    papers: list[dict] = Field(
        default_factory=list,
        description="Selected papers for analyze/full workflows",
    )
    focus: str = Field("", description="Optional synthesis focus")
    message: str = Field("", description="Optional chat message for analyze workflow")
    max_rounds: int = Field(2, ge=1, le=4)
    follow_up_queries: int = Field(2, ge=0, le=5)
    max_results_per_query: int = Field(5, ge=1, le=20)
    initial_queries: int = Field(3, ge=1, le=5)
    sources: list[str] = Field(default_factory=list)
    deep_search: bool = False


class OrchestratorRunResponse(BaseModel):
    workflow: str
    crew_output: str
    query: str
    total_papers: int
    papers: list[dict]
    metadata: list[dict] = Field(default_factory=list)
    synthesis: str = ""
    search_log: list[dict] = Field(default_factory=list)
    planned_queries: list[str] = Field(default_factory=list)
    follow_up_queries: list[str] = Field(default_factory=list)
    focus: str = ""
    chat_reply: str | None = None
