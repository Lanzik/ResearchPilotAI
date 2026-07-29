from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

import httpx

logger = logging.getLogger(__name__)


@dataclass
class AuthorRecord:
    """Source-agnostic author record."""

    author_id: str          # canonical id, e.g. "openalex:A123" or "s2:123456"
    display_name: str
    source: str             # "openalex" | "semantic_scholar"
    paper_count: int = 0
    institution: str = ""
    metadata: dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class AuthorPaperRecord:
    """Minimal paper record returned by author-scoped queries."""

    paper_id: str
    source: str
    title: str
    authors: list[str] = field(default_factory=list)
    year: int | None = None
    abstract: str = ""
    citation_count: int = 0
    pdf_url: str | None = None
    url: str | None = None
    categories: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict, repr=False)


class AuthorDiscoveryService:
    """Resolve an author name to a canonical ID and fetch their papers.

    Priority: OpenAlex first (no API key required), Semantic Scholar second.
    """

    OPENALEX_BASE = "https://api.openalex.org"
    S2_BASE = "https://api.semanticscholar.org/graph/v1"

    def __init__(
        self,
        s2_api_key: str | None = None,
        openalex_mailto: str | None = None,
        timeout: float = 30.0,
    ):
        self.s2_api_key = s2_api_key
        self.openalex_mailto = openalex_mailto
        self.timeout = timeout

    # ------------------------------------------------------------------ #
    # Public API                                                           #
    # ------------------------------------------------------------------ #

    def search_authors(self, query: str, max_results: int = 10) -> list[AuthorRecord]:
        """Search for authors by name across OpenAlex and Semantic Scholar."""
        results: list[AuthorRecord] = []
        seen_names: set[str] = set()

        for record in self._openalex_search_authors(query, max_results):
            key = record.display_name.lower()
            if key not in seen_names:
                seen_names.add(key)
                results.append(record)

        for record in self._s2_search_authors(query, max_results):
            key = record.display_name.lower()
            if key not in seen_names:
                seen_names.add(key)
                results.append(record)

        return results[:max_results]

    def get_author_papers(
        self,
        author_id: str,
        max_results: int = 50,
    ) -> list[AuthorPaperRecord]:
        """Fetch papers for a canonical author_id (e.g. 'openalex:A123' or 's2:123')."""
        if author_id.startswith("openalex:"):
            raw_id = author_id[len("openalex:"):]
            return self._openalex_author_papers(raw_id, max_results)
        if author_id.startswith("s2:"):
            raw_id = author_id[len("s2:"):]
            return self._s2_author_papers(raw_id, max_results)
        # Unknown prefix — try both
        papers = self._openalex_author_papers(author_id, max_results)
        if not papers:
            papers = self._s2_author_papers(author_id, max_results)
        return papers

    # ------------------------------------------------------------------ #
    # OpenAlex                                                             #
    # ------------------------------------------------------------------ #

    def _openalex_search_authors(self, query: str, limit: int) -> list[AuthorRecord]:
        params: dict[str, Any] = {"search": query, "per-page": min(limit, 25)}
        if self.openalex_mailto:
            params["mailto"] = self.openalex_mailto
        try:
            with httpx.Client(base_url=self.OPENALEX_BASE, timeout=self.timeout) as client:
                resp = client.get("/authors", params=params)
                resp.raise_for_status()
                data = resp.json()
        except Exception as exc:
            logger.warning("OpenAlex author search failed: %s", exc)
            return []

        records: list[AuthorRecord] = []
        for item in data.get("results", []):
            raw_id = item.get("id", "").split("/")[-1]
            affiliations = item.get("last_known_institutions") or item.get("affiliations") or []
            institution = ""
            if affiliations:
                inst = affiliations[0]
                if isinstance(inst, dict):
                    institution = (
                        inst.get("institution", {}).get("display_name", "")
                        or inst.get("display_name", "")
                    )
            records.append(
                AuthorRecord(
                    author_id=f"openalex:{raw_id}",
                    display_name=item.get("display_name", ""),
                    source="openalex",
                    paper_count=item.get("works_count", 0),
                    institution=institution,
                    metadata={
                        "cited_by_count": item.get("cited_by_count"),
                        "openalex_id": raw_id,
                    },
                )
            )
        return records

    def _openalex_author_papers(self, raw_id: str, limit: int) -> list[AuthorPaperRecord]:
        params: dict[str, Any] = {
            "filter": f"author.id:{raw_id}",
            "per-page": min(limit, 200),
            "sort": "cited_by_count:desc",
        }
        if self.openalex_mailto:
            params["mailto"] = self.openalex_mailto
        try:
            with httpx.Client(base_url=self.OPENALEX_BASE, timeout=self.timeout) as client:
                resp = client.get("/works", params=params)
                resp.raise_for_status()
                data = resp.json()
        except Exception as exc:
            logger.warning("OpenAlex author papers failed (id=%s): %s", raw_id, exc)
            return []

        records: list[AuthorPaperRecord] = []
        for item in data.get("results", []):
            authors = [
                a.get("author", {}).get("display_name", "")
                for a in item.get("authorships", [])
                if a.get("author", {}).get("display_name")
            ]
            open_access = item.get("open_access", {}) or {}
            pdf_url = open_access.get("oa_url")
            primary = item.get("primary_location", {}) or {}
            url = primary.get("landing_page_url") or item.get("id")
            concepts = [c.get("display_name", "") for c in item.get("concepts", []) if c.get("display_name")]
            abstract = _reconstruct_inverted_index(item.get("abstract_inverted_index"))
            year_raw = item.get("publication_year")
            records.append(
                AuthorPaperRecord(
                    paper_id=f"openalex:{item.get('id', '').split('/')[-1]}",
                    source="openalex",
                    title=(item.get("display_name") or "").strip(),
                    authors=authors,
                    year=int(year_raw) if year_raw else None,
                    abstract=abstract,
                    citation_count=item.get("cited_by_count") or 0,
                    pdf_url=pdf_url,
                    url=url,
                    categories=concepts[:5],
                    metadata={"publication_date": item.get("publication_date"), "type": item.get("type")},
                )
            )
        return records

    # ------------------------------------------------------------------ #
    # Semantic Scholar                                                     #
    # ------------------------------------------------------------------ #

    def _s2_headers(self) -> dict[str, str]:
        h: dict[str, str] = {}
        if self.s2_api_key:
            h["x-api-key"] = self.s2_api_key
        return h

    def _s2_search_authors(self, query: str, limit: int) -> list[AuthorRecord]:
        params = {"query": query, "limit": min(limit, 10), "fields": "name,paperCount,affiliations,citationCount"}
        try:
            with httpx.Client(base_url=self.S2_BASE, timeout=self.timeout) as client:
                resp = client.get("/author/search", params=params, headers=self._s2_headers())
                resp.raise_for_status()
                data = resp.json()
        except Exception as exc:
            logger.warning("S2 author search failed: %s", exc)
            return []

        records: list[AuthorRecord] = []
        for item in data.get("data", []):
            affiliations = item.get("affiliations") or []
            institution = affiliations[0] if affiliations and isinstance(affiliations[0], str) else ""
            records.append(
                AuthorRecord(
                    author_id=f"s2:{item.get('authorId', '')}",
                    display_name=item.get("name", ""),
                    source="semantic_scholar",
                    paper_count=item.get("paperCount", 0),
                    institution=institution,
                    metadata={
                        "cited_by_count": item.get("citationCount"),
                        "s2_id": item.get("authorId"),
                    },
                )
            )
        return records

    def _s2_author_papers(self, raw_id: str, limit: int) -> list[AuthorPaperRecord]:
        fields = (
            "title,abstract,authors,year,citationCount,referenceCount,"
            "openAccessPdf,url,fieldsOfStudy,publicationDate"
        )
        params = {"limit": min(limit, 100), "fields": fields}
        try:
            with httpx.Client(base_url=self.S2_BASE, timeout=self.timeout) as client:
                resp = client.get(
                    f"/author/{raw_id}/papers",
                    params=params,
                    headers=self._s2_headers(),
                )
                resp.raise_for_status()
                data = resp.json()
        except Exception as exc:
            logger.warning("S2 author papers failed (id=%s): %s", raw_id, exc)
            return []

        records: list[AuthorPaperRecord] = []
        for item in data.get("data", []):
            paper = item.get("paper") if isinstance(item.get("paper"), dict) else item
            authors = [a.get("name", "") for a in (paper.get("authors") or []) if a.get("name")]
            oa = paper.get("openAccessPdf")
            pdf_url = oa.get("url") if isinstance(oa, dict) else None
            paper_id = paper.get("paperId", "")
            records.append(
                AuthorPaperRecord(
                    paper_id=f"s2:{paper_id}",
                    source="semantic_scholar",
                    title=(paper.get("title") or "").strip(),
                    authors=authors,
                    year=paper.get("year"),
                    abstract=(paper.get("abstract") or "").strip(),
                    citation_count=paper.get("citationCount") or 0,
                    pdf_url=pdf_url,
                    url=paper.get("url") or f"https://www.semanticscholar.org/paper/{paper_id}",
                    categories=paper.get("fieldsOfStudy") or [],
                    metadata={"reference_count": paper.get("referenceCount")},
                )
            )
        return records


# ------------------------------------------------------------------ #
# Helpers                                                             #
# ------------------------------------------------------------------ #

def _reconstruct_inverted_index(index: dict | None) -> str:
    if not index:
        return ""
    positions: dict[int, str] = {}
    for word, indices in index.items():
        for idx in indices:
            positions[idx] = word
    if not positions:
        return ""
    return " ".join(positions.get(i, "") for i in range(max(positions) + 1)).strip()
