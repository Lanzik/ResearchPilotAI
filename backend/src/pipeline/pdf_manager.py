import asyncio
import os
import aiohttp
from pathlib import Path
from typing import Optional
from datetime import datetime
from ..models.paper import PaperMetadata


class PDFManager:
    """Manage PDF downloads and storage."""
    
    def __init__(self, cache_dir: str = "./pdf_cache"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
    
    def _get_pdf_path(self, paper_id: str) -> Path:
        """Get the local path for a paper's PDF."""
        return self.cache_dir / f"{paper_id}.pdf"
    
    def _get_pdf_url(self, paper_metadata: PaperMetadata) -> str:
        """Get the PDF download URL from paper metadata."""
        if paper_metadata.source.value == "arxiv":
            # Convert abstract URL to PDF URL
            arxiv_id = paper_metadata.paper_id
            return f"https://arxiv.org/pdf/{arxiv_id}.pdf"
        return ""
    
    async def download_pdf(self, paper_metadata: PaperMetadata) -> Optional[str]:
        """
        Download a PDF for the given paper.
        
        Returns:
            Path to the downloaded PDF, or None if download failed
        """
        pdf_path = self._get_pdf_path(paper_metadata.paper_id)
        
        # Check if already cached
        if pdf_path.exists():
            return str(pdf_path)
        
        pdf_url = self._get_pdf_url(paper_metadata)
        if not pdf_url:
            return None
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(pdf_url, timeout=aiohttp.ClientTimeout(total=30)) as resp:
                    if resp.status == 200:
                        content = await resp.read()
                        with open(pdf_path, 'wb') as f:
                            f.write(content)
                        return str(pdf_path)
                    else:
                        print(f"Failed to download {paper_metadata.paper_id}: HTTP {resp.status}")
                        return None
        except asyncio.TimeoutError:
            print(f"Timeout downloading {paper_metadata.paper_id}")
            return None
        except Exception as e:
            print(f"Error downloading {paper_metadata.paper_id}: {e}")
            return None
    
    async def download_papers(
        self,
        papers: list[PaperMetadata],
        max_concurrent: int = 3
    ) -> dict[str, str]:
        """
        Download multiple PDFs concurrently.
        
        Returns:
            Dictionary mapping paper_id to PDF path
        """
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def _download_with_semaphore(paper):
            async with semaphore:
                return paper.paper_id, await self.download_pdf(paper)
        
        tasks = [_download_with_semaphore(p) for p in papers]
        results = await asyncio.gather(*tasks)
        
        return {paper_id: path for paper_id, path in results if path}
    
    def get_pdf_path(self, paper_id: str) -> Optional[str]:
        """Get the path to a cached PDF, or None if not available."""
        pdf_path = self._get_pdf_path(paper_id)
        return str(pdf_path) if pdf_path.exists() else None
    
    def clear_cache(self):
        """Clear all cached PDFs."""
        for pdf_file in self.cache_dir.glob("*.pdf"):
            pdf_file.unlink()
