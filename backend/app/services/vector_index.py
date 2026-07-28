from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

import chromadb
from chromadb.config import Settings

from app.services.chunking import ChunkingService
from app.services.embeddings import FakeEmbeddings, get_embedding_function

logger = logging.getLogger(__name__)

CHROMA_DIR = Path(os.getenv("RESEARCHPILOT_CHROMA_DIR", "chroma_data")).resolve()
COLLECTION_NAME = "paper_chunks"


class ChromaLangChainEmbeddingWrapper:
    """Make a LangChain embedding model look like a Chroma EmbeddingFunction."""

    def __init__(self, embeddings: Any):
        self.embeddings = embeddings

    def __call__(self, input: list[str]) -> list[list[float]]:
        return self.embed_documents(input)

    def embed_documents(self, input: list[str]) -> list[list[float]]:
        return self.embeddings.embed_documents(input)

    def embed_query(self, input: str | list[str]) -> list[float] | list[list[float]]:
        texts = [input] if isinstance(input, str) else input
        if hasattr(self.embeddings, "embed_query") and isinstance(input, str):
            return self.embeddings.embed_query(input)
        return self.embeddings.embed_documents(texts)

    def name(self) -> str:
        return "langchain_embeddings"

    @property
    def is_legacy(self) -> bool:
        return False


class VectorIndexService:
    """ChromaDB-backed vector index for paper chunks."""

    def __init__(
        self,
        chroma_dir: str | Path | None = None,
        collection_name: str = COLLECTION_NAME,
        chunking_service: ChunkingService | None = None,
        embedding_function: Any | None = None,
    ):
        self.chroma_dir = Path(chroma_dir or CHROMA_DIR)
        self.collection_name = collection_name
        self.chunking_service = chunking_service or ChunkingService()

        if embedding_function is None:
            embeddings = get_embedding_function()
            self.embedding_function = ChromaLangChainEmbeddingWrapper(embeddings)
            self._owns_embeddings = True
        else:
            self.embedding_function = embedding_function
            self._owns_embeddings = False

        self.client = chromadb.PersistentClient(
            path=str(self.chroma_dir),
            settings=Settings(anonymized_telemetry=False),
        )
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            embedding_function=self.embedding_function,
            metadata={"hnsw:space": "cosine"},
        )

    def index_paper(self, paper: dict[str, Any]) -> dict[str, Any]:
        """Chunk and index a paper. Returns index stats."""
        paper_id = paper.get("id") or f"{paper.get('source')}:{paper.get('external_id')}"
        chunks = self.chunking_service.chunk_paper(paper)

        if not chunks:
            return {"paper_id": paper_id, "chunks_indexed": 0}

        existing = self.collection.get(where={"paper_id": paper_id})
        if existing and existing.get("ids"):
            self.collection.delete(ids=existing["ids"])
            logger.info("Replaced %d existing chunks for %s", len(existing["ids"]), paper_id)

        ids = [f"{paper_id}:{chunk['chunk_index']}" for chunk in chunks]
        documents = [chunk["text"] for chunk in chunks]
        metadatas = [
            {
                "paper_id": paper_id,
                "source": chunk["source"],
                "external_id": chunk["external_id"],
                "title": chunk["title"],
                "chunk_index": chunk["chunk_index"],
            }
            for chunk in chunks
        ]

        self.collection.add(ids=ids, documents=documents, metadatas=metadatas)
        return {"paper_id": paper_id, "chunks_indexed": len(chunks)}

    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        """Semantic search across indexed chunks."""
        if not query.strip():
            return []

        results = self.collection.query(query_texts=[query], n_results=min(top_k, 100))
        ids = results.get("ids", [[]])[0]
        distances = results.get("distances", [[]])[0]
        documents = results.get("documents", [[]])[0]
        metadatas = results.get("metadatas", [[]])[0]

        output = []
        for i, doc_id in enumerate(ids):
            distance = distances[i] if i < len(distances) else 0.0
            score = 1.0 - float(distance) if distance is not None else 0.0
            output.append(
                {
                    "id": doc_id,
                    "score": max(0.0, score),
                    "text": documents[i] if i < len(documents) else "",
                    "metadata": metadatas[i] if i < len(metadatas) else {},
                }
            )
        return output

    def delete_paper(self, paper_id: str) -> int:
        """Delete all chunks for a given paper."""
        existing = self.collection.get(where={"paper_id": paper_id})
        ids = existing.get("ids", [])
        if ids:
            self.collection.delete(ids=ids)
        return len(ids)

    def count(self) -> int:
        return self.collection.count()

    def reset(self) -> None:
        """Drop the entire collection. Useful for testing."""
        self.client.delete_collection(self.collection_name)
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            embedding_function=self.embedding_function,
            metadata={"hnsw:space": "cosine"},
        )
