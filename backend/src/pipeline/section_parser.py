from dataclasses import dataclass
from typing import Optional
from ..models.paper import PaperContent, Section


@dataclass
class DocTag:
    """A tag applied to document sections."""
    tag_type: str  # e.g., "concept", "method", "finding", "limitation"
    value: str
    confidence: float = 1.0


class SectionTagger:
    """Apply semantic tags to document sections."""
    
    def __init__(self):
        # Define tag categories and keywords for classification
        self.tag_patterns = {
            "concepts": [
                "concept", "framework", "model", "approach", "method",
                "algorithm", "architecture", "system", "theory"
            ],
            "methods": [
                "experiment", "evaluation", "metric", "dataset", "baseline",
                "comparison", "analysis", "test", "validation"
            ],
            "findings": [
                "result", "finding", "conclusion", "observation", "demonstrate",
                "show", "achieve", "improve", "outperform"
            ],
            "limitations": [
                "limitation", "challenge", "problem", "issue", "future work",
                "drawback", "shortcoming"
            ],
        }
    
    def tag_section(self, section: Section) -> Section:
        """
        Analyze a section and assign semantic tags.
        
        Args:
            section: The section to tag
        
        Returns:
            Updated section with tags
        """
        content_lower = section.content.lower()
        tags = {}
        
        for tag_category, keywords in self.tag_patterns.items():
            matching_keywords = [
                kw for kw in keywords
                if kw in content_lower
            ]
            if matching_keywords:
                tags[tag_category] = matching_keywords
        
        section.tags = tags
        return section
    
    def tag_content(self, paper_content: PaperContent) -> PaperContent:
        """Tag all sections in a paper."""
        for section in paper_content.sections:
            self.tag_section(section)
        return paper_content


class SectionAwareParser:
    """Convert raw text into section-aware structure with tags."""
    
    def __init__(self):
        self.tagger = SectionTagger()
    
    def parse_into_sections(
        self,
        text: str,
        title: str,
        paper_id: str
    ) -> list[Section]:
        """
        Parse text into hierarchical sections.
        
        This is a simplified implementation. In production, you'd want
        more sophisticated section detection (e.g., regex patterns for
        common academic section headers).
        """
        sections = []
        section_id_counter = 0
        
        # Simple split by common section headers
        section_headers = [
            r"^(introduction|abstract|related work|method|results?|"
            r"discussion|conclusion|references|appendix)(?:\s|$)",
        ]
        
        # Split into sections (simplified approach)
        lines = text.split('\n')
        current_section = None
        current_content = []
        
        for line in lines:
            # Check if this is a section header (simplified)
            if line.strip() and any(
                word in line.lower() for word in
                ["introduction", "abstract", "related", "method", "result",
                 "discussion", "conclusion", "references", "appendix"]
            ):
                # Save previous section
                if current_section:
                    current_section.content = '\n'.join(current_content)
                    sections.append(current_section)
                
                # Start new section
                section_id_counter += 1
                current_section = Section(
                    section_id=f"{paper_id}_sec_{section_id_counter}",
                    paper_id=paper_id,
                    title=line.strip(),
                    level=0,
                    content="",
                )
                current_content = []
            elif current_section:
                current_content.append(line)
        
        # Save last section
        if current_section:
            current_section.content = '\n'.join(current_content)
            sections.append(current_section)
        
        # Tag all sections
        for section in sections:
            self.tagger.tag_section(section)
        
        return sections if sections else [
            Section(
                section_id=f"{paper_id}_sec_1",
                paper_id=paper_id,
                title="Full Content",
                level=0,
                content=text,
            )
        ]
