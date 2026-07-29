from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any


@dataclass
class SectionDraft:
    id: str
    paper_blueprint_id: str
    section_name: str
    content: str
    version: int = 1
    citations: list[str] = field(default_factory=list)
    references: list[dict[str, Any]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict, repr=False)


class DraftStore:
    """In-memory store for section drafts."""

    def __init__(self) -> None:
        self._store: dict[str, SectionDraft] = {}
        self._index: dict[tuple[str, str], str] = {}

    def save(self, draft: SectionDraft) -> SectionDraft:
        if not draft.id:
            draft.id = str(uuid.uuid4())
        key = (draft.paper_blueprint_id, draft.section_name.lower())
        previous_id = self._index.get(key)
        if previous_id and previous_id in self._store:
            draft.version = self._store[previous_id].version + 1
        self._store[draft.id] = draft
        self._index[key] = draft.id
        return draft

    def get(self, draft_id: str) -> SectionDraft | None:
        return self._store.get(draft_id)

    def get_latest(self, paper_blueprint_id: str, section_name: str) -> SectionDraft | None:
        key = (paper_blueprint_id, section_name.lower())
        draft_id = self._index.get(key)
        if not draft_id:
            return None
        return self._store.get(draft_id)


draft_store = DraftStore()
