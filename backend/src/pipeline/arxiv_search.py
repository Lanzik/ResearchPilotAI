import asyncio
import arxiv
from typing import Optional
from datetime import datetime
from ..models.paper import PaperMetadata, PaperSource


class ArxivSearcher:
    """Search for papers on arXiv."""
    
    def __init__(self):
        self.client = arxiv.Client()
    
    async def search(
        self,
        query: str,
        max_results: int = 20,
        sort_by: str = "relevance",
        sort_order: str = "descending"
    ) -> list[PaperMetadata]:
        """
        Search arXiv for papers matching the query.
        
        Args:
            query: Search query string
            max_results: Maximum number of results to return
            sort_by: "relevance", "lastUpdatedDate", or "submittedDate"
            sort_order: "ascending" or "descending"
        
        Returns:
            List of PaperMetadata objects
        """
        # Map our sort options to arxiv client options
        sort_map = {
            "relevance": arxiv.SortCriterion.Relevance,
            "lastUpdatedDate": arxiv.SortCriterion.LastUpdatedDate,
            "submittedDate": arxiv.SortCriterion.SubmittedDate,
        }
        
        order_map = {
            "ascending": arxiv.SortOrder.Ascending,
            "descending": arxiv.SortOrder.Descending,
        }
        
        search = arxiv.Search(
            query=query,
            max_results=max_results,
            sort_by=sort_map.get(sort_by, arxiv.SortCriterion.Relevance),
            sort_order=order_map.get(sort_order, arxiv.SortOrder.Descending),
        )
        
        papers = []
        loop = asyncio.get_event_loop()
        
        # Run in executor to avoid blocking
        def _search():
            results = []
            for paper in self.client.results(search):
                metadata = PaperMetadata(
                    paper_id=paper.entry_id.split('/abs/')[-1],
                    title=paper.title,
                    authors=[author.name for author in paper.authors],
                    published=paper.published,
                    abstract=paper.summary,
                    url=paper.entry_id,
                    source=PaperSource.ARXIV,
                    categories=paper.categories,
                )
                results.append(metadata)
            return results
        
        papers = await loop.run_in_executor(None, _search)
        return papers
    
    async def get_paper_by_id(self, paper_id: str) -> Optional[PaperMetadata]:
        """Get a specific paper by its arXiv ID."""
        try:
            papers = await self.search(f"arxiv:{paper_id}", max_results=1)
            return papers[0] if papers else None
        except Exception as e:
            print(f"Error fetching paper {paper_id}: {e}")
            return None
