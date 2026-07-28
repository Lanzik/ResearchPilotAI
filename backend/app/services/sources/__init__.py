from app.services.sources.arxiv import ArxivSource
from app.services.sources.base import BasePaperSource
from app.services.sources.consensus import ConsensusSource
from app.services.sources.elicit import ElicitSource
from app.services.sources.openalex import OpenAlexSource
from app.services.sources.semantic_scholar import SemanticScholarSource

__all__ = [
    "BasePaperSource",
    "ArxivSource",
    "SemanticScholarSource",
    "OpenAlexSource",
    "ElicitSource",
    "ConsensusSource",
]
