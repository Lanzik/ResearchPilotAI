from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class PaperCollection:
    """A user-selected set of papers for metadata, synthesis, and chat."""

    id: str
    papers: list[dict[str, Any]]
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    chat_history: list[dict[str, str]] = field(default_factory=list)

    @property
    def paper_count(self) -> int:
        return len(self.papers)
