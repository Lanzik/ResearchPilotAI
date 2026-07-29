from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.paper import Paper


class BasePaperSource(ABC):
    """Abstract base class for all paper discovery sources."""

    @property
    @abstractmethod
    def name(self) -> str:
        ...

    @abstractmethod
    def search(self, query: str, max_results: int = 10) -> list[Paper]:
        ...

    @abstractmethod
    def search_by_author(self, author_name: str, max_results: int = 25) -> list[Paper]:
        """Fetch papers written by (or strongly associated with) an author."""
        ...
