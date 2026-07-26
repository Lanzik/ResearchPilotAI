"""
Doctags Converter - Convert parsed paper content to doctags format.

Doctags is a structured document format that represents documents as a hierarchy
of tagged elements (title, section, paragraph, figure, table, formula, etc.).
"""
import json
import re
from typing import Optional
from datetime import datetime
from pathlib import Path

from ..models.paper import PaperContent, Section
from ..models.downloaded_paper import (
    DoctagsDocument, DoctagsElement, DoctagsFormat, DownloadedPaper
)


class DoctagsConverter:
    """Convert parsed paper content to doctags format."""
    
    def __init__(self):
        # Patterns for detecting special elements in text
        self.figure_pattern = re.compile(r'(?:Figure|Fig\.)\s+\d+[.:]\s*.+', re.IGNORECASE)
        self.table_pattern = re.compile(r'Table\s+\d+[.:]\s*.+', re.IGNORECASE)
        self.formula_pattern = re.compile(r'\$\$.+?\$\$|\$.+?\$', re.DOTALL)
        self.citation_pattern = re.compile(r'\[\d+(?:,\s*\d+)*\]')
        self.reference_pattern = re.compile(r'^\[\d+\]\s+.+', re.MULTILINE)
    
    def convert_paper(self, paper: DownloadedPaper) -> DoctagsDocument:
        """
        Convert a DownloadedPaper to DoctagsDocument.
        
        Args:
            paper: The downloaded paper with parsed content
            
        Returns:
            DoctagsDocument in doctags format
        """
        elements = []
        
        # Add title
        elements.append(DoctagsElement(
            tag="title",
            content=paper.title,
            level=0,
            attributes={"paper_id": paper.paper_id}
        ))
        
        # Add authors
        elements.append(DoctagsElement(
            tag="authors",
            content=", ".join(paper.authors),
            level=0,
            attributes={"count": len(paper.authors)}
        ))
        
        # Add abstract
        if paper.abstract:
            elements.append(DoctagsElement(
                tag="abstract",
                content=paper.abstract,
                level=0
            ))
        
        # Add metadata
        elements.append(DoctagsElement(
            tag="metadata",
            content="",
            level=0,
            attributes={
                "paper_id": paper.paper_id,
                "published": paper.published.isoformat() if paper.published else None,
                "url": paper.url,
                "source": paper.source,
                "categories": paper.categories,
                "citations_count": paper.citations_count,
                "influence_score": paper.influence_score,
            }
        ))
        
        # Convert sections
        if paper.sections:
            for section in paper.sections:
                section_elements = self._convert_section(section)
                elements.extend(section_elements)
        elif paper.raw_text:
            # If no sections, treat raw text as paragraphs
            paragraphs = self._split_into_paragraphs(paper.raw_text)
            for i, para in enumerate(paragraphs):
                elements.append(DoctagsElement(
                    tag="paragraph",
                    content=para,
                    level=0,
                    attributes={"paragraph_index": i}
                ))
        
        # Add references if present in raw text
        if paper.raw_text:
            references = self._extract_references(paper.raw_text)
            if references:
                ref_element = DoctagsElement(
                    tag="references",
                    content="",
                    level=0,
                    children=[DoctagsElement(tag="reference", content=ref, level=1) for ref in references]
                )
                elements.append(ref_element)
        
        return DoctagsDocument(
            paper_id=paper.paper_id,
            title=paper.title,
            authors=paper.authors,
            published=paper.published,
            abstract=paper.abstract or "",
            elements=elements,
            metadata={
                "source": paper.source,
                "categories": paper.categories,
                "url": paper.url,
                "citations_count": paper.citations_count,
                "influence_score": paper.influence_score,
                "tags": paper.tags,
                "notes": paper.notes,
            },
            converted_at=datetime.now()
        )
    
    def _convert_section(self, section: Section) -> list[DoctagsElement]:
        """Convert a Section to doctags elements."""
        elements = []
        
        # Add section header
        section_element = DoctagsElement(
            tag="section",
            content=section.title,
            level=section.level,
            attributes={
                "section_id": section.section_id,
                "paper_id": section.paper_id,
            }
        )
        
        # Process section content
        content_elements = self._parse_content(section.content)
        section_element.children = content_elements
        
        # Add subsections recursively
        for subsection in section.subsections:
            subsection_elements = self._convert_section(subsection)
            section_element.children.extend(subsection_elements)
        
        elements.append(section_element)
        return elements
    
    def _parse_content(self, content: str) -> list[DoctagsElement]:
        """Parse section content into doctags elements."""
        elements = []
        
        # Split content into lines
        lines = content.split('\n')
        current_paragraph = []
        
        for line in lines:
            line = line.strip()
            if not line:
                # Empty line - end current paragraph
                if current_paragraph:
                    para_text = ' '.join(current_paragraph)
                    elements.append(self._create_paragraph_element(para_text))
                    current_paragraph = []
                continue
            
            # Check for special elements
            if self.figure_pattern.match(line):
                if current_paragraph:
                    para_text = ' '.join(current_paragraph)
                    elements.append(self._create_paragraph_element(para_text))
                    current_paragraph = []
                elements.append(DoctagsElement(
                    tag="figure",
                    content=line,
                    level=0,
                    attributes={"caption": line}
                ))
            elif self.table_pattern.match(line):
                if current_paragraph:
                    para_text = ' '.join(current_paragraph)
                    elements.append(self._create_paragraph_element(para_text))
                    current_paragraph = []
                elements.append(DoctagsElement(
                    tag="table",
                    content=line,
                    level=0,
                    attributes={"caption": line}
                ))
            elif self.formula_pattern.search(line):
                # Check if line is primarily a formula
                if self._is_formula_line(line):
                    if current_paragraph:
                        para_text = ' '.join(current_paragraph)
                        elements.append(self._create_paragraph_element(para_text))
                        current_paragraph = []
                    elements.append(DoctagsElement(
                        tag="formula",
                        content=line,
                        level=0
                    ))
                else:
                    current_paragraph.append(line)
            else:
                current_paragraph.append(line)
        
        # Don't forget the last paragraph
        if current_paragraph:
            para_text = ' '.join(current_paragraph)
            elements.append(self._create_paragraph_element(para_text))
        
        return elements
    
    def _create_paragraph_element(self, text: str) -> DoctagsElement:
        """Create a paragraph element, detecting special content."""
        # Check for citations
        citations = self.citation_pattern.findall(text)
        
        return DoctagsElement(
            tag="paragraph",
            content=text,
            level=0,
            attributes={
                "citations": citations,
                "word_count": len(text.split()),
            } if citations else {"word_count": len(text.split())}
        )
    
    def _is_formula_line(self, line: str) -> bool:
        """Check if a line is primarily a mathematical formula."""
        # Count formula characters vs regular text
        formula_chars = len(self.formula_pattern.findall(line))
        text_chars = len(line) - sum(len(m) for m in self.formula_pattern.findall(line))
        return formula_chars > text_chars * 0.5
    
    def _split_into_paragraphs(self, text: str) -> list[str]:
        """Split raw text into paragraphs."""
        # Split by double newlines
        paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]
        return paragraphs
    
    def _extract_references(self, text: str) -> list[str]:
        """Extract reference entries from text."""
        references = []
        for match in self.reference_pattern.finditer(text):
            references.append(match.group().strip())
        return references
    
    def export_to_format(self, document: DoctagsDocument, format: DoctagsFormat) -> str:
        """
        Export doctags document to specified format.
        
        Args:
            document: The doctags document
            format: Output format
            
        Returns:
            Formatted string
        """
        if format == DoctagsFormat.JSON:
            return self._to_json(document)
        elif format == DoctagsFormat.MARKDOWN:
            return self._to_markdown(document)
        elif format == DoctagsFormat.XML:
            return self._to_xml(document)
        elif format == DoctagsFormat.HTML:
            return self._to_html(document)
        else:
            raise ValueError(f"Unsupported format: {format}")
    
    def _to_json(self, document: DoctagsDocument) -> str:
        """Export to JSON format."""
        def element_to_dict(elem: DoctagsElement) -> dict:
            return {
                "tag": elem.tag,
                "content": elem.content,
                "level": elem.level,
                "attributes": elem.attributes,
                "children": [element_to_dict(c) for c in elem.children]
            }
        
        data = {
            "paper_id": document.paper_id,
            "title": document.title,
            "authors": document.authors,
            "published": document.published.isoformat() if document.published else None,
            "abstract": document.abstract,
            "elements": [element_to_dict(e) for e in document.elements],
            "metadata": document.metadata,
            "converted_at": document.converted_at.isoformat(),
            "format_version": document.format_version,
        }
        return json.dumps(data, indent=2, ensure_ascii=False)
    
    def _to_markdown(self, document: DoctagsDocument) -> str:
        """Export to Markdown format."""
        lines = []
        
        # Title
        lines.append(f"# {document.title}\n")
        
        # Authors
        lines.append(f"**Authors:** {', '.join(document.authors)}\n")
        
        # Published
        if document.published:
            lines.append(f"**Published:** {document.published.strftime('%Y-%m-%d')}\n")
        
        # Abstract
        if document.abstract:
            lines.append("## Abstract\n")
            lines.append(f"{document.abstract}\n")
        
        # Elements
        for element in document.elements:
            lines.append(self._element_to_markdown(element, 0))
        
        return '\n'.join(lines)
    
    def _element_to_markdown(self, element: DoctagsElement, depth: int) -> str:
        """Convert element to markdown."""
        lines = []
        indent = "  " * depth
        
        if element.tag == "section":
            level = min(element.level + 2, 6)  # h2-h6
            lines.append(f"{indent}{'#' * level} {element.content}")
        elif element.tag == "paragraph":
            lines.append(f"{indent}{element.content}")
        elif element.tag == "figure":
            lines.append(f"{indent}![Figure]({element.attributes.get('caption', 'figure')})")
        elif element.tag == "table":
            lines.append(f"{indent}[Table: {element.attributes.get('caption', 'table')}]")
        elif element.tag == "formula":
            lines.append(f"{indent}$${element.content}$$")
        elif element.tag == "reference":
            lines.append(f"{indent}- {element.content}")
        elif element.tag == "references":
            lines.append(f"{indent}## References")
            for child in element.children:
                lines.append(self._element_to_markdown(child, depth + 1))
        elif element.tag in ["title", "authors", "abstract", "metadata"]:
            # Skip these as they're handled at document level
            pass
        else:
            lines.append(f"{indent}{element.content}")
        
        # Process children
        for child in element.children:
            lines.append(self._element_to_markdown(child, depth + 1))
        
        return '\n'.join(lines)
    
    def _to_xml(self, document: DoctagsDocument) -> str:
        """Export to XML format."""
        lines = ['<?xml version="1.0" encoding="UTF-8"?>']
        lines.append(f'<doctags version="{document.format_version}">')
        lines.append(f'  <paper id="{document.paper_id}">')
        lines.append(f'    <title>{self._escape_xml(document.title)}</title>')
        lines.append(f'    <authors>{", ".join(self._escape_xml(a) for a in document.authors)}</authors>')
        if document.published:
            lines.append(f'    <published>{document.published.isoformat()}</published>')
        if document.abstract:
            lines.append(f'    <abstract>{self._escape_xml(document.abstract)}</abstract>')
        
        for element in document.elements:
            lines.append(self._element_to_xml(element, 2))
        
        lines.append('  </paper>')
        lines.append('</doctags>')
        return '\n'.join(lines)
    
    def _element_to_xml(self, element: DoctagsElement, indent: int) -> str:
        """Convert element to XML."""
        spaces = "  " * indent
        attrs = ' '.join(f'{k}="{self._escape_xml(str(v))}"' for k, v in element.attributes.items())
        attr_str = f" {attrs}" if attrs else ""
        
        if element.children:
            lines = [f"{spaces}<{element.tag}{attr_str}>"]
            if element.content:
                lines.append(f"{spaces}  <content>{self._escape_xml(element.content)}</content>")
            for child in element.children:
                lines.append(self._element_to_xml(child, indent + 1))
            lines.append(f"{spaces}</{element.tag}>")
            return '\n'.join(lines)
        else:
            content = self._escape_xml(element.content) if element.content else ""
            return f"{spaces}<{element.tag}{attr_str}>{content}</{element.tag}>"
    
    def _to_html(self, document: DoctagsDocument) -> str:
        """Export to HTML format."""
        lines = [
            '<!DOCTYPE html>',
            '<html>',
            '<head>',
            f'  <title>{self._escape_html(document.title)}</title>',
            '  <meta charset="utf-8">',
            '  <style>',
            '    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; max-width: 800px; margin: 0 auto; padding: 20px; }',
            '    .section { margin: 20px 0; }',
            '    .figure, .table { text-align: center; margin: 20px 0; }',
            '    .formula { font-family: "Times New Roman", serif; text-align: center; margin: 10px 0; }',
            '    .reference { margin: 5px 0; }',
            '    .metadata { color: #666; font-size: 0.9em; }',
            '  </style>',
            '</head>',
            '<body>',
        ]
        
        lines.append(f'  <h1>{self._escape_html(document.title)}</h1>')
        lines.append(f'  <p class="metadata">Authors: {", ".join(self._escape_html(a) for a in document.authors)}</p>')
        if document.published:
            lines.append(f'  <p class="metadata">Published: {document.published.strftime("%Y-%m-%d")}</p>')
        if document.abstract:
            lines.append('  <h2>Abstract</h2>')
            lines.append(f'  <p>{self._escape_html(document.abstract)}</p>')
        
        for element in document.elements:
            lines.append(self._element_to_html(element, 1))
        
        lines.extend(['</body>', '</html>'])
        return '\n'.join(lines)
    
    def _element_to_html(self, element: DoctagsElement, depth: int) -> str:
        """Convert element to HTML."""
        indent = "  " * depth
        
        if element.tag == "section":
            level = min(element.level + 2, 6)
            html = f"{indent}<h{level}>{self._escape_html(element.content)}</h{level}>"
        elif element.tag == "paragraph":
            html = f"{indent}<p>{self._escape_html(element.content)}</p>"
        elif element.tag == "figure":
            html = f'{indent}<div class="figure"><p>Figure: {self._escape_html(element.attributes.get("caption", ""))}</p></div>'
        elif element.tag == "table":
            html = f'{indent}<div class="table"><p>Table: {self._escape_html(element.attributes.get("caption", ""))}</p></div>'
        elif element.tag == "formula":
            html = f'{indent}<div class="formula">{self._escape_html(element.content)}</div>'
        elif element.tag == "reference":
            html = f'{indent}<div class="reference">{self._escape_html(element.content)}</div>'
        elif element.tag == "references":
            html = f"{indent}<h2>References</h2>"
            for child in element.children:
                html += '\n' + self._element_to_html(child, depth + 1)
        else:
            html = f"{indent}<div>{self._escape_html(element.content)}</div>"
        
        # Process children
        for child in element.children:
            if element.tag != "references":  # Already handled
                html += '\n' + self._element_to_html(child, depth + 1)
        
        return html
    
    def _escape_xml(self, text: str) -> str:
        """Escape XML special characters."""
        return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;').replace("'", '&apos;')
    
    def _escape_html(self, text: str) -> str:
        """Escape HTML special characters."""
        return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;').replace("'", '&#39;')


def convert_paper_to_doctags(paper: DownloadedPaper, format: DoctagsFormat = DoctagsFormat.JSON) -> str:
    """
    Convenience function to convert a paper to doctags format.
    
    Args:
        paper: The downloaded paper
        format: Output format
        
    Returns:
        Formatted doctags string
    """
    converter = DoctagsConverter()
    document = converter.convert_paper(paper)
    return converter.export_to_format(document, format)
