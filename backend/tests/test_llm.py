import os
from unittest.mock import patch

from app.agents.llm import (
    DEFAULT_OLLAMA_MODEL,
    DEFAULT_OPENROUTER_MODEL,
    FakeLLM,
    clear_runtime_llm_selection,
    get_llm,
    get_llm_status,
    set_runtime_llm_selection,
)


def setup_function():
    clear_runtime_llm_selection()


def teardown_function():
    clear_runtime_llm_selection()


def test_get_llm_returns_fake_when_ollama_disabled():
    with patch.dict(
        os.environ,
        {"OPENAI_API_KEY": "", "OPENROUTER_API_KEY": "", "OLLAMA_MODEL": ""},
        clear=False,
    ):
        llm = get_llm()
    assert isinstance(llm, FakeLLM)


def test_get_llm_defaults_to_local_gemma():
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in {"OLLAMA_MODEL", "OPENAI_API_KEY", "OPENROUTER_API_KEY", "LLM_PROVIDER"}
    }
    with patch.dict(os.environ, env, clear=True):
        llm = get_llm()
    assert type(llm).__name__ == "ChatOllama"
    assert llm.model == DEFAULT_OLLAMA_MODEL
    assert llm.model == "gemma3n:e4b"


def test_get_llm_returns_ollama_when_configured():
    with patch.dict(
        os.environ,
        {"OPENAI_API_KEY": "", "OPENROUTER_API_KEY": "", "OLLAMA_MODEL": "gemma3n:e4b"},
        clear=False,
    ):
        llm = get_llm()
    assert type(llm).__name__ == "ChatOllama"
    assert llm.model == "gemma3n:e4b"


def test_get_llm_returns_openai_when_key_present():
    with patch.dict(
        os.environ,
        {"OPENAI_API_KEY": "test-key", "OPENROUTER_API_KEY": "", "OLLAMA_MODEL": ""},
        clear=False,
    ):
        llm = get_llm()
    assert type(llm).__name__ == "ChatOpenAI"


def test_get_llm_uses_openai_base_url():
    with patch.dict(
        os.environ,
        {
            "OPENAI_API_KEY": "test-key",
            "OPENAI_BASE_URL": "https://ai.pardiscloud.com/v1",
            "OPENAI_MODEL": "gpt-4o-mini",
            "OPENROUTER_API_KEY": "",
            "LLM_PROVIDER": "openai",
            "OLLAMA_MODEL": "",
        },
        clear=False,
    ):
        llm = get_llm()
    assert type(llm).__name__ == "ChatOpenAI"
    base = getattr(llm, "openai_api_base", None) or getattr(llm, "base_url", None)
    assert str(base).rstrip("/") == "https://ai.pardiscloud.com/v1"
    assert getattr(llm, "max_tokens", None) == 1024


def test_get_llm_returns_openrouter_when_configured():
    with patch.dict(
        os.environ,
        {
            "OPENAI_API_KEY": "",
            "OPENROUTER_API_KEY": "sk-or-test",
            "OPENROUTER_MODEL": DEFAULT_OPENROUTER_MODEL,
            "OLLAMA_MODEL": "",
        },
        clear=False,
    ):
        llm = get_llm()
    assert type(llm).__name__ == "ChatOpenAI"
    assert llm.model_name == DEFAULT_OPENROUTER_MODEL or llm.model == DEFAULT_OPENROUTER_MODEL


def test_ollama_priority_over_openai():
    with patch.dict(
        os.environ,
        {
            "OPENAI_API_KEY": "test-key",
            "OPENROUTER_API_KEY": "",
            "OLLAMA_MODEL": "gemma3n:e4b",
        },
        clear=False,
    ):
        llm = get_llm()
    assert type(llm).__name__ == "ChatOllama"


def test_get_llm_status_reports_ollama():
    with patch.dict(
        os.environ,
        {"OPENAI_API_KEY": "", "OPENROUTER_API_KEY": "", "OLLAMA_MODEL": "gemma3n:e4b"},
        clear=False,
    ):
        status = get_llm_status()
    assert status["enabled"] is True
    assert status["provider"] == "ollama"
    assert status["model"] == "gemma3n:e4b"
    assert "available_models" in status


def test_runtime_selection_overrides_env_model():
    with patch.dict(
        os.environ,
        {"OPENAI_API_KEY": "", "OPENROUTER_API_KEY": "", "OLLAMA_MODEL": "gemma3n:e4b"},
        clear=False,
    ):
        with patch("app.agents.llm.list_ollama_models", return_value=[
            {"provider": "ollama", "model": "llama3.2"},
            {"provider": "ollama", "model": "gemma3n:e4b"},
        ]):
            set_runtime_llm_selection("ollama", "llama3.2")
            llm = get_llm()
            status = get_llm_status()
    assert type(llm).__name__ == "ChatOllama"
    assert llm.model == "llama3.2"
    assert status["model"] == "llama3.2"
    assert status["source"] == "runtime"
    assert status["selected"] == {"provider": "ollama", "model": "llama3.2"}


def test_runtime_openrouter_selection():
    with patch.dict(
        os.environ,
        {
            "OPENAI_API_KEY": "",
            "OPENROUTER_API_KEY": "sk-or-test",
            "OLLAMA_MODEL": "gemma3n:e4b",
        },
        clear=False,
    ):
        set_runtime_llm_selection("openrouter", DEFAULT_OPENROUTER_MODEL)
        llm = get_llm()
        status = get_llm_status()
    assert type(llm).__name__ == "ChatOpenAI"
    assert status["provider"] == "openrouter"
    assert status["model"] == DEFAULT_OPENROUTER_MODEL
    assert status["selected"] == {
        "provider": "openrouter",
        "model": DEFAULT_OPENROUTER_MODEL,
    }


def test_set_runtime_openai_requires_api_key():
    with patch.dict(os.environ, {"OPENAI_API_KEY": "", "OPENROUTER_API_KEY": ""}, clear=False):
        try:
            set_runtime_llm_selection("openai", "gpt-4o-mini")
            assert False, "expected ValueError"
        except ValueError as exc:
            assert "OPENAI_API_KEY" in str(exc)


def test_set_runtime_openrouter_requires_api_key():
    with patch.dict(os.environ, {"OPENROUTER_API_KEY": ""}, clear=False):
        try:
            set_runtime_llm_selection("openrouter", DEFAULT_OPENROUTER_MODEL)
            assert False, "expected ValueError"
        except ValueError as exc:
            assert "OPENROUTER_API_KEY" in str(exc)


def test_openrouter_models_listed_when_key_set():
    with patch.dict(
        os.environ,
        {
            "OPENROUTER_API_KEY": "sk-or-test",
            "OPENROUTER_MODEL": DEFAULT_OPENROUTER_MODEL,
            "OPENAI_API_KEY": "",
            "OLLAMA_MODEL": "",
        },
        clear=False,
    ):
        with patch("app.agents.llm.list_ollama_models", return_value=[]):
            status = get_llm_status()
    models = status["available_models"]
    assert {"provider": "openrouter", "model": DEFAULT_OPENROUTER_MODEL} in models
    # Ollama remains choosable even when cloud is configured / Ollama is down
    assert {"provider": "ollama", "model": DEFAULT_OLLAMA_MODEL} in models
    assert {"provider": "ollama", "model": "gemma3:4b"} in models


def test_openai_models_listed_when_key_set():
    with patch.dict(
        os.environ,
        {
            "OPENAI_API_KEY": "test-key",
            "OPENAI_MODELS": "KubeAI/glm-52-chat,KubeAI/deepseek-v4-flash-0731",
            "OPENAI_MODEL": "KubeAI/glm-52-chat",
            "OPENROUTER_API_KEY": "",
            "OLLAMA_MODEL": "",
        },
        clear=False,
    ):
        with patch("app.agents.llm.list_ollama_models", return_value=[]):
            status = get_llm_status()
    models = status["available_models"]
    assert {"provider": "openai", "model": "KubeAI/glm-52-chat"} in models
    assert {"provider": "openai", "model": "KubeAI/deepseek-v4-flash-0731"} in models
