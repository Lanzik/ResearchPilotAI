from __future__ import annotations

import logging
import os
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)


class FakeEmbeddings:
    """Stub embedding model for testing without a real provider."""

    def __init__(self, dimensions: int = 384):
        self.dimensions = dimensions

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector(text)

    def _vector(self, text: str) -> list[float]:
        # Deterministic pseudo-random vector based on text content.
        rng = np.random.default_rng(abs(hash(text)) % (2**32))
        vec = rng.random(self.dimensions).astype(float)
        norm = np.linalg.norm(vec)
        return (vec / (norm or 1.0)).tolist()


def get_embedding_function() -> Any:
    """Return an embedding model compatible with ChromaDB / LangChain.

    Priority:
      1. Ollama if OLLAMA_MODEL is set.
      2. OpenAI if OPENAI_API_KEY is set.
      3. FakeEmbeddings otherwise.
    """
    ollama_model = os.getenv("OLLAMA_MODEL")
    ollama_base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    openai_api_key = os.getenv("OPENAI_API_KEY")
    openai_model = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")

    if ollama_model:
        try:
            from langchain_ollama import OllamaEmbeddings

            logger.info("Using Ollama embeddings '%s' at %s", ollama_model, ollama_base_url)
            return OllamaEmbeddings(model=ollama_model, base_url=ollama_base_url)
        except Exception as exc:
            logger.warning("Failed to initialize Ollama embeddings (%s); falling back.", exc)

    if openai_api_key:
        try:
            from langchain_openai import OpenAIEmbeddings

            logger.info("Using OpenAI embeddings '%s'", openai_model)
            return OpenAIEmbeddings(model=openai_model, api_key=openai_api_key)
        except Exception as exc:
            logger.warning("Failed to initialize OpenAI embeddings (%s); falling back.", exc)

    logger.warning("No embedding model configured; using FakeEmbeddings.")
    return FakeEmbeddings()
