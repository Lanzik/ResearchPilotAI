import asyncio
from typing import Optional
from sentence_transformers import SentenceTransformer
from . import VectorIndex, DocumentStore
from .ranker import Ranker
from ..models.paper import RetrievalResult, PaperMetadata, PaperContent, Section


class SemanticSearch:
    """Semantic search using embeddings."""
    
    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self.model = SentenceTransformer(model_name)
        self.vector_index = VectorIndex()
    
    async def embed_text(self, text: str) -> list[float]:
        """Generate embedding for text."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            lambda: self.model.encode(text, convert_to_tensor=False).tolist()
        )
    
    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for multiple texts."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            lambda: self.model.encode(texts, convert_to_tensor=False).tolist()
        )
    
    async def search(self, query: str, limit: int = 10) -> list[dict]:
        """Search using semantic similarity."""
        query_embedding = await self.embed_text(query)
        return await self.vector_index.search(query_embedding, limit=limit)


class BM25Search:
    """BM25 full-text search."""
    
    def __init__(self):
        try:
            from rank_bm25 import BM25Okapi
            self.bm25_available = True
            self.BM25Okapi = BM25Okapi
        except ImportError:
            self.bm25_available = False
            print("Warning: rank_bm25 not installed. BM25 search will be unavailable.")
        
        self.corpus: list[str] = []
        self.corpus_metadata: list[dict] = []
        self.bm25 = None
    
    def index_sections(self, sections: list[Section]):
        """Index sections for BM25 search."""
        if not self.bm25_available:
            return
        
        # Tokenize and index
        tokenized_corpus = []
        for section in sections:
            tokens = section.content.lower().split()
            tokenized_corpus.append(tokens)
            self.corpus_metadata.append({
                "section_id": section.section_id,
                "paper_id": section.paper_id,
                "title": section.title,
            })
        
        self.corpus = tokenized_corpus
        self.bm25 = self.BM25Okapi(tokenized_corpus)
    
    async def search(self, query: str, limit: int = 10) -> list[dict]:
        """Search using BM25."""
        if not self.bm25_available or not self.bm25:
            return []
        
        tokens = query.lower().split()
        loop = asyncio.get_event_loop()
        
        def _search():
            scores = self.bm25.get_scores(tokens)
            # Get top results
            ranked = sorted(
                enumerate(scores),
                key=lambda x: x[1],
                reverse=True
            )[:limit]
            
            results = []
            for idx, score in ranked:
                if idx < len(self.corpus_metadata):
                    results.append({
                        "score": float(score),
                        "payload": self.corpus_metadata[idx],
                    })
            return results
        
        return await loop.run_in_executor(None, _search)


class MetadataSearch:
    """Search by paper metadata (categories, authors, date)."""
    
    def __init__(self):
        self.papers: dict[str, PaperMetadata] = {}
    
    def index_papers(self, papers: list[PaperMetadata]):
        """Index papers by metadata."""
        for paper in papers:
            self.papers[paper.paper_id] = paper
    
    async def search_by_category(self, categories: list[str], limit: int = 10) -> list[RetrievalResult]:
        """Search papers by category."""
        results = []
        for paper in self.papers.values():
            matching_categories = [c for c in categories if c in paper.categories]
            if matching_categories:
                results.append(RetrievalResult(
                    paper_metadata=paper,
                    retrieval_method="metadata",
                    score=len(matching_categories) / len(categories),
                ))
        
        return sorted(results, key=lambda r: r.score, reverse=True)[:limit]
    
    async def search_by_author(self, author: str, limit: int = 10) -> list[RetrievalResult]:
        """Search papers by author."""
        results = []
        author_lower = author.lower()
        for paper in self.papers.values():
            if any(author_lower in a.lower() for a in paper.authors):
                results.append(RetrievalResult(
                    paper_metadata=paper,
                    retrieval_method="metadata",
                    score=1.0,
                ))
        
        return results[:limit]
