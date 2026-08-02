from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class StormPerspectiveRequest(BaseModel):
    topic: str = Field(..., min_length=1, description="Research topic or question")
    max_perspectives: int = Field(7, ge=5, le=10, description="Number of perspectives to discover")
    session_id: str | None = Field(None, description="Existing session to update; creates one if omitted")


class StormConversationRequest(BaseModel):
    session_id: str = Field(..., min_length=1)
    perspective_id: str = Field(..., min_length=1)
    max_turns: int = Field(4, ge=3, le=5, description="Writer questions per perspective (3–5)")
    max_papers: int = Field(8, ge=1, le=20, description="Papers retrieved for expert grounding")


class StormOutlineRequest(BaseModel):
    session_id: str = Field(..., min_length=1)
    refine: bool = Field(True, description="Refine draft outline using conversation dossier")


class StormRunRequest(BaseModel):
    topic: str = Field(..., min_length=1, description="Research topic or question")
    max_perspectives: int = Field(7, ge=5, le=10)
    max_turns: int = Field(4, ge=3, le=5)
    max_papers_per_perspective: int = Field(6, ge=0, le=20)
    retrieve_papers: bool = Field(
        True,
        description="Retrieve academic papers to ground expert answers",
    )
    build_outline: bool = Field(True, description="Also synthesize a STORM outline")


class PerspectiveSchema(BaseModel):
    id: str
    label: str
    description: str
    why_it_matters: str = ""
    priority: int = 1
    expert_persona: str = ""


class ResearchGoalSchema(BaseModel):
    topic: str
    domain: str = ""
    intended_outcome: str = ""
    assumptions: list[str] = Field(default_factory=list)
    ambiguous_terms: list[str] = Field(default_factory=list)
    confidence: str = "medium"


class ConversationTurnSchema(BaseModel):
    role: Literal["writer", "expert"]
    perspective_id: str
    content: str
    citations: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    confidence: str = "medium"


class KnowledgeGapSchema(BaseModel):
    gap: str
    gap_type: Literal[
        "unanswered_question",
        "conflicting_evidence",
        "assumption",
        "missing_dataset",
        "missing_experiment",
        "missing_paper",
    ]
    importance: Literal["high", "medium", "low"] = "medium"
    perspective_id: str | None = None
    notes: str = ""


class ResearchTaskSchema(BaseModel):
    objective: str
    required_evidence: str
    expected_output: str
    priority: Literal["high", "medium", "low"] = "medium"
    dependencies: list[str] = Field(default_factory=list)


class SuggestedPaperSchema(BaseModel):
    query: str
    rationale: str
    perspective_label: str = ""
    known_title: str | None = None
    known_paper_id: str | None = None


class StormOutlineSectionSchema(BaseModel):
    name: str
    brief: str = ""
    children: list[StormOutlineSectionSchema] = Field(default_factory=list)


class MindMapNodeSchema(BaseModel):
    id: str
    label: str
    group: str = "default"
    title: str = ""


class MindMapEdgeSchema(BaseModel):
    id: str = ""
    source: str = Field(..., description="Source node id")
    target: str = Field(..., description="Target node id")
    label: str = ""


class MindMapGraphSchema(BaseModel):
    nodes: list[MindMapNodeSchema] = Field(default_factory=list)
    edges: list[MindMapEdgeSchema] = Field(default_factory=list)


class StormMindMapRequest(BaseModel):
    session_id: str = Field(..., min_length=1)


class StormOutlineSchema(BaseModel):
    id: str
    topic: str
    sections: list[StormOutlineSectionSchema] = Field(default_factory=list)
    source_conversation_ids: list[str] = Field(default_factory=list)


class StormPerspectiveResponse(BaseModel):
    session_id: str
    research_goal: ResearchGoalSchema
    perspectives: list[PerspectiveSchema]


class StormConversationResponse(BaseModel):
    session_id: str
    conversation_id: str
    perspective_id: str
    turns: list[ConversationTurnSchema]
    papers_used: list[dict[str, Any]] = Field(default_factory=list)


class StormRunResponse(BaseModel):
    session_id: str
    research_goal: ResearchGoalSchema
    perspectives: list[PerspectiveSchema]
    expert_discussions: list[dict[str, Any]] = Field(default_factory=list)
    knowledge_gaps: list[KnowledgeGapSchema] = Field(default_factory=list)
    research_roadmap: list[ResearchTaskSchema] = Field(default_factory=list)
    mind_map: str = ""
    mind_map_graph: MindMapGraphSchema | None = None
    suggested_next_papers: list[SuggestedPaperSchema] = Field(default_factory=list)
    report_markdown: str = ""
    outline: StormOutlineSchema | None = None
    papers_retrieved: list[dict[str, Any]] = Field(default_factory=list)


class StormSessionResponse(BaseModel):
    session_id: str
    topic: str
    research_goal: ResearchGoalSchema | None = None
    perspectives: list[PerspectiveSchema] = Field(default_factory=list)
    conversations: list[dict[str, Any]] = Field(default_factory=list)
    knowledge_gaps: list[KnowledgeGapSchema] = Field(default_factory=list)
    research_roadmap: list[ResearchTaskSchema] = Field(default_factory=list)
    mind_map: str = ""
    mind_map_graph: MindMapGraphSchema | None = None
    suggested_next_papers: list[SuggestedPaperSchema] = Field(default_factory=list)
    report_markdown: str = ""
    outline: StormOutlineSchema | None = None
    papers: list[dict[str, Any]] = Field(default_factory=list)


StormOutlineSectionSchema.model_rebuild()
