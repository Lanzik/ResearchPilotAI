# services/paper_downloader.py
import os
import requests
from datetime import datetime
from typing import Optional, Dict

class PaperDownloadService:
    """Handles downloading papers from external sources"""
    
    def download_paper(self, paper_url: str, paper_id: str) -> str:
        """Download paper and save temporarily"""
        response = requests.get(paper_url)
        response.raise_for_status()
        
        temp_path = f"/tmp/papers/{paper_id}.pdf"
        os.makedirs(os.path.dirname(temp_path), exist_ok=True)
        
        with open(temp_path, 'wb') as f:
            f.write(response.content)
        
        return temp_path

# services/doctags_converter.py
from pydantic import BaseModel
from typing import List, Optional

class DocTag(BaseModel):
    """DocTags format specification"""
    id: str
    title: str
    authors: List[str]
    abstract: str
    content: str
    source_url: str
    download_date: str
    tags: List[str]
    metadata: Dict

class DocTagsConverter:
    """Converts PDF/papers to DocTags format"""
    
    def convert_to_doctags(self, pdf_path: str, paper_metadata: Dict) -> DocTag:
        """Extract text from PDF and structure as DocTag"""
        # Install: pip install PyPDF2 pdfplumber
        import pdfplumber
        
        text_content = ""
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                text_content += page.extract_text()
        
        doctag = DocTag(
            id=paper_metadata.get('id'),
            title=paper_metadata.get('title'),
            authors=paper_metadata.get('authors', []),
            abstract=paper_metadata.get('abstract', ''),
            content=text_content,
            source_url=paper_metadata.get('url'),
            download_date=datetime.now().isoformat(),
            tags=paper_metadata.get('tags', []),
            metadata={
                'pages': len(pdf.pages),
                'format': 'doctags_v1'
            }
        )
        
        return doctag