from __future__ import annotations

import logging
import os
from typing import Any

import httpx
from langchain_core.messages import AIMessage, BaseMessage
from langchain_openai import ChatOpenAI

logger = logging.getLogger(__name__)

# Local default for agentic search (matches `ollama pull gemma3n:e4b`)
DEFAULT_OLLAMA_MODEL = "gemma3n:e4b"
# Always offer these in the UI picker (in addition to whatever `ollama list` returns).
PINNED_OLLAMA_MODELS = (
    "gemma3:4b",
    "gemma3n:e4b",
)
DEFAULT_OPENROUTER_MODEL = "openai/gpt-oss-120b"
DEFAULT_OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

# In-memory override selected from the UI (process-local; not persisted to disk).
_runtime_selection: dict[str, str] | None = None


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


def get_ollama_base_url() -> str:
    return os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")


def get_openrouter_base_url() -> str:
    return os.getenv("OPENROUTER_BASE_URL", DEFAULT_OPENROUTER_BASE_URL).rstrip("/")


def get_openrouter_api_key() -> str | None:
    key = (os.getenv("OPENROUTER_API_KEY") or "").strip()
    return key or None


def get_openai_api_key() -> str | None:
    key = (os.getenv("OPENAI_API_KEY") or "").strip()
    return key or None


def get_openai_base_url() -> str | None:
    """Optional OpenAI-compatible gateway (e.g. Pardis Cloud)."""
    url = (os.getenv("OPENAI_BASE_URL") or "").strip().rstrip("/")
    return url or None


def get_runtime_llm_selection() -> dict[str, str] | None:
    """Return the UI-selected provider/model, if any."""
    if not _runtime_selection:
        return None
    return dict(_runtime_selection)


def clear_runtime_llm_selection() -> None:
    """Clear the UI override (tests / reset)."""
    global _runtime_selection
    _runtime_selection = None


def set_runtime_llm_selection(provider: str, model: str) -> dict[str, str]:
    """Set the process-wide LLM used by agents."""
    global _runtime_selection
    provider_key = (provider or "").strip().lower()
    model_name = (model or "").strip()
    if provider_key not in {"ollama", "openai", "openrouter"}:
        raise ValueError("provider must be 'ollama', 'openai', or 'openrouter'")
    if not model_name:
        raise ValueError("model is required")

    if provider_key == "openai" and not get_openai_api_key():
        raise ValueError("OPENAI_API_KEY is not configured")
    if provider_key == "openrouter" and not get_openrouter_api_key():
        raise ValueError("OPENROUTER_API_KEY is not configured")

    if provider_key == "ollama":
        available = {item["model"] for item in list_ollama_models()}
        if available and model_name not in available:
            # Allow setting anyway if Ollama is unreachable (offline), but warn.
            logger.warning(
                "Selected Ollama model %r is not in /api/tags (%s)",
                model_name,
                sorted(available)[:12],
            )

    _runtime_selection = {"provider": provider_key, "model": model_name}
    return dict(_runtime_selection)


def list_ollama_models() -> list[dict[str, str]]:
    """List locally pulled Ollama models via the Ollama HTTP API."""
    base_url = get_ollama_base_url()
    try:
        with httpx.Client(timeout=3.0) as client:
            response = client.get(f"{base_url}/api/tags")
            response.raise_for_status()
            payload = response.json()
    except Exception as exc:
        logger.debug("Could not list Ollama models from %s: %s", base_url, exc)
        return []

    models: list[dict[str, str]] = []
    for item in payload.get("models") or []:
        name = str(item.get("name") or item.get("model") or "").strip()
        if not name:
            continue
        models.append({"provider": "ollama", "model": name})
    models.sort(key=lambda row: row["model"].lower())
    return models


def list_openrouter_models() -> list[dict[str, str]]:
    """Return configured OpenRouter model options for the UI."""
    if not get_openrouter_api_key():
        return []

    raw = (
        os.getenv("OPENROUTER_MODELS")
        or os.getenv("OPENROUTER_MODEL")
        or DEFAULT_OPENROUTER_MODEL
    )
    models: list[dict[str, str]] = []
    seen: set[str] = set()
    for part in raw.split(","):
        name = part.strip()
        if not name or name in seen:
            continue
        seen.add(name)
        models.append({"provider": "openrouter", "model": name})
    return models


def list_openai_models() -> list[dict[str, str]]:
    """Return configured OpenAI-compatible model options for the UI."""
    if not get_openai_api_key():
        return []

    raw = (
        os.getenv("OPENAI_MODELS")
        or os.getenv("OPENAI_MODEL")
        or "gpt-4o-mini"
    )
    models: list[dict[str, str]] = []
    seen: set[str] = set()
    for part in raw.split(","):
        name = part.strip()
        if not name or name in seen:
            continue
        seen.add(name)
        models.append({"provider": "openai", "model": name})
    return models


def list_available_llms() -> list[dict[str, str]]:
    """Return models the UI can select (Ollama + OpenRouter + OpenAI).

    Ollama entries are always kept so users can switch back even while a
    cloud provider is active. If Ollama is briefly unreachable, still offer
    the default/local configured tag.
    """
    models = list_ollama_models()
    seen = {(item["provider"], item["model"]) for item in models}

    pinned: list[str] = []
    extra = (os.getenv("OLLAMA_MODELS") or "").strip()
    if extra:
        pinned.extend(part.strip() for part in extra.split(",") if part.strip())
    pinned.extend(PINNED_OLLAMA_MODELS)
    pinned.append((os.getenv("OLLAMA_MODEL") or "").strip())
    pinned.append(DEFAULT_OLLAMA_MODEL)

    for candidate in pinned:
        if not candidate:
            continue
        key = ("ollama", candidate)
        if key not in seen:
            models.append({"provider": "ollama", "model": candidate})
            seen.add(key)

    for item in list_openrouter_models():
        key = (item["provider"], item["model"])
        if key not in seen:
            models.append(item)
            seen.add(key)

    for item in list_openai_models():
        key = (item["provider"], item["model"])
        if key not in seen:
            models.append(item)
            seen.add(key)
    return models


def _cloud_fallback_choice() -> dict[str, Any]:
    preferred = (os.getenv("LLM_PROVIDER") or "").strip().lower()
    if preferred == "openai" and get_openai_api_key():
        return {
            "provider": "openai",
            "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini",
            "source": "env",
        }
    if preferred == "openrouter" and get_openrouter_api_key():
        model = (
            os.getenv("OPENROUTER_MODEL", DEFAULT_OPENROUTER_MODEL).strip()
            or DEFAULT_OPENROUTER_MODEL
        )
        return {"provider": "openrouter", "model": model, "source": "env"}
    if get_openrouter_api_key():
        model = (
            os.getenv("OPENROUTER_MODEL", DEFAULT_OPENROUTER_MODEL).strip()
            or DEFAULT_OPENROUTER_MODEL
        )
        return {"provider": "openrouter", "model": model, "source": "env"}
    if get_openai_api_key():
        return {
            "provider": "openai",
            "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini",
            "source": "env",
        }
    return {"provider": None, "model": None, "source": "disabled"}


def resolve_llm_choice(model: str | None = None) -> dict[str, Any]:
    """Resolve which provider/model get_llm() should use."""
    if model:
        return {"provider": "ollama", "model": model, "source": "argument"}

    runtime = get_runtime_llm_selection()
    if runtime:
        return {
            "provider": runtime["provider"],
            "model": runtime["model"],
            "source": "runtime",
        }

    if "OLLAMA_MODEL" in os.environ:
        ollama_model = os.environ["OLLAMA_MODEL"].strip() or None
        if ollama_model:
            return {"provider": "ollama", "model": ollama_model, "source": "env"}
        return _cloud_fallback_choice()

    provider = (os.getenv("LLM_PROVIDER") or "").strip().lower()
    # Prefer the configured cloud provider when explicitly selected.
    if provider in {"openai", "openrouter"}:
        return _cloud_fallback_choice()

    return {"provider": "ollama", "model": DEFAULT_OLLAMA_MODEL, "source": "default"}


def get_llm_status() -> dict[str, Any]:
    """Return provider/model info for the configured LLM."""
    choice = resolve_llm_choice()
    llm = get_llm()
    available = list_available_llms()

    if isinstance(llm, FakeLLM):
        return {
            "enabled": False,
            "provider": None,
            "model": None,
            "source": choice.get("source"),
            "available_models": available,
            "selected": get_runtime_llm_selection(),
        }

    provider = choice.get("provider")
    model_name = choice.get("model")
    if type(llm).__name__ == "ChatOllama":
        provider = "ollama"
        model_name = getattr(llm, "model", None) or model_name
    elif type(llm).__name__ == "ChatOpenAI":
        # Keep openrouter vs openai from the resolved choice.
        if provider not in {"openrouter", "openai"}:
            provider = "openai"
        model_name = getattr(llm, "model_name", None) or getattr(llm, "model", None) or model_name

    return {
        "enabled": True,
        "provider": provider,
        "model": model_name,
        "source": choice.get("source"),
        "available_models": available,
        "selected": get_runtime_llm_selection(),
    }


def _build_openrouter_llm(model_name: str, temperature: float) -> ChatOpenAI:
    api_key = get_openrouter_api_key()
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY is not configured")
    base_url = get_openrouter_base_url()
    timeout_s = float(os.getenv("OPENROUTER_TIMEOUT", "90"))
    max_tokens = int(os.getenv("OPENROUTER_MAX_TOKENS", "1024"))
    reasoning_effort = (os.getenv("OPENROUTER_REASONING_EFFORT") or "low").strip().lower()
    logger.info(
        "Using OpenRouter model '%s' at %s (timeout=%ss, reasoning=%s)",
        model_name,
        base_url,
        timeout_s,
        reasoning_effort,
    )
    kwargs: dict[str, Any] = {
        "model": model_name,
        "temperature": temperature,
        "api_key": api_key,
        "base_url": base_url,
        "timeout": timeout_s,
        "max_retries": 1,
        "max_tokens": max_tokens,
        "default_headers": {
            "HTTP-Referer": os.getenv("OPENROUTER_HTTP_REFERER", "http://localhost:8004"),
            "X-Title": os.getenv("OPENROUTER_APP_TITLE", "ResearchPilot"),
        },
    }
    # gpt-oss and other reasoning models can stall for minutes on high effort.
    if reasoning_effort and reasoning_effort != "default":
        kwargs["extra_body"] = {"reasoning": {"effort": reasoning_effort}}
    return ChatOpenAI(**kwargs)


def _build_openai_llm(model_name: str, temperature: float) -> ChatOpenAI:
    api_key = get_openai_api_key()
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not configured")
    base_url = get_openai_base_url()
    # Cloud gateways (esp. reasoning models) can exceed 90s on cold start.
    timeout_s = float(os.getenv("OPENAI_TIMEOUT", "180"))
    max_tokens = int(os.getenv("OPENAI_MAX_TOKENS", "1024"))
    max_retries = int(os.getenv("OPENAI_MAX_RETRIES", "0"))
    logger.info(
        "Using OpenAI-compatible model '%s'%s (timeout=%ss, max_tokens=%s)",
        model_name,
        f" at {base_url}" if base_url else "",
        timeout_s,
        max_tokens,
    )
    # Separate connect vs read so a hung generation fails on read, not connect.
    request_timeout = httpx.Timeout(timeout_s, connect=min(30.0, timeout_s))
    kwargs: dict[str, Any] = {
        "model": model_name,
        "temperature": temperature,
        "api_key": api_key,
        "timeout": request_timeout,
        "max_retries": max_retries,
        "max_tokens": max_tokens,
    }
    if base_url:
        kwargs["base_url"] = base_url
    return ChatOpenAI(**kwargs)


def get_llm(
    model: str | None = None,
    temperature: float = 0.3,
) -> Any:
    """Return an LLM based on runtime selection, environment, or defaults.

    Priority:
      1. Explicit ``model`` argument (Ollama).
      2. Runtime UI selection (Ollama / OpenRouter / OpenAI).
      3. ``OLLAMA_MODEL`` env — set to ``""`` to disable Ollama and fall back to cloud.
      4. ``LLM_PROVIDER=openai|openrouter`` with the matching API key.
      5. Default Ollama model ``gemma3n:e4b``.
      6. OpenRouter / OpenAI if keys are set.
      7. FakeLLM otherwise.
    """
    choice = resolve_llm_choice(model=model)
    provider = choice.get("provider")
    selected_model = choice.get("model")
    ollama_base_url = get_ollama_base_url()

    if provider == "ollama" and selected_model:
        try:
            from langchain_ollama import ChatOllama

            logger.info("Using Ollama model '%s' at %s", selected_model, ollama_base_url)
            return ChatOllama(
                model=selected_model,
                base_url=ollama_base_url,
                temperature=temperature,
            )
        except Exception as exc:
            logger.warning("Failed to initialize Ollama (%s); falling back.", exc)

    if provider == "openrouter" and selected_model:
        try:
            return _build_openrouter_llm(selected_model, temperature)
        except Exception as exc:
            logger.warning("Failed to initialize OpenRouter (%s); falling back.", exc)

    if provider == "openai" and selected_model and get_openai_api_key():
        try:
            return _build_openai_llm(selected_model, temperature)
        except Exception as exc:
            logger.warning("Failed to initialize OpenAI (%s); falling back.", exc)

    # Fallbacks when primary provider failed or was disabled.
    preferred = (os.getenv("LLM_PROVIDER") or "").strip().lower()
    if preferred != "openai" and get_openrouter_api_key():
        try:
            return _build_openrouter_llm(
                selected_model
                or os.getenv("OPENROUTER_MODEL", DEFAULT_OPENROUTER_MODEL).strip()
                or DEFAULT_OPENROUTER_MODEL,
                temperature,
            )
        except Exception as exc:
            logger.warning("OpenRouter fallback failed (%s).", exc)

    if get_openai_api_key():
        try:
            return _build_openai_llm(
                selected_model
                or os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
                or "gpt-4o-mini",
                temperature,
            )
        except Exception as exc:
            logger.warning("OpenAI fallback failed (%s).", exc)

    logger.warning("No LLM configured; using FakeLLM for agent responses.")
    return FakeLLM()
