from __future__ import annotations

import logging
from typing import Any

from app.agents.base import AgentContext, AgentResult, BaseAgent

logger = logging.getLogger(__name__)


class AgentRunner:
    """Sequential orchestrator for a crew of agents."""

    def __init__(self, agents: list[BaseAgent] | None = None):
        self.agents = agents or []

    def run(self, query: str, **kwargs) -> dict[str, Any]:
        """Run all agents in order, passing shared context."""
        context = AgentContext(query=query, data=kwargs)
        results: list[AgentResult] = []

        for agent in self.agents:
            try:
                result = agent.run(context)
                results.append(result)
                context.history.append(result)
            except Exception as exc:
                logger.warning("Agent %s failed: %s", agent.name, exc)
                results.append(
                    AgentResult(
                        agent_name=agent.name,
                        output={},
                        metadata={"error": str(exc)},
                    )
                )

        return {
            "query": query,
            "steps": [self._serialize_result(r) for r in results],
            "final_output": results[-1].output if results else {},
        }

    @staticmethod
    def _serialize_result(result: AgentResult) -> dict[str, Any]:
        return {
            "agent_name": result.agent_name,
            "output": result.output,
            "metadata": result.metadata,
        }
