import asyncio
from typing import Optional
from ..models.paper import RetrievalResult, PaperMetadata, PaperContent, Section


class Ranker:
    """Rank and rerank papers and results."""
    
    def __init__(self):
        pass
    
    async def rank_papers(
        self,
        papers: list[PaperMetadata],
        query: str,
        method: str = "combined"
    ) -> list[PaperMetadata]:
        """
        Rank papers by relevance.
        
        Methods:
            - "citations": Sort by citation count
            - "recency": Sort by publication date (newest first)
            - "combined": Weighted combination
        """
        if method == "citations":
            return sorted(
                papers,
                key=lambda p: p.citations_count or 0,
                reverse=True
            )
        elif method == "recency":
            return sorted(
                papers,
                key=lambda p: p.published,
                reverse=True
            )
        else:  # combined
            # Score based on relevance, citations, and recency
            scored = []
            for paper in papers:
                score = 0.0
                
                # Citation score (normalized)
                citations = paper.citations_count or 0
                score += min(citations / 100, 1.0) * 0.3
                
                # Recency score
                days_old = (asyncio.get_event_loop().time() * 1000 - paper.published.timestamp() * 1000) / (24 * 3600 * 1000)
                recency_score = max(0, 1 - (days_old / 3650))  # 10 year decay
                score += recency_score * 0.2
                
                # Query relevance (default to 0.5 without ML)
                score += 0.5 * 0.5
                
                paper.rank_score = score
                scored.append(paper)
            
            return sorted(scored, key=lambda p: p.rank_score or 0, reverse=True)
    
    async def rerank_results(
        self,
        results: list[RetrievalResult],
        query: str,
        method: str = "combined"
    ) -> list[RetrievalResult]:
        """
        Rerank retrieval results.
        
        Methods:
            - "score": Sort by retrieval score
            - "relevance": Sort by relevance to query
            - "combined": Weighted combination
        """
        if method == "score":
            return sorted(results, key=lambda r: r.score, reverse=True)
        
        elif method == "combined":
            # Rerank by combining multiple signals
            reranked = []
            for result in results:
                score = result.score * 0.7  # Retrieval score weight
                
                # Bonus for papers with more relevant evidence sections
                evidence_bonus = min(len(result.evidence_sections) / 5, 1.0) * 0.3
                score += evidence_bonus
                
                result.score = score
                reranked.append(result)
            
            return sorted(reranked, key=lambda r: r.score, reverse=True)
        
        else:
            return results
