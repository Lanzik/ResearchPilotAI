from __future__ import annotations

import uuid

from app.models.collection import PaperCollection


class CollectionStore:
    """In-memory store for paper collections (MVP)."""

    def __init__(self) -> None:
        self._collections: dict[str, PaperCollection] = {}

    def create(self, papers: list[dict]) -> PaperCollection:
        collection_id = str(uuid.uuid4())
        collection = PaperCollection(id=collection_id, papers=list(papers))
        self._collections[collection_id] = collection
        return collection

    def get(self, collection_id: str) -> PaperCollection | None:
        return self._collections.get(collection_id)

    def append_chat(self, collection_id: str, role: str, content: str) -> None:
        collection = self.get(collection_id)
        if collection is None:
            return
        collection.chat_history.append({"role": role, "content": content})


collection_store = CollectionStore()
