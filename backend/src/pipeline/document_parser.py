import asyncio
from typing import Optional
from pathlib import Path
import pypdf
from docling.document_converter import DocumentConverter
from docling.datamodel.base_models import ConversionStatus
from ..models.paper import PaperContent, Section, PaperMetadata


class DocumentParser:
    """Parse PDFs into structured sections using Docling."""
    
    def __init__(self):
        self.converter = DocumentConverter()
    
    async def parse_pdf(self, pdf_path: str, paper_metadata: PaperMetadata) -> Optional[PaperContent]:
        """
        Parse a PDF into structured sections.
        
        Args:
            pdf_path: Path to the PDF file
            paper_metadata: Metadata about the paper
        
        Returns:
            PaperContent with sections, or None if parsing failed
        """
        try:
            # Run docling conversion in executor to avoid blocking
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                self._convert_document,
                pdf_path
            )
            
            if result.status != ConversionStatus.SUCCESS:
                print(f"Failed to convert {pdf_path}: {result.status}")
                return None
            
            # Extract text and structure sections
            sections = self._extract_sections(result.document)
            raw_text = result.document.export_to_markdown()
            
            return PaperContent(
                paper_id=paper_metadata.paper_id,
                title=paper_metadata.title,
                raw_text=raw_text,
                sections=sections,
                pdf_path=pdf_path,
            )
        except Exception as e:
            print(f"Error parsing PDF {pdf_path}: {e}")
            return None
    
    def _convert_document(self, pdf_path: str):
        """Convert document using Docling."""
        return self.converter.convert(pdf_path)
    
    def _extract_sections(self, document) -> list[Section]:
        """
        Extract sections from a Docling document.
        
        This creates a hierarchical structure of sections with their content.
        """
        sections = []
        section_counter = 0
        
        # Simplified section extraction - traverse document structure
        # This would need to be customized based on actual document structure
        for item in document.iter_all():
            # This is a simplified example - actual implementation depends on Docling API
            pass
        
        return sections
    
    async def parse_pdfs(
        self,
        pdf_paths: dict[str, str],  # paper_id -> pdf_path
        papers_metadata: dict[str, PaperMetadata],  # paper_id -> metadata
        max_concurrent: int = 2
    ) -> dict[str, PaperContent]:
        """
        Parse multiple PDFs concurrently.
        
        Returns:
            Dictionary mapping paper_id to PaperContent
        """
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def _parse_with_semaphore(paper_id, pdf_path):
            async with semaphore:
                metadata = papers_metadata.get(paper_id)
                if not metadata:
                    return paper_id, None
                return paper_id, await self.parse_pdf(pdf_path, metadata)
        
        tasks = [
            _parse_with_semaphore(paper_id, pdf_path)
            for paper_id, pdf_path in pdf_paths.items()
        ]
        results = await asyncio.gather(*tasks)
        
        return {
            paper_id: content
            for paper_id, content in results
            if content is not None
        }
