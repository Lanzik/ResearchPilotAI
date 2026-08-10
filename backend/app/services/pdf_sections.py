"""Download a paper PDF and split text into *all* detected sections."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any

import httpx

logger = logging.getLogger(__name__)

# Preferred display order when sorting canonical aliases (document order still wins).
CANONICAL_ORDER = (
    "abstract",
    "introduction",
    "related_work",
    "methods",
    "experiments",
    "results",
    "discussion",
    "conclusion",
    "acknowledgments",
    "references",
    "appendix",
    "other",
)

# Map noisy heading variants → canonical key (optional label).
_HEADING_ALIASES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"^abstract\b", re.I), "abstract"),
    (re.compile(r"^introduction\b", re.I), "introduction"),
    (re.compile(r"^(?:related\s+work|background|prior\s+work)\b", re.I), "related_work"),
    (
        re.compile(r"^(?:method(?:s|ology)?|approach|materials?\s+and\s+methods)\b", re.I),
        "methods",
    ),
    (re.compile(r"^experiments?\b", re.I), "experiments"),
    (re.compile(r"^results?\b", re.I), "results"),
    (re.compile(r"^discussion\b", re.I), "discussion"),
    (
        re.compile(r"^(?:conclusions?|concluding\s+remarks|summary\s+and\s+conclusion)\b", re.I),
        "conclusion",
    ),
    (re.compile(r"^acknowledg?ements?\b", re.I), "acknowledgments"),
    (re.compile(r"^(?:references|bibliography|works\s+cited)\b", re.I), "references"),
    (re.compile(r"^appendix\b", re.I), "appendix"),
    (re.compile(r"^authors?\b", re.I), "authors"),
    (re.compile(r"^contributors?\b", re.I), "contributors"),
]

# "1 Introduction", "3.2 Multi-Head Attention", "IV. Experiments"
_NUMBERED_HEADING = re.compile(
    r"^\s*(?P<num>\d+(?:\.\d+){0,4}|[IVXLC]{1,8})"
    r"(?:[.\s)\-–—]+|\s+)"
    r"(?P<title>[A-Za-z][\w\s\-:&,/()+']{0,120}?)\s*$"
)

# Bare known / ALL-CAPS headings without numbers
_BARE_HEADING = re.compile(
    r"^\s*(?P<title>"
    r"ABSTRACT|INTRODUCTION|RELATED WORK|BACKGROUND|PRIOR WORK|"
    r"METHOD(?:S|OLOGY)?|APPROACH|MATERIALS AND METHODS|"
    r"EXPERIMENTS?|RESULTS?|DISCUSSION|"
    r"CONCLUSIONS?|CONCLUDING REMARKS|"
    r"ACKNOWLEDGEMENTS?|ACKNOWLEDGMENTS?|"
    r"REFERENCES|BIBLIOGRAPHY|APPENDIX(?:\s+[A-Z0-9]+)?|"
    r"AUTHORS?|CONTRIBUTORS?|"
    r"LIMITATIONS|ETHICS(?:\s+STATEMENT)?|BROADER IMPACT|"
    r"FUTURE WORK|SUPPLEMENTARY(?:\s+MATERIAL)?"
    r")\s*$",
    re.I,
)

# Standalone section number on its own line (title follows on the next line).
_SECTION_NUMBER_ONLY = re.compile(
    r"^\s*(?P<num>\d+(?:\.\d+){0,4}|[IVXLC]{1,8})\s*$"
)

_ALL_CAPS_HEADING = re.compile(r"^[A-Z][A-Z0-9 ,/&\-]{2,90}$")

# Captions / float labels must never open a new section.
_FALSE_POSITIVE = re.compile(
    r"^(?:"
    r"fig(?:ure)?s?|tab(?:le)?s?|"
    r"eq(?:uation)?|algorithm|proof|lemma|theorem|corollary|"
    r"listing|plate"
    r")\b",
    re.I,
)

# "Figure 1:", "Fig. 2.", "TABLE III — Results", bare "Figure 1"
_FLOAT_CAPTION = re.compile(
    r"^\s*(?P<kind>fig(?:ure)?s?|tab(?:le)?s?)\s*[.:]?\s*"
    r"(?P<num>\d+[a-z]?|[IVXLC]{1,8})?"
    r"(?:\s*[:.\-–—)]\s*|\s+|$)",
    re.I,
)

# In-body mentions used to label nearby unlabeled figure drawings.
_FIGURE_MENTION = re.compile(r"\b(?:fig(?:ure)?)\s*([0-9]+[a-z]?)\b", re.I)

# Measurement-like "titles" extracted from diagrams (e.g. "12.5 Hz").
_UNITISH_TITLE = re.compile(
    r"^(?:hz|khz|mhz|ghz|ms|s|kbps|mbps|fps|db|%|m|km|kg|mm|cm)$",
    re.I,
)

# Lines that are mostly symbols / math glyphs, not section titles.
_HAS_WORD = re.compile(r"[A-Za-z]{3,}")


DEFAULT_MAX_BYTES = 25 * 1024 * 1024
DEFAULT_TIMEOUT = 45.0

# Backward-compatible name used in older tests/docs.
SECTION_ORDER = CANONICAL_ORDER


@dataclass
class SectionItem:
    key: str
    heading: str
    body: str

    def to_dict(self) -> dict[str, str]:
        return {"key": self.key, "heading": self.heading, "body": self.body}


@dataclass
class ExtractedSections:
    title: str = ""
    paper_id: str = ""
    pdf_url: str | None = None
    source_abstract: str = ""
    full_text: str = ""
    full_text_chars: int = 0
    section_items: list[SectionItem] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    ok: bool = False

    @property
    def sections(self) -> dict[str, str]:
        return {item.key: item.body for item in self.section_items}

    def to_dict(self) -> dict[str, Any]:
        sections = {item.key: item.body for item in self.section_items}
        order = [item.key for item in self.section_items]
        headings = {item.key: item.heading for item in self.section_items}
        return {
            "ok": self.ok,
            "paper_id": self.paper_id,
            "title": self.title,
            "pdf_url": self.pdf_url,
            "source_abstract": self.source_abstract,
            "full_text": self.full_text,
            "full_text_chars": self.full_text_chars,
            "sections": sections,
            "section_headings": headings,
            "section_order": order,
            "section_items": [item.to_dict() for item in self.section_items],
            "warnings": self.warnings,
            "text_template": format_sections_template(
                title=self.title,
                paper_id=self.paper_id,
                pdf_url=self.pdf_url,
                section_items=self.section_items,
                warnings=self.warnings,
                full_text=self.full_text,
            ),
        }


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return slug[:80] or "section"


def _canonical_key(title: str) -> str | None:
    cleaned = re.sub(r"\s+", " ", title.strip()).strip(" .:;-–—")
    for pattern, key in _HEADING_ALIASES:
        if pattern.search(cleaned):
            return key
    return None


def _unique_key(base: str, used: set[str]) -> str:
    if base not in used:
        used.add(base)
        return base
    n = 2
    while f"{base}_{n}" in used:
        n += 1
    key = f"{base}_{n}"
    used.add(key)
    return key


def format_sections_template(
    *,
    title: str,
    paper_id: str = "",
    pdf_url: str | None = None,
    section_items: list[SectionItem] | None = None,
    sections: dict[str, str] | None = None,
    warnings: list[str] | None = None,
    full_text: str | None = None,
    include_full_text: bool = True,
) -> str:
    """Plain-text template with every detected section (full body)."""
    lines = [
        "=" * 72,
        "PAPER SECTION EXTRACT",
        "=" * 72,
        f"Title: {title or '(unknown)'}",
    ]
    if paper_id:
        lines.append(f"Paper ID: {paper_id}")
    if pdf_url:
        lines.append(f"PDF: {pdf_url}")
    lines.append("")

    if warnings:
        lines.append("Warnings:")
        for warning in warnings:
            lines.append(f"  - {warning}")
        lines.append("")

    items = section_items
    if items is None and sections:
        items = [SectionItem(key=k, heading=k.replace("_", " ").title(), body=v) for k, v in sections.items()]
    items = items or []

    lines.append(f"Sections found: {len(items)}")
    lines.append("")

    for item in items:
        body = (item.body or "").strip()
        if not body:
            continue
        heading = (item.heading or item.key).strip().upper()
        lines.extend(["-" * 72, heading, "-" * 72, body, ""])

    if include_full_text and full_text and full_text.strip():
        lines.extend(
            [
                "=" * 72,
                "FULL TEXT (unsplit)",
                "=" * 72,
                full_text.strip(),
                "",
            ]
        )

    return "\n".join(lines).rstrip() + "\n"


def extract_text_from_pdf_bytes(data: bytes) -> str:
    """Plain text extraction (fallback)."""
    import fitz

    doc = fitz.open(stream=data, filetype="pdf")
    try:
        return "\n".join(page.get_text("text") for page in doc)
    finally:
        doc.close()


@dataclass
class _StyledLine:
    text: str
    size: float
    bold: bool


def extract_styled_lines_from_pdf_bytes(data: bytes) -> list[_StyledLine]:
    """Line-level text with font size / bold — better heading detection."""
    import fitz

    doc = fitz.open(stream=data, filetype="pdf")
    lines: list[_StyledLine] = []
    try:
        for page in doc:
            payload = page.get_text("dict")
            for block in payload.get("blocks", []):
                if block.get("type") != 0:
                    continue
                for line in block.get("lines", []):
                    spans = line.get("spans") or []
                    if not spans:
                        continue
                    text = "".join(span.get("text", "") for span in spans).strip()
                    if not text:
                        continue
                    sizes = [float(span.get("size") or 0) for span in spans]
                    flags = [int(span.get("flags") or 0) for span in spans]
                    size = max(sizes) if sizes else 0.0
                    bold = any(flag & 2**4 for flag in flags)  # bit 4 = bold in MuPDF
                    lines.append(_StyledLine(text=text, size=size, bold=bold))
    finally:
        doc.close()
    return lines


def download_pdf(url: str, *, timeout: float = DEFAULT_TIMEOUT, max_bytes: int = DEFAULT_MAX_BYTES) -> bytes:
    headers = {
        "User-Agent": "ResearchPilotPaperSections/0.1 (test extractor; local research tool)",
        "Accept": "application/pdf,*/*",
    }
    with httpx.Client(follow_redirects=True, timeout=timeout, headers=headers) as client:
        with client.stream("GET", url) as response:
            response.raise_for_status()
            chunks: list[bytes] = []
            total = 0
            for chunk in response.iter_bytes():
                total += len(chunk)
                if total > max_bytes:
                    raise ValueError(f"PDF exceeds size limit ({max_bytes} bytes)")
                chunks.append(chunk)
            data = b"".join(chunks)

    if not data.startswith(b"%PDF"):
        snippet = data[:200].decode("utf-8", errors="replace")
        raise ValueError(f"URL did not return a PDF (starts with: {snippet!r})")
    return data


def _float_placeholder(text: str) -> str | None:
    """If line is a figure/table caption, return a compact placeholder like [figure 1]."""
    stripped = re.sub(r"\s+", " ", text.strip())
    if not stripped:
        return None
    match = _FLOAT_CAPTION.match(stripped)
    if not match:
        return None
    kind_raw = (match.group("kind") or "").lower()
    kind = "table" if kind_raw.startswith("tab") else "figure"
    num = (match.group("num") or "").strip()
    if num:
        return f"[{kind} {num.lower()}]"
    return f"[{kind}]"


def _figure_num_from_placeholder(placeholder: str) -> str | None:
    match = re.match(r"\[figure\s+([0-9]+[a-z]?)\]", placeholder, re.I)
    return match.group(1) if match else None


def _recent_figure_mention(buf: list[str]) -> str | None:
    """Return the latest in-body Figure N mention from nearby buffered text."""
    window = " ".join(buf[-8:])
    matches = _FIGURE_MENTION.findall(window)
    return matches[-1].lower() if matches else None


def _is_figure_interior_line(line: _StyledLine, body_size: float) -> bool:
    """True for diagram labels drawn inside figures (much smaller than body text)."""
    if body_size <= 0 or line.size <= 0:
        return False
    text = line.text.strip()
    if not text:
        return False
    if _float_placeholder(text):
        return False
    # Captions are ~body size; diagram labels are clearly smaller.
    return line.size < body_size * 0.85


def _is_implausible_heading_title(title: str) -> bool:
    cleaned = title.strip(" .:;-–—")
    if not cleaned:
        return True
    if _UNITISH_TITLE.match(cleaned):
        return True
    if not _HAS_WORD.search(cleaned):
        return True
    # Tiny diagram fragments like "Hz", "VQ", "LLM"
    if len(cleaned) <= 3 and " " not in cleaned:
        return True
    return False


def _looks_like_prose_not_heading(text: str) -> bool:
    """Reject wrapped sentences / paragraph fragments that are not titles."""
    stripped = re.sub(r"\s+", " ", text.strip())
    if not stripped:
        return True
    # PDF line-wrap hyphen at end of a bold run
    if stripped.endswith("-") or stripped.endswith("–") or stripped.endswith("—"):
        return True
    # Mid-line sentence boundary ⇒ prose, not a section title.
    # Require a letter before '.' so "1. Introduction" still counts as a heading.
    if re.search(r"[A-Za-z]\.\s+[A-Z]", stripped):
        return True
    # Long bold wraps are common in papers; headings stay short
    if len(stripped) > 80:
        return True
    if len(stripped.split()) > 8 and "," in stripped:
        return True
    return False


def _is_float_caption_continuation(text: str) -> bool:
    """Short lines right after a caption are usually caption body, not a new section."""
    stripped = re.sub(r"\s+", " ", text.strip())
    if not stripped:
        return False
    if _float_placeholder(stripped):
        return False
    if _looks_like_heading_text(stripped):
        return False
    # Body paragraphs often resume with a clear sentence opener.
    if re.match(
        r"^(?:The|We|This|Our|In|As|For|To|It|These|Those|However|Moreover|"
        r"Furthermore|Finally|Next|Then|Also|Figure|Fig|Table)\b",
        stripped,
        re.I,
    ):
        return False
    # Lone leftover tokens are more likely body / noise than caption.
    if len(stripped.split()) <= 1:
        return False
    # Body paragraphs are longer; caption tails stay short.
    if len(stripped) > 220 or len(stripped.split()) > 35:
        return False
    return True


def _looks_like_heading_text(text: str) -> tuple[str, str] | None:
    """
    Return (key_base, display_heading) if this line is a section heading.
    Accepts numbered sections with *any* title, not only known names.
    """
    stripped = re.sub(r"\s+", " ", text.strip())
    if not stripped or len(stripped) > 140:
        return None
    if _float_placeholder(stripped) or _FALSE_POSITIVE.match(stripped):
        return None
    # Bibliography-style lines
    if re.match(r"^\[\d+\]", stripped):
        return None
    # Sentences almost never are headings
    if stripped.endswith(".") and len(stripped.split()) > 8:
        return None

    numbered = _NUMBERED_HEADING.match(stripped)
    if numbered:
        num = numbered.group("num")
        title = (numbered.group("title") or "").strip(" .:;-–—")
        if not title or len(title.split()) > 14:
            return None
        if not _is_plausible_section_number(num):
            return None
        if _float_placeholder(title) or _FALSE_POSITIVE.match(title):
            return None
        if _is_implausible_heading_title(title):
            return None
        # "12.5 Hz" is a diagram measurement; "3.2 Architecture" is a real subsection.
        if "." in num and _UNITISH_TITLE.match(title):
            return None
        # Trailing comma/semicolon ⇒ inline list / sentence fragment, not a heading.
        if stripped.rstrip().endswith((",", ";", ":")):
            return None
        # Abstract-style enumeration: "1) Long sentence about a tokenizer…"
        if re.match(r"^\s*\d+(?:\.\d+)*\)\s+", stripped):
            if len(title.split()) > 6 or "," in title:
                return None
        # Verb-heavy long titles are body sentences, not section names.
        if len(title.split()) > 5 and re.search(
            r"\b(?:is|are|was|were|has|have|can|will|should|offers|achieves|"
            r"enables|provides|supports|allows|uses|adopts|presents)\b",
            title,
            re.I,
        ):
            return None
        canon = _canonical_key(title)
        display = f"{num} {title}".strip()
        base = canon or _slugify(f"{num}_{title}")
        return base, display

    # Non-numbered candidates: reject wrapped/prose fragments
    if _looks_like_prose_not_heading(stripped):
        return None
    # Inline labels like "Contributors:" / "Advisors:" are not section headings.
    if stripped.endswith(":"):
        return None

    bare = _BARE_HEADING.match(stripped)
    if bare:
        title = bare.group("title").strip()
        canon = _canonical_key(title) or _slugify(title)
        return canon, title

    # Short ALL-CAPS lines (common in PDFs) — only known section names when unnumbered
    if _ALL_CAPS_HEADING.match(stripped) and len(stripped.split()) <= 10:
        if _float_placeholder(stripped) or _FALSE_POSITIVE.match(stripped):
            return None
        if _is_implausible_heading_title(stripped):
            return None
        canon = _canonical_key(stripped)
        if not canon:
            return None
        return canon, stripped.title() if stripped.isupper() else stripped

    # Unnumbered title-case short headings that match aliases only
    canon = _canonical_key(stripped)
    if canon and len(stripped.split()) <= 8 and not stripped.endswith("."):
        return canon, stripped

    return None


def _is_style_heading(line: _StyledLine, body_size: float) -> bool:
    """Extra signal: larger / bold short lines often are headings."""
    text = line.text.strip()
    if not text or len(text) > 70 or len(text.split()) > 8:
        return False
    if text.endswith(".") and len(text.split()) > 6:
        return False
    if _looks_like_prose_not_heading(text):
        return False
    if body_size <= 0:
        return False
    if _is_figure_interior_line(line, body_size):
        return False
    if _is_implausible_heading_title(text):
        return False
    larger = line.size >= body_size * 1.12
    # Bold body-sized text is often emphasis inside a paragraph — require short titles.
    if not larger and line.bold and line.size >= body_size * 0.98:
        return len(text.split()) <= 6 and len(text) <= 60
    return bool(larger)


def _is_page_furniture(text: str) -> bool:
    """True for running headers, arXiv stamps, and other page-break junk."""
    stripped = re.sub(r"\s+", " ", text.strip())
    if not stripped:
        return True
    if re.match(r"^arxiv:", stripped, re.I):
        return True
    if re.search(r"\[cs\.\w+\]", stripped, re.I):
        return True
    if re.match(r"^https?://", stripped, re.I):
        return True
    # Lone page numbers already handled elsewhere; short numeric stamps too.
    if re.fullmatch(r"\d{1,3}", stripped):
        return True
    return False


def _section_number_only(line: _StyledLine, body_size: float) -> str | None:
    """Return section number if this line is a standalone heading number (not a page/table value)."""
    match = _SECTION_NUMBER_ONLY.match(line.text.strip())
    if not match:
        return None
    num = match.group("num")
    if not _is_plausible_section_number(num):
        return None
    if body_size > 0 and line.size > 0:
        # Use a stricter "larger" gate: body text can sit slightly above the median
        # when small figure labels pull the median down (page numbers looked "large").
        larger = line.size >= body_size * 1.15
        if "." in num:
            # Subsections like "2.1" are often bold at ~body size.
            bold_subsection = line.bold and line.size >= body_size * 0.95
            if not (larger or bold_subsection):
                return None
        else:
            # Top-level "1"/"2" must be both bold and clearly larger than body.
            if not (line.bold and larger):
                return None
    return num


def _is_plausible_section_number(num: str) -> bool:
    """Filter table metrics like 0.572 / 1.331 / 4.23 / 90.9 from real section ids."""
    if re.match(r"^[IVXLC]+$", num, re.I):
        return True
    parts = num.split(".")
    if not parts or not all(p.isdigit() for p in parts):
        return False
    if parts[0] == "0":
        return False
    if int(parts[0]) > 20:
        return False
    for part in parts:
        if len(part) > 2:
            return False
        if int(part) > 30:
            return False
    # "4.23" / "1.33" are almost always table values, not section numbers.
    if len(parts) == 2 and len(parts[1]) >= 2:
        return False
    return True


def _title_after_section_number(line: _StyledLine, body_size: float) -> bool:
    """Whether this line can be the title following a standalone section number."""
    text = line.text.strip()
    if not text or len(text) > 120 or len(text.split()) > 14:
        return False
    if _is_page_furniture(text):
        return False
    if _float_placeholder(text) or _FALSE_POSITIVE.match(text):
        return False
    if _looks_like_prose_not_heading(text) or _is_implausible_heading_title(text):
        return False
    # "Organization." is a paragraph lead-in, not a section title.
    if text.endswith((",", ";", ":", ".")):
        return False
    if _is_figure_interior_line(line, body_size):
        return False
    if body_size > 0 and line.size > 0:
        # Prefer bold/larger titles; ignore huge running stamps handled above.
        return bool(line.bold or line.size >= body_size * 1.08)
    return text[:1].isupper()


def detect_heading(line: str | _StyledLine, *, body_size: float = 0.0) -> tuple[str, str] | None:
    if isinstance(line, _StyledLine):
        if _float_placeholder(line.text):
            return None
        # Never promote diagram labels / tiny figure text into section headings.
        if _is_figure_interior_line(line, body_size):
            return None
        text_hit = _looks_like_heading_text(line.text)
        if text_hit:
            return text_hit
        if _is_style_heading(line, body_size):
            # Unnumbered style headings only for known section names (not table labels).
            text = line.text.strip()
            if text.endswith(":"):
                return None
            if text[:1].isupper() and not text.endswith(".") and len(text.split()) <= 8:
                if _float_placeholder(text) or _FALSE_POSITIVE.match(text):
                    return None
                if _is_implausible_heading_title(text) or _looks_like_prose_not_heading(text):
                    return None
                canon = _canonical_key(text)
                bare = _BARE_HEADING.match(text)
                if not canon and not bare:
                    return None
                return (canon or _slugify(text)), text
        return None
    if _float_placeholder(line):
        return None
    return _looks_like_heading_text(line)


def replace_floats_in_text(text: str) -> str:
    """Replace figure/table caption lines with [figure N] / [table N] placeholders."""
    if not text:
        return text
    out: list[str] = []
    caption_tail_budget = 0
    for raw in text.splitlines():
        placeholder = _float_placeholder(raw)
        if placeholder:
            out.append(placeholder)
            caption_tail_budget = 2
            continue
        if caption_tail_budget > 0:
            if not raw.strip():
                caption_tail_budget = 0
                out.append(raw)
                continue
            if _is_float_caption_continuation(raw):
                caption_tail_budget -= 1
                continue
            caption_tail_budget = 0
        out.append(raw)
    return "\n".join(out)


def split_styled_lines_into_sections(
    lines: list[_StyledLine],
    *,
    fallback_abstract: str = "",
) -> list[SectionItem]:
    sizes = [ln.size for ln in lines if ln.size > 0]
    body_size = sorted(sizes)[len(sizes) // 2] if sizes else 0.0

    used_keys: set[str] = set()
    items: list[SectionItem] = []
    current_key = "front_matter"
    current_heading = "Front Matter"
    used_keys.add(current_key)
    buf: list[str] = []
    caption_tail_budget = 0
    pending_num: str | None = None

    def flush() -> None:
        nonlocal buf, caption_tail_budget, pending_num
        if pending_num:
            buf.append(pending_num)
            pending_num = None
        body = "\n".join(buf).strip()
        buf = []
        caption_tail_budget = 0
        skip_initial_empty_front = (
            current_key == "front_matter"
            and current_heading == "Front Matter"
            and not body
            and not items
        )
        if not skip_initial_empty_front:
            items.append(SectionItem(key=current_key, heading=current_heading, body=body))

    def start_section(base: str, display: str) -> None:
        nonlocal current_key, current_heading, pending_num, buf, caption_tail_budget
        # Consume pending number into the heading; do not leak it into prior body.
        pending_num = None
        body = "\n".join(buf).strip()
        buf = []
        caption_tail_budget = 0
        skip_initial_empty_front = (
            current_key == "front_matter"
            and current_heading == "Front Matter"
            and not body
            and not items
        )
        if not skip_initial_empty_front:
            items.append(SectionItem(key=current_key, heading=current_heading, body=body))
        current_key = _unique_key(base, used_keys)
        current_heading = display

    i = 0
    while i < len(lines):
        line = lines[i]

        # Collapse diagram-label runs (figure interiors) into [figure N].
        if _is_figure_interior_line(line, body_size):
            if pending_num:
                buf.append(pending_num)
                pending_num = None
            j = i
            caption_ph: str | None = None
            while j < len(lines):
                lj = lines[j]
                ph = _float_placeholder(lj.text)
                if ph:
                    caption_ph = ph
                    j += 1
                    # Skip short caption continuation lines after the caption.
                    tail_budget = 2
                    while j < len(lines) and tail_budget > 0:
                        cont = lines[j].text
                        if not cont.strip():
                            break
                        if _is_float_caption_continuation(cont):
                            j += 1
                            tail_budget -= 1
                            continue
                        break
                    break
                if _is_figure_interior_line(lj, body_size):
                    j += 1
                    continue
                # Page numbers or stray body-size tokens inside a drawing: keep scanning
                # only while the next few lines return to interior/caption.
                peek = lines[j].text.strip()
                if peek.isdigit() and len(peek) <= 3:
                    j += 1
                    continue
                break

            run_len = j - i
            if run_len >= 2 or caption_ph:
                num = _figure_num_from_placeholder(caption_ph or "") or _recent_figure_mention(buf)
                buf.append(f"[figure {num}]" if num else "[figure]")
                caption_tail_budget = 0
                i = j
                continue
            # Lone tiny line: drop it rather than inventing a section.
            i += 1
            continue

        placeholder = _float_placeholder(line.text)
        if placeholder:
            if pending_num:
                buf.append(pending_num)
                pending_num = None
            buf.append(placeholder)
            caption_tail_budget = 2
            i += 1
            continue

        if caption_tail_budget > 0:
            if not line.text.strip():
                caption_tail_budget = 0
                i += 1
                continue
            if _is_float_caption_continuation(line.text):
                caption_tail_budget -= 1
                i += 1
                continue
            caption_tail_budget = 0

        # PDF often splits "2.1" and "Title" onto consecutive lines.
        section_num = _section_number_only(line, body_size)
        if section_num:
            if pending_num:
                buf.append(pending_num)
            pending_num = section_num
            i += 1
            continue

        if pending_num and _title_after_section_number(line, body_size):
            title = line.text.strip()
            hit = _looks_like_heading_text(f"{pending_num} {title}")
            if hit:
                start_section(hit[0], hit[1])
                i += 1
                continue
            # Fallback: keep number in the display even for custom titles.
            base = _canonical_key(title) or _slugify(f"{pending_num}_{title}")
            start_section(base, f"{pending_num} {title}")
            i += 1
            continue

        hit = detect_heading(line, body_size=body_size)
        if hit:
            if pending_num:
                # Prefer numbered form when a pending number is waiting.
                numbered = _looks_like_heading_text(f"{pending_num} {line.text.strip()}")
                if numbered:
                    start_section(numbered[0], numbered[1])
                    i += 1
                    continue
                buf.append(pending_num)
                pending_num = None
            start_section(hit[0], hit[1])
            i += 1
            continue

        if pending_num:
            buf.append(pending_num)
            pending_num = None
        # Drop page numbers / arXiv running stamps instead of treating them as body/headings.
        if _is_page_furniture(line.text):
            i += 1
            continue
        buf.append(line.text)
        i += 1

    flush()
    return _postprocess_items(items, fallback_abstract=fallback_abstract)


def split_text_into_sections(full_text: str, *, fallback_abstract: str = "") -> dict[str, str]:
    """Backward-compatible dict API: split plain text into all sections."""
    styled = [_StyledLine(text=line, size=0.0, bold=False) for line in full_text.splitlines()]
    items = split_styled_lines_into_sections(styled, fallback_abstract=fallback_abstract)
    return {item.key: item.body for item in items}


def split_text_into_section_items(full_text: str, *, fallback_abstract: str = "") -> list[SectionItem]:
    styled = [_StyledLine(text=line, size=0.0, bold=False) for line in full_text.splitlines()]
    return split_styled_lines_into_sections(styled, fallback_abstract=fallback_abstract)


def _postprocess_items(items: list[SectionItem], *, fallback_abstract: str) -> list[SectionItem]:
    if not items:
        api_abs = (fallback_abstract or "").strip()
        if api_abs:
            return [SectionItem(key="abstract", heading="Abstract", body=api_abs)]
        return []

    # Drop empty bodies, but keep numbered headings even if the next
    # subsection starts immediately (common for "2 Title" then "2.1 …").
    kept: list[SectionItem] = []
    for it in items:
        if (it.body or "").strip():
            kept.append(it)
            continue
        if re.match(r"^\d+(?:\.\d+)*\b", (it.heading or "").strip()):
            kept.append(it)
    items = kept

    keys = {it.key for it in items}
    api_abs = (fallback_abstract or "").strip()

    # Inject / replace weak abstract from API metadata.
    abs_idx = next((i for i, it in enumerate(items) if it.key == "abstract" or it.key.startswith("abstract_")), None)
    if api_abs:
        if abs_idx is None:
            items.insert(0, SectionItem(key="abstract", heading="Abstract", body=api_abs))
        elif len(items[abs_idx].body) < 80:
            items[abs_idx] = SectionItem(key="abstract", heading="Abstract", body=api_abs)
    elif abs_idx is None:
        # Promote short front matter before Introduction as abstract.
        if items and items[0].key in {"front_matter", "other"} and any(
            it.key == "introduction" or it.key.startswith("introduction") for it in items
        ):
            if len(items[0].body) < 3000:
                items[0] = SectionItem(key="abstract", heading="Abstract", body=items[0].body)

    # Rename leftover front_matter → other for clarity
    for i, it in enumerate(items):
        if it.key == "front_matter":
            items[i] = SectionItem(key="other", heading=it.heading, body=it.body)

    return items


def extract_paper_sections(
    *,
    pdf_url: str | None,
    title: str = "",
    paper_id: str = "",
    source_abstract: str = "",
    full_text: str | None = None,
) -> ExtractedSections:
    """Extract *all* detected sections from PDF URL or provided full_text."""
    result = ExtractedSections(
        title=title,
        paper_id=paper_id,
        pdf_url=pdf_url,
        source_abstract=source_abstract or "",
    )

    styled_lines: list[_StyledLine] | None = None
    text = (full_text or "").strip()

    if not text:
        if not pdf_url:
            result.warnings.append("No pdf_url and no full_text provided.")
            if source_abstract:
                result.section_items = [
                    SectionItem(key="abstract", heading="Abstract", body=source_abstract.strip())
                ]
                result.full_text = source_abstract.strip()
                result.full_text_chars = len(result.full_text)
                result.ok = True
                result.warnings.append("Returned API abstract only.")
            return result
        try:
            pdf_bytes = download_pdf(pdf_url)
            styled_lines = extract_styled_lines_from_pdf_bytes(pdf_bytes)
            text = "\n".join(line.text for line in styled_lines)
            if not text.strip():
                text = extract_text_from_pdf_bytes(pdf_bytes)
                styled_lines = None
        except Exception as exc:
            logger.warning("PDF extract failed for %s: %s", pdf_url, exc)
            result.warnings.append(f"PDF download/extract failed: {exc}")
            if source_abstract:
                result.section_items = [
                    SectionItem(key="abstract", heading="Abstract", body=source_abstract.strip())
                ]
                result.full_text = source_abstract.strip()
                result.full_text_chars = len(result.full_text)
                result.ok = True
                result.warnings.append("Fell back to API abstract only.")
            return result

    result.full_text = replace_floats_in_text(text)
    result.full_text_chars = len(result.full_text)
    if not text.strip():
        result.warnings.append("PDF contained no extractable text (maybe scanned images).")
        if source_abstract:
            result.section_items = [
                SectionItem(key="abstract", heading="Abstract", body=source_abstract.strip())
            ]
            result.ok = True
        return result

    if styled_lines is not None:
        result.section_items = split_styled_lines_into_sections(
            styled_lines, fallback_abstract=source_abstract
        )
    else:
        result.section_items = split_text_into_section_items(text, fallback_abstract=source_abstract)

    if not any(it.key == "conclusion" or it.key.startswith("conclusion") for it in result.section_items):
        result.warnings.append("No Conclusion heading detected.")
    if len(result.section_items) <= 2:
        result.warnings.append(
            "Few sections detected — PDF layout may hide headings; see FULL TEXT in the template."
        )

    result.ok = bool(result.section_items) or bool(result.full_text.strip())
    return result
