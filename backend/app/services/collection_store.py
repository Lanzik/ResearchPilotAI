from __future__ import annotations

import uuid
from typing import Any

from app.models.collection import PaperCollection


def paper_match_id(paper: dict[str, Any]) -> str:
    """Stable id used to find a paper inside a collection."""
    return str(
        paper.get("id")
        or paper.get("external_id")
        or paper.get("paper_id")
        or paper.get("title")
        or ""
    )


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

    def find_paper_index(self, collection_id: str, paper_id: str) -> int | None:
        collection = self.get(collection_id)
        if collection is None:
            return None
        target = str(paper_id)
        for index, paper in enumerate(collection.papers):
            if paper_match_id(paper) == target:
                return index
        return None

    def update_paper(
        self,
        collection_id: str,
        paper_id: str,
        patch: dict[str, Any],
    ) -> dict[str, Any] | None:
        """Merge patch into a paper dict. Returns updated paper or None if missing."""
        collection = self.get(collection_id)
        if collection is None:
            return None
        index = self.find_paper_index(collection_id, paper_id)
        if index is None:
            return None
        updated = {**collection.papers[index], **patch}
        collection.papers[index] = updated
        return updated

    def replace_papers(self, collection_id: str, papers: list[dict[str, Any]]) -> bool:
        collection = self.get(collection_id)
        if collection is None:
            return False
        collection.papers = list(papers)
        return True


collection_store = CollectionStore()
