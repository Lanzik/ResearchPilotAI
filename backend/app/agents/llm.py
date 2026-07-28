from __future__ import annotations

import logging
import os
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage
from langchain_openai import ChatOpenAI

logger = logging.getLogger(__name__)

# Local default for agentic search (matches `ollama pull gemma3:4b`)
DEFAULT_OLLAMA_MODEL = "gemma3:4b"


class FakeLLM:
    """Stub LLM for testing and running without a real model."""

    def __init__(self, response: str = ""):
        self.response = response or "This is a placeholder response from the fake LLM."

    def invoke(self, messages: list[BaseMessage] | str, **kwargs) -> BaseMessage:
        return AIMessage(content=self.response)

    def stream(self, messages: list[BaseMessage] | str, **kwargs):
        content = self.response or "This is a placeholder response from the fake LLM."
        chunk_size = max(1, len(content) // 4)
        for i in range(0, len(content), chunk_size):
            yield AIMessage(content=content[i:i + chunk_size])


def get_llm_status() -> dict[str, Any]:
    """Return provider/model info for the configured LLM."""
    llm = get_llm()
    if isinstance(llm, FakeLLM):
        return {"enabled": False, "provider": None, "model": None}
    if type(llm).__name__ == "ChatOllama":
        return {
            "enabled": True,
            "provider": "ollama",
            "model": getattr(llm, "model", None),
        }
    if type(llm).__name__ == "ChatOpenAI":
        return {
            "enabled": True,
            "provider": "openai",
            "model": getattr(llm, "model_name", None) or getattr(llm, "model", None),
        }
    return {"enabled": True, "provider": type(llm).__name__, "model": None}


def get_llm(
    model: str | None = None,
    temperature: float = 0.3,
) -> Any:
    """Return an LLM based on environment configuration.

    Priority:
      1. Ollama — uses OLLAMA_MODEL when set; defaults to gemma3:4b.
         Set OLLAMA_MODEL="" to disable Ollama.
      2. OpenAI if OPENAI_API_KEY is set.
      3. FakeLLM otherwise.
    """
    if "OLLAMA_MODEL" in os.environ:
        ollama_model = os.environ["OLLAMA_MODEL"].strip() or None
    else:
        ollama_model = model or DEFAULT_OLLAMA_MODEL

    ollama_base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    openai_api_key = os.getenv("OPENAI_API_KEY")

    if ollama_model:
        try:
            from langchain_ollama import ChatOllama

            logger.info("Using Ollama model '%s' at %s", ollama_model, ollama_base_url)
            return ChatOllama(
                model=ollama_model,
                base_url=ollama_base_url,
                temperature=temperature,
            )
        except Exception as exc:
            logger.warning("Failed to initialize Ollama (%s); falling back.", exc)

    if openai_api_key:
        openai_model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        logger.info("Using OpenAI model '%s'", openai_model)
        return ChatOpenAI(
            model=openai_model,
            temperature=temperature,
            api_key=openai_api_key,
        )

    logger.warning("No LLM configured; using FakeLLM for agent responses.")
    return FakeLLM()
