from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class OrchestratorState:
    """Shared mutable state passed to CrewAI tools during a run."""

    query: str = ""
    papers: list[dict[str, Any]] = field(default_factory=list)
    metadata: list[dict[str, Any]] = field(default_factory=list)
    synthesis: str = ""
    search_log: list[dict[str, Any]] = field(default_factory=list)
    planned_queries: list[str] = field(default_factory=list)
    follow_up_queries: list[str] = field(default_factory=list)
    focus: str = ""
    chat_history: list[dict[str, str]] = field(default_factory=list)
    search_max_rounds: int = 2
    search_follow_up_queries: int = 2
    search_max_results_per_query: int = 5
    search_initial_queries: int = 3
    search_deep_search: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "query": self.query,
            "papers": self.papers,
            "metadata": self.metadata,
            "synthesis": self.synthesis,
            "search_log": self.search_log,
            "planned_queries": self.planned_queries,
            "follow_up_queries": self.follow_up_queries,
            "focus": self.focus,
            "total_papers": len(self.papers),
        }
