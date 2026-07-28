import os
from unittest.mock import patch

from app.agents.llm import DEFAULT_OLLAMA_MODEL, FakeLLM, get_llm, get_llm_status


def test_get_llm_returns_fake_when_ollama_disabled():
    with patch.dict(os.environ, {"OPENAI_API_KEY": "", "OLLAMA_MODEL": ""}, clear=False):
        llm = get_llm()
    assert isinstance(llm, FakeLLM)


def test_get_llm_defaults_to_local_gemma():
    env = {k: v for k, v in os.environ.items() if k not in {"OLLAMA_MODEL", "OPENAI_API_KEY"}}
    with patch.dict(os.environ, env, clear=True):
        llm = get_llm()
    assert type(llm).__name__ == "ChatOllama"
    assert llm.model == DEFAULT_OLLAMA_MODEL
    assert llm.model == "gemma3:4b"


def test_get_llm_returns_ollama_when_configured():
    with patch.dict(os.environ, {"OPENAI_API_KEY": "", "OLLAMA_MODEL": "gemma3:4b"}, clear=False):
        llm = get_llm()
    assert type(llm).__name__ == "ChatOllama"
    assert llm.model == "gemma3:4b"


def test_get_llm_returns_openai_when_key_present():
    with patch.dict(os.environ, {"OPENAI_API_KEY": "test-key", "OLLAMA_MODEL": ""}, clear=False):
        llm = get_llm()
    assert type(llm).__name__ == "ChatOpenAI"


def test_ollama_priority_over_openai():
    with patch.dict(
        os.environ,
        {"OPENAI_API_KEY": "test-key", "OLLAMA_MODEL": "gemma3:4b"},
        clear=False,
    ):
        llm = get_llm()
    assert type(llm).__name__ == "ChatOllama"


def test_get_llm_status_reports_ollama():
    with patch.dict(os.environ, {"OPENAI_API_KEY": "", "OLLAMA_MODEL": "gemma3:4b"}, clear=False):
        status = get_llm_status()
    assert status["enabled"] is True
    assert status["provider"] == "ollama"
    assert status["model"] == "gemma3:4b"
