from __future__ import annotations

import logging
import os
from typing import TYPE_CHECKING, Any

import numpy as np

if TYPE_CHECKING:
    from app.models.paper import Paper

logger = logging.getLogger(__name__)


class RelevanceRanker:
    """Ranks papers by semantic similarity to a query.

    Supports Ollama and OpenAI embeddings. Falls back to keyword overlap when
    no embedding provider is configured.
    """

    def __init__(self, embedding_model: str | None = None, base_url: str | None = None):
        self.embedding_model = embedding_model
        self.base_url = base_url
        self.embeddings = self._load_embeddings()

    def _load_embeddings(self) -> Any | None:
        ollama_model = os.getenv("OLLAMA_MODEL")
        ollama_base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        openai_api_key = os.getenv("OPENAI_API_KEY")
        openai_model = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")

        if self.embedding_model or ollama_model:
            try:
                from langchain_ollama import OllamaEmbeddings

                model = self.embedding_model or ollama_model
                base_url = self.base_url or ollama_base_url
                logger.info("Using Ollama embeddings: %s at %s", model, base_url)
                return OllamaEmbeddings(model=model, base_url=base_url)
            except Exception as exc:
                logger.warning("Failed to load Ollama embeddings: %s", exc)

        if openai_api_key:
            try:
                from langchain_openai import OpenAIEmbeddings

                logger.info("Using OpenAI embeddings: %s", openai_model)
                return OpenAIEmbeddings(model=openai_model, api_key=openai_api_key)
            except Exception as exc:
                logger.warning("Failed to load OpenAI embeddings: %s", exc)

        logger.warning("No embedding provider configured; using keyword fallback.")
        return None

    def rank(self, query: str, papers: list[Paper]) -> list[Paper]:
        """Return papers sorted by relevance to the query."""
        if not papers:
            return []

        if self.embeddings is None:
            return self._keyword_rank(query, papers)

        try:
            query_text = self._normalize(query)
            query_embedding = np.array(self.embeddings.embed_query(query_text))

            paper_texts = [self._paper_text(p) for p in papers]
            paper_embeddings = np.array(self.embeddings.embed_documents(paper_texts))

            # Cosine similarity
            query_norm = query_embedding / (np.linalg.norm(query_embedding) + 1e-10)
            paper_norms = paper_embeddings / (
                np.linalg.norm(paper_embeddings, axis=1, keepdims=True) + 1e-10
            )
            similarities = np.dot(paper_norms, query_norm)

            scored = list(zip(papers, similarities.tolist()))
            scored.sort(key=lambda x: x[1], reverse=True)

            for paper, score in scored:
                paper.metadata["relevance_score"] = round(float(score), 4)

            return [paper for paper, _ in scored]
        except Exception as exc:
            logger.warning("Embedding ranking failed (%s); falling back to keywords.", exc)
            return self._keyword_rank(query, papers)

    def _keyword_rank(self, query: str, papers: list[Paper]) -> list[Paper]:
        query_tokens = set(self._normalize(query).split())
        scored: list[tuple[Paper, float]] = []
        for paper in papers:
            text = self._paper_text(paper)
            text_tokens = set(text.split())
            if not text_tokens:
                score = 0.0
            else:
                overlap = len(query_tokens & text_tokens)
                score = overlap / (len(query_tokens) + 1e-10)
            paper.metadata["relevance_score"] = round(score, 4)
            scored.append((paper, score))

        scored.sort(key=lambda x: x[1], reverse=True)
        return [paper for paper, _ in scored]

    @staticmethod
    def _normalize(text: str) -> str:
        return " ".join(text.lower().split())

    @staticmethod
    def _paper_text(paper: Paper) -> str:
        parts = [paper.title]
        if paper.abstract:
            parts.append(paper.abstract)
        if paper.categories:
            parts.extend(paper.categories)
        return " ".join(parts)
