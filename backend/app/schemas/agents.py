from __future__ import annotations

from pydantic import BaseModel, Field


class LlmModelOption(BaseModel):
    provider: str
    model: str


class AgentStatusResponse(BaseModel):
    llm_enabled: bool
    llm_provider: str | None = None
    llm_model: str | None = None
    llm_source: str | None = None
    available_models: list[LlmModelOption] = Field(default_factory=list)
    selected: LlmModelOption | None = None


class SetLlmRequest(BaseModel):
    provider: str = Field(..., description="ollama, openai, or openrouter")
    model: str = Field(..., min_length=1, description="Model name / tag")


class SetLlmResponse(BaseModel):
    llm_enabled: bool
    llm_provider: str | None = None
    llm_model: str | None = None
    llm_source: str | None = None
    available_models: list[LlmModelOption] = Field(default_factory=list)
    selected: LlmModelOption | None = None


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
    deep_search: bool = Field(
        False,
        description="Use abstracts during follow-up query refinement for deeper but slower search",
    )
    skip_synthesis: bool = Field(
        True,
        description="Skip post-search synthesis; use selected-paper collections for analysis instead",
    )


class IterativeResearchResponse(BaseModel):
    query: str
    planned_queries: list[str] = []
    total_papers: int
    search_log: list[dict]
    follow_up_queries: list[str]
    papers: list[dict]
    synthesis: str


class AuthorBlueprintRequest(BaseModel):
    author_name: str = Field(..., min_length=2, description="Target author name")
    max_papers: int = Field(30, ge=5, le=100, description="Max papers to analyze")
    sources: list[str] = Field(
        default_factory=list,
        description="Optional source filter (arxiv, semantic_scholar, openalex)",
    )


class AuthorBlueprintResponse(BaseModel):
    author_name: str
    total_papers: int
    top_papers: list[dict]
    blueprint: dict
