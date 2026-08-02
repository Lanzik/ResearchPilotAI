from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Perspective:
    id: str
    label: str
    description: str
    why_it_matters: str = ""
    priority: int = 1
    expert_persona: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "description": self.description,
            "why_it_matters": self.why_it_matters,
            "priority": self.priority,
            "expert_persona": self.expert_persona,
        }


@dataclass
class ConversationTurn:
    role: str  # writer | expert
    perspective_id: str
    content: str
    citations: list[str] = field(default_factory=list)
    missing_evidence: list[str] = field(default_factory=list)
    confidence: str = "medium"

    def to_dict(self) -> dict[str, Any]:
        return {
            "role": self.role,
            "perspective_id": self.perspective_id,
            "content": self.content,
            "citations": list(self.citations),
            "missing_evidence": list(self.missing_evidence),
            "confidence": self.confidence,
        }


@dataclass
class Conversation:
    id: str
    perspective_id: str
    turns: list[ConversationTurn] = field(default_factory=list)
    papers: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "perspective_id": self.perspective_id,
            "turns": [t.to_dict() for t in self.turns],
            "papers": list(self.papers),
        }


@dataclass
class OutlineSection:
    name: str
    brief: str = ""
    children: list[OutlineSection] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "brief": self.brief,
            "children": [c.to_dict() for c in self.children],
        }


@dataclass
class StormOutline:
    id: str
    topic: str
    sections: list[OutlineSection] = field(default_factory=list)
    source_conversation_ids: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "topic": self.topic,
            "sections": [s.to_dict() for s in self.sections],
            "source_conversation_ids": list(self.source_conversation_ids),
        }


@dataclass
class StormSession:
    id: str
    topic: str
    research_goal: dict[str, Any] = field(default_factory=dict)
    perspectives: list[Perspective] = field(default_factory=list)
    conversations: list[Conversation] = field(default_factory=list)
    knowledge_gaps: list[dict[str, Any]] = field(default_factory=list)
    research_roadmap: list[dict[str, Any]] = field(default_factory=list)
    mind_map: str = ""
    mind_map_graph: dict[str, Any] = field(default_factory=dict)
    suggested_next_papers: list[dict[str, Any]] = field(default_factory=list)
    report_markdown: str = ""
    outline: StormOutline | None = None
    papers: list[dict[str, Any]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.id,
            "topic": self.topic,
            "research_goal": dict(self.research_goal),
            "perspectives": [p.to_dict() for p in self.perspectives],
            "conversations": [c.to_dict() for c in self.conversations],
            "knowledge_gaps": list(self.knowledge_gaps),
            "research_roadmap": list(self.research_roadmap),
            "mind_map": self.mind_map,
            "mind_map_graph": dict(self.mind_map_graph) if self.mind_map_graph else {"nodes": [], "edges": []},
            "suggested_next_papers": list(self.suggested_next_papers),
            "report_markdown": self.report_markdown,
            "outline": self.outline.to_dict() if self.outline else None,
            "papers": list(self.papers),
            "metadata": dict(self.metadata),
        }


class StormStore:
    """In-memory store for STORM sessions, perspectives, conversations, and outlines."""

    def __init__(self) -> None:
        self._sessions: dict[str, StormSession] = {}

    def create_session(self, topic: str, session_id: str | None = None) -> StormSession:
        sid = session_id or str(uuid.uuid4())
        session = StormSession(id=sid, topic=topic.strip())
        self._sessions[sid] = session
        return session

    def get(self, session_id: str) -> StormSession | None:
        return self._sessions.get(session_id)

    def save(self, session: StormSession) -> StormSession:
        if not session.id:
            session.id = str(uuid.uuid4())
        self._sessions[session.id] = session
        return session

    def add_perspectives(self, session_id: str, perspectives: list[Perspective]) -> StormSession:
        session = self._require(session_id)
        session.perspectives = perspectives
        return session

    def add_conversation(self, session_id: str, conversation: Conversation) -> StormSession:
        session = self._require(session_id)
        # Replace existing conversation for the same perspective
        session.conversations = [
            c for c in session.conversations if c.perspective_id != conversation.perspective_id
        ]
        session.conversations.append(conversation)
        return session

    def set_outline(self, session_id: str, outline: StormOutline) -> StormSession:
        session = self._require(session_id)
        session.outline = outline
        return session

    def _require(self, session_id: str) -> StormSession:
        session = self._sessions.get(session_id)
        if session is None:
            raise KeyError(f"STORM session not found: {session_id}")
        return session


storm_store = StormStore()
