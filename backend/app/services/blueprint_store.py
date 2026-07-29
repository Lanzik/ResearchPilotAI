from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any


@dataclass
class SectionBrief:
    name: str
    brief: str
    word_target: int = 0


@dataclass
class ReferencePaper:
    paper_id: str
    title: str
    authors: list[str] = field(default_factory=list)
    year: int | None = None
    url: str | None = None


@dataclass
class PaperBlueprint:
    id: str
    style_blueprint_id: str
    author_name: str
    topic: str
    claims: list[str]
    target_venue: str
    sections: list[SectionBrief]
    reference_papers: list[ReferencePaper] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class StyleBlueprint:
    id: str
    author_id: str
    author_name: str
    paper_ids: list[str]
    section_patterns: list[str]
    tone: str
    contribution_framing: str
    citation_style_notes: str
    sample_phrases: list[str]
    keywords: list[str] = field(default_factory=list)
    reference_papers: list[ReferencePaper] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict, repr=False)


class BlueprintStore:
    """Thread-safe in-memory store for style blueprints.

    Lost on server restart — sufficient for MVP.
    """

    def __init__(self) -> None:
        self._store: dict[str, StyleBlueprint] = {}

    def create(self, blueprint: StyleBlueprint) -> StyleBlueprint:
        if not blueprint.id:
            blueprint.id = str(uuid.uuid4())
        self._store[blueprint.id] = blueprint
        return blueprint

    def get(self, blueprint_id: str) -> StyleBlueprint | None:
        return self._store.get(blueprint_id)

    def list_all(self) -> list[StyleBlueprint]:
        return list(self._store.values())

    def delete(self, blueprint_id: str) -> bool:
        if blueprint_id in self._store:
            del self._store[blueprint_id]
            return True
        return False


class PaperBlueprintStore:
    """In-memory store for paper blueprints (outlines)."""

    def __init__(self) -> None:
        self._store: dict[str, PaperBlueprint] = {}

    def create(self, blueprint: PaperBlueprint) -> PaperBlueprint:
        if not blueprint.id:
            blueprint.id = str(uuid.uuid4())
        self._store[blueprint.id] = blueprint
        return blueprint

    def get(self, blueprint_id: str) -> PaperBlueprint | None:
        return self._store.get(blueprint_id)

    def list_all(self) -> list[PaperBlueprint]:
        return list(self._store.values())

    def delete(self, blueprint_id: str) -> bool:
        if blueprint_id in self._store:
            del self._store[blueprint_id]
            return True
        return False


# Singletons — same lifetime as the server process.
blueprint_store = BlueprintStore()
paper_blueprint_store = PaperBlueprintStore()
