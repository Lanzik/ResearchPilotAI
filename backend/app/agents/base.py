from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class AgentContext:
    """Shared state passed between agents in a run."""

    query: str = ""
    data: dict[str, Any] = field(default_factory=dict)
    history: list[AgentResult] = field(default_factory=list)

    def add(self, key: str, value: Any) -> None:
        self.data[key] = value

    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, default)


@dataclass
class AgentResult:
    """Output from a single agent step."""

    agent_name: str
    output: Any
    metadata: dict[str, Any] = field(default_factory=dict)


class BaseAgent(ABC):
    """Abstract base class for all ResearchPilot agents."""

    name: str = "base_agent"
    role: str = ""
    goal: str = ""
    backstory: str = ""

    def __init__(self, llm: Any | None = None):
        self.llm = llm

    @abstractmethod
    def run(self, context: AgentContext) -> AgentResult:
        ...
