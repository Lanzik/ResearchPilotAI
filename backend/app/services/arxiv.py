"""Backward-compatibility shim for the arXiv adapter."""

from app.services.sources.arxiv import ArxivSource

ArxivService = ArxivSource

__all__ = ["ArxivService"]
