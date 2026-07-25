import asyncio
from typing import Optional
from ..models.paper import RetrievalResult, PaperMetadata, PaperContent
from .search_strategies import SemanticSearch, BM25Search, MetadataSearch
from .ranker import Ranker
from ..pipeline.arxiv_search import ArxivSearcher
from ..pipeline.pdf_manager import PDFManager
from ..pipeline.document_parser import DocumentParser
from ..pipeline.section_parser import SectionAwareParser


class AgenticSearch:
    """Orchestrates multi-strategy search and retrieval."""
    
    def __init__(self):
        self.semantic_search = SemanticSearch()
        self.bm25_search = BM25Search()
        self.metadata_search = MetadataSearch()
        self.ranker = Ranker()
        
        self.arxiv_searcher = ArxivSearcher()
        self.pdf_manager = PDFManager()
        self.document_parser = DocumentParser()
        self.section_parser = SectionAwareParser()
    
    async def search(
        self,
        query: str,
        max_papers: int = 10,
        max_results: int = 20,
        enable_pdf_download: bool = True,
        enable_parsing: bool = True,
    ) -> list[RetrievalResult]:
        """
        Execute comprehensive search across all strategies.
        
        Pipeline:
        1. Search metadata (arXiv)
        2. Rank/rerank candidates
        3. Download PDFs (optional)
        4. Parse documents (optional)
        5. Search semantically across documents
        6. Search with BM25
        7. Final reranking
        """
        
        # Stage 1: Search and rank papers by metadata
        papers = await self.arxiv_searcher.search(query, max_results=max_papers)
        ranked_papers = await self.ranker.rank_papers(papers, query)
        
        # Index for metadata search
        self.metadata_search.index_papers(ranked_papers)
        
        results = [
            RetrievalResult(
                paper_metadata=paper,
                retrieval_method="metadata",
                score=paper.rank_score or 0.5,
            )
            for paper in ranked_papers
        ]
        
        if not enable_pdf_download:
            return await self.ranker.rerank_results(results, query)
        
        # Stage 2: Download PDFs for top candidates
        pdf_paths = await self.pdf_manager.download_papers(
            {p.paper_id: p for p in ranked_papers},
            max_concurrent=3
        )
        
        if not enable_parsing:
            return await self.ranker.rerank_results(results, query)
        
        # Stage 3: Parse documents
        papers_metadata = {p.paper_id: p for p in ranked_papers}
        parsed_papers = await self.document_parser.parse_pdfs(
            pdf_paths,
            papers_metadata,
            max_concurrent=2
        )
        
        # Stage 4: Parse sections and embed
        section_embeddings = {}
        all_sections = []
        
        for paper_id, paper_content in parsed_papers.items():
            # Parse into sections if not already done
            if not paper_content.sections:
                paper_content.sections = self.section_parser.parse_into_sections(
                    paper_content.raw_text,
                    paper_content.title,
                    paper_id
                )
            
            all_sections.extend(paper_content.sections)
        
        # Embed sections for semantic search
        if all_sections:
            section_texts = [s.content[:500] for s in all_sections]  # Use first 500 chars
            embeddings = await self.semantic_search.embed_texts(section_texts)
            for section, embedding in zip(all_sections, embeddings):
                section_embeddings[section.section_id] = embedding
        
        # Index sections for BM25
        self.bm25_search.index_sections(all_sections)
        
        # Stage 5: Search semantically across documents
        semantic_results = await self.semantic_search.search(query, limit=max_results)
        semantic_result_objects = [
            RetrievalResult(
                paper_metadata=papers_metadata.get(r["payload"]["paper_id"]),
                retrieval_method="semantic",
                score=r["score"],
                evidence_sections=[next(
                    s for s in all_sections if s.section_id == r["payload"]["section_id"]
                )] if r["payload"]["section_id"] in [s.section_id for s in all_sections] else [],
            )
            for r in semantic_results
            if r["payload"]["paper_id"] in papers_metadata
        ]
        
        # Stage 6: BM25 search
        bm25_results = await self.bm25_search.search(query, limit=max_results)
        bm25_result_objects = [
            RetrievalResult(
                paper_metadata=papers_metadata.get(r["payload"]["paper_id"]),
                retrieval_method="bm25",
                score=r["score"],
            )
            for r in bm25_results
            if r["payload"]["paper_id"] in papers_metadata
        ]
        
        # Combine all results
        all_results = results + semantic_result_objects + bm25_result_objects
        
        # Stage 7: Final reranking
        final_results = await self.ranker.rerank_results(all_results, query)
        
        # Remove duplicates, keeping highest score
        seen = set()
        unique_results = []
        for result in final_results:
            if result.paper_metadata.paper_id not in seen:
                seen.add(result.paper_metadata.paper_id)
                unique_results.append(result)
        
        return unique_results[:max_results]
    
    async def search_with_evidence(
        self,
        query: str,
        max_papers: int = 10,
        max_results: int = 20,
    ) -> tuple[list[RetrievalResult], dict[str, PaperContent]]:
        """
        Search and return results with full document content.
        """
        results = await self.search(
            query,
            max_papers=max_papers,
            max_results=max_results,
            enable_pdf_download=True,
            enable_parsing=True,
        )
        
        # Collect parsed documents
        documents = {}
        for result in results:
            if result.content:
                documents[result.paper_metadata.paper_id] = result.content
        
        return results, documents
