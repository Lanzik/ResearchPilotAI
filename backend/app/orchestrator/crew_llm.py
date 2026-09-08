from __future__ import annotations

import os
from typing import Any

from crewai.llm import LLM
from crewai.llms.base_llm import BaseLLM

from app.agents.llm import DEFAULT_OLLAMA_MODEL, FakeLLM, get_llm


class LangChainCrewLLM(BaseLLM):
    """Bridge ResearchPilot LangChain/Fake LLMs to CrewAI's BaseLLM interface."""

    def __init__(self, llm: Any, *, model: str = "researchpilot-llm") -> None:
        super().__init__(model=model, provider="researchpilot")
        self._llm = llm

    def call(
        self,
        messages: str | list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        callbacks: list[Any] | None = None,
        available_functions: dict[str, Any] | None = None,
        from_task: Any | None = None,
        from_agent: Any | None = None,
        response_model: Any | None = None,
    ) -> str | Any:
        prompt = _messages_to_prompt(messages)
        response = self._llm.invoke(prompt)
        return response.content if hasattr(response, "content") else str(response)


def _messages_to_prompt(messages: str | list[dict[str, Any]]) -> str:
    if isinstance(messages, str):
        return messages

    parts: list[str] = []
    for message in messages:
        role = message.get("role", "user")
        content = message.get("content", "")
        parts.append(f"{role}: {content}")
    return "\n".join(parts)


def get_crew_llm(llm: Any | None = None) -> BaseLLM | LLM:
    """Return a CrewAI-compatible LLM using the project's configured provider."""
    llm = llm or get_llm()
    if isinstance(llm, FakeLLM):
        return LangChainCrewLLM(llm)

    if type(llm).__name__ == "ChatOllama":
        model = getattr(llm, "model", DEFAULT_OLLAMA_MODEL)
        base_url = getattr(llm, "base_url", None) or os.getenv(
            "OLLAMA_BASE_URL", "http://localhost:11434"
        )
        return LLM(
            model=f"openai/{model}",
            base_url=f"{base_url.rstrip('/')}/v1",
            api_key="ollama",
            temperature=getattr(llm, "temperature", 0.3),
        )

    if type(llm).__name__ == "ChatOpenAI":
        model = getattr(llm, "model_name", None) or getattr(llm, "model", "gpt-4o-mini")
        api_key = (
            getattr(llm, "openai_api_key", None)
            or os.getenv("OPENAI_API_KEY")
            or os.getenv("OPENROUTER_API_KEY")
        )
        base_url = getattr(llm, "openai_api_base", None) or getattr(llm, "base_url", None)
        kwargs: dict[str, Any] = {
            "model": model,
            "api_key": api_key,
            "temperature": getattr(llm, "temperature", 0.3),
        }
        if base_url:
            kwargs["base_url"] = str(base_url).rstrip("/")
        return LLM(**kwargs)

    return LangChainCrewLLM(llm)
