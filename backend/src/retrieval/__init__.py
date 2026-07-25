from typing import Optional
import os
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from ..models.paper import PaperContent, Section, RetrievalResult, PaperMetadata


class VectorIndex:
    """Manages vector indexing with Qdrant."""
    
    def __init__(self, qdrant_url: str = "http://localhost:6333", collection_name: str = "papers"):
        self.client = QdrantClient(url=qdrant_url)
        self.collection_name = collection_name
        self.vector_size = 384  # For most embedding models
        self.initialized = False
    
    async def initialize(self):
        """Initialize the collection if it doesn't exist."""
        try:
            self.client.get_collection(self.collection_name)
            self.initialized = True
        except:
            # Collection doesn't exist, create it
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(size=self.vector_size, distance=Distance.COSINE),
            )
            self.initialized = True
    
    async def index_section(self, section: Section, embedding: list[float], section_index: int):
        """Add a section to the vector index."""
        point = PointStruct(
            id=hash(f"{section.section_id}_{section_index}") % (10 ** 8),
            vector=embedding,
            payload={
                "paper_id": section.paper_id,
                "section_id": section.section_id,
                "title": section.title,
                "content": section.content[:1000],  # Store preview
                "tags": section.tags,
                "level": section.level,
            },
        )
        self.client.upsert(
            collection_name=self.collection_name,
            points=[point],
        )
    
    async def index_paper(self, paper_content: PaperContent, embeddings: dict[str, list[float]]):
        """Index all sections of a paper."""
        if not self.initialized:
            await self.initialize()
        
        for i, section in enumerate(paper_content.sections):
            section_key = section.section_id
            if section_key in embeddings:
                await self.index_section(section, embeddings[section_key], i)
    
    async def search(self, query_embedding: list[float], limit: int = 10) -> list[dict]:
        """Search for similar sections."""
        if not self.initialized:
            await self.initialize()
        
        results = self.client.search(
            collection_name=self.collection_name,
            query_vector=query_embedding,
            limit=limit,
        )
        
        return [
            {
                "score": result.score,
                "payload": result.payload,
            }
            for result in results
        ]


class DocumentStore:
    """Store and retrieve full document sections (DocTags-based)."""
    
    def __init__(self):
        self.documents: dict[str, PaperContent] = {}
        self.sections_index: dict[str, Section] = {}
    
    async def add_paper(self, paper_content: PaperContent):
        """Add a paper to the document store."""
        self.documents[paper_content.paper_id] = paper_content
        
        # Index all sections
        for section in paper_content.sections:
            self.sections_index[section.section_id] = section
    
    async def get_paper(self, paper_id: str) -> Optional[PaperContent]:
        """Get a paper by ID."""
        return self.documents.get(paper_id)
    
    async def get_section(self, section_id: str) -> Optional[Section]:
        """Get a section by ID."""
        return self.sections_index.get(section_id)
    
    async def search_by_tag(self, tag_type: str, tag_value: str, limit: int = 10) -> list[Section]:
        """Search sections by tag."""
        results = []
        for section in self.sections_index.values():
            if tag_type in section.tags:
                if tag_value in section.tags[tag_type]:
                    results.append(section)
                    if len(results) >= limit:
                        break
        return results
    
    async def get_paper_sections(self, paper_id: str) -> list[Section]:
        """Get all sections of a paper."""
        paper = self.documents.get(paper_id)
        return paper.sections if paper else []
