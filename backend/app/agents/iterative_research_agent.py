from __future__ import annotations

import json
import logging
import re
from collections.abc import Iterator
from typing import Any

from app.agents.base import AgentContext, AgentResult, BaseAgent
from app.agents.llm import FakeLLM
from app.models.paper import Paper
from app.services.paper_discovery import PaperDiscoveryService

logger = logging.getLogger(__name__)

# SentencePiece underline token sometimes leaks into small-model outputs (e.g. gemma).
_SENTENCEPIECE_UNDERSCORE = "\u2581"
_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_THINK_OPEN_RE = re.compile(r"<think\b[^>]*>", re.IGNORECASE)
_REASONING_BLOCK_RE = re.compile(
    r"<(?:reasoning|redacted_reasoning|thought)\b[^>]*>.*?</(?:reasoning|redacted_reasoning|thought)>",
    re.DOTALL | re.IGNORECASE,
)
_FENCE_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```", re.IGNORECASE)
_QUOTED_STRING_RE = re.compile(r'"((?:[^"\\]|\\.)*)"')
_JUNK_QUERY_RE = re.compile(
    r"^(?:```[\w]*|json|[\[\]{},]+|</?think>?)$",
    re.IGNORECASE,
)
# Small models often echo placeholder examples from the prompt.
_PLACEHOLDER_QUERY_RE = re.compile(
    r"^(?:"
    r"follow[\s_-]*up(?:\s*quer(?:y|ies))?[\s_-]*\d*"
    r"|example(?:\s*quer(?:y|ies))?[\s_-]*\d*"
    r"|quer(?:y|ies)[\s_-]*\d+"
    r"|search[\s_-]*quer(?:y|ies)?[\s_-]*\d*"
    r"|placeholder[\s_-]*\d*"
    r"|topic phrase"
    r"|method phrase"
    r")$",
    re.IGNORECASE,
)
# Strip question fluff when building heuristic academic search phrases.
_QUERY_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "about",
        "can",
        "do",
        "does",
        "find",
        "for",
        "how",
        "in",
        "is",
        "me",
        "of",
        "on",
        "or",
        "paper",
        "papers",
        "please",
        "research",
        "studies",
        "study",
        "the",
        "to",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "with",
    }
)


class IterativeResearchAgent(BaseAgent):
    """Agentic paper search: LLM plans queries, searches, refines, and synthesizes."""

    name = "iterative_research_agent"
    role = "Iterative Researcher"
    goal = "Refine a research query through multiple search rounds and synthesize findings."
    backstory = (
        "You are a thorough research strategist. You turn a research question into "
        "targeted academic search queries, analyze results, generate follow-ups, and "
        "combine discoveries into a structured report."
    )

    def __init__(
        self,
        discovery: PaperDiscoveryService | None = None,
        llm=None,
        max_rounds: int = 2,
        follow_up_queries: int = 2,
        max_results_per_query: int = 5,
        initial_queries: int = 3,
    ):
        super().__init__(llm=llm)
        self.discovery = discovery or PaperDiscoveryService()
        self.max_rounds = max(1, max_rounds)
        self.follow_up_queries = max(0, follow_up_queries)
        self.max_results_per_query = max(1, max_results_per_query)
        self.initial_queries = max(1, initial_queries)

    def run(self, context: AgentContext) -> AgentResult:
        result_event: dict[str, Any] | None = None
        for event in self.run_stream(context):
            if event["type"] == "result":
                result_event = event
        if result_event is None:
            raise RuntimeError("Agent stream ended without a result event")
        return AgentResult(
            agent_name=self.name,
            output=result_event["output"],
            metadata=result_event.get("metadata", {}),
        )

    def run_stream(self, context: AgentContext) -> Iterator[dict[str, Any]]:
        """Yield progress events, ending with a ``result`` event."""
        query = context.query or context.get("query", "")
        max_rounds = max(1, int(context.get("max_rounds", self.max_rounds)))
        follow_up_queries = max(0, int(context.get("follow_up_queries", self.follow_up_queries)))
        max_results_per_query = max(
            1, int(context.get("max_results_per_query", self.max_results_per_query))
        )
        initial_queries = max(1, int(context.get("initial_queries", self.initial_queries)))
        deep_search = bool(context.get("deep_search", False))
        skip_synthesis = bool(context.get("skip_synthesis", True))

        all_papers: list[Paper] = []
        search_log: list[dict[str, Any]] = []
        used_queries: list[str] = []

        yield {"type": "status", "message": "Planning search queries…"}

        planned = self._plan_search_queries(query, initial_queries)
        yield {"type": "planned_queries", "queries": planned}

        for planned_query in planned:
            if planned_query in used_queries:
                continue
            used_queries.append(planned_query)
            yield {
                "type": "search_start",
                "round": 1,
                "query": planned_query,
                "planned": True,
            }
            papers = self._safe_search(planned_query, max_results_per_query)
            all_papers.extend(papers)
            entry = {
                "round": 1,
                "query": planned_query,
                "papers_found": len(papers),
                "planned": True,
            }
            search_log.append(entry)
            yield {"type": "search", **entry}
            for paper in papers:
                yield {"type": "paper", "paper": self._paper_to_dict(paper)}

        for round_num in range(2, max_rounds + 1):
            if follow_up_queries == 0:
                break

            yield {
                "type": "status",
                "message": f"Generating follow-up queries (round {round_num})…",
            }
            follow_ups = self._generate_follow_up_queries(
                query,
                all_papers,
                follow_up_queries,
                include_abstracts=deep_search,
            )
            follow_ups = follow_ups[:follow_up_queries]
            if not follow_ups:
                break

            yield {"type": "follow_up_queries", "queries": follow_ups, "round": round_num}

            for follow_up in follow_ups:
                if follow_up in used_queries:
                    continue
                used_queries.append(follow_up)
                yield {
                    "type": "search_start",
                    "round": round_num,
                    "query": follow_up,
                    "planned": False,
                }
                papers = self._safe_search(follow_up, max_results_per_query)
                all_papers.extend(papers)
                entry = {
                    "round": round_num,
                    "query": follow_up,
                    "papers_found": len(papers),
                    "planned": False,
                }
                search_log.append(entry)
                yield {"type": "search", **entry}
                for paper in papers:
                    yield {"type": "paper", "paper": self._paper_to_dict(paper)}

        unique_papers = self._deduplicate(all_papers)
        context.add("papers", unique_papers)

        synthesis = ""
        if skip_synthesis:
            yield {
                "type": "status",
                "message": f"Found {len(unique_papers)} papers. Select papers to analyze.",
            }
        else:
            yield {
                "type": "status",
                "message": f"Synthesizing {len(unique_papers)} papers…",
            }

            synthesis_parts: list[str] = []
            for chunk in self._synthesize_stream(query, unique_papers, search_log):
                synthesis_parts.append(chunk)
                yield {"type": "synthesis_chunk", "chunk": chunk}

            synthesis = "".join(synthesis_parts)
        output = {
            "query": query,
            "planned_queries": [q for q in used_queries if q in planned],
            "total_papers": len(unique_papers),
            "search_log": search_log,
            "follow_up_queries": [q for q in used_queries if q not in planned],
            "papers": [self._paper_to_dict(p) for p in unique_papers],
            "synthesis": synthesis,
        }
        metadata = {
            "rounds": max_rounds,
            "sources_used": [s.name for s in self.discovery.sources],
            "deep_search": deep_search,
        }
        yield {"type": "result", "output": output, "metadata": metadata}

    def _paper_to_dict(self, paper: Paper) -> dict[str, Any]:
        return {
            "id": paper.id,
            "source": paper.source.value,
            "external_id": paper.external_id,
            "title": paper.title,
            "authors": paper.authors,
            "abstract": paper.abstract,
            "categories": paper.categories,
            "published": paper.published.isoformat() if paper.published else None,
            "url": paper.url,
            "pdf_url": paper.pdf_url,
            "metadata": paper.metadata,
        }

    def _safe_search(self, query: str, max_results: int) -> list[Paper]:
        try:
            return self.discovery.search(query=query, max_results=max_results)
        except Exception as exc:
            logger.warning("Search failed for '%s': %s", query, exc)
            return []

    def _plan_search_queries(self, research_question: str, count: int) -> list[str]:
        """Use the LLM to turn a research question into academic search queries."""
        if isinstance(self.llm, FakeLLM):
            # Deterministic stubs for tests / offline mode
            stubs = [
                research_question,
                f"{research_question} survey",
                f"{research_question} methods",
            ]
            return stubs[:count]

        prompt = (
            "You are a research librarian agent. Convert the research question into "
            f"{count} concise academic search queries for paper databases "
            "(arXiv, Semantic Scholar, OpenAlex).\n\n"
            "Rules:\n"
            "- Do NOT paste the full question as a single keyword string.\n"
            "- Prefer short topic/method phrases that match titles and abstracts.\n"
            "- Cover complementary angles (core topic, methods, applications).\n"
            "- Each string must be a real searchable topic phrase, never a label "
            'like "query 1" or "example query".\n'
            "- Do not include chain-of-thought or explanations.\n"
            "- Respond with JSON only: a top-level array of strings "
            '(e.g. ["topic phrase", "method phrase"]). No markdown.\n\n'
            f"Research question: {research_question}"
        )

        try:
            content = self._invoke_text(prompt, prefer_json=True)
            queries = self._parse_query_list(content)
            if queries and not self._queries_are_weak(queries, research_question, count):
                return queries[:count]
            if queries:
                logger.warning(
                    "Query planner returned weak queries; using heuristic mix. raw=%r",
                    content[:300],
                )
                return self._merge_planned_queries(queries, research_question, count)
            logger.warning("Query planner returned no usable queries; raw=%r", content[:300])
        except Exception as exc:
            logger.warning("Failed to plan search queries: %s", exc)

        return self._fallback_plan_queries(research_question, count)

    @classmethod
    def _queries_are_weak(
        cls,
        queries: list[str],
        research_question: str,
        count: int,
    ) -> bool:
        """Detect planner outputs that are little better than the raw question."""
        if not queries:
            return True
        if any(cls._is_raw_question_echo(q, research_question) for q in queries):
            # Only the long question echo and nothing short/useful.
            useful = [q for q in queries if not cls._is_raw_question_echo(q, research_question)]
            if not useful:
                return True
            if count > 1 and len(useful) < min(2, count):
                return True
        return False

    @classmethod
    def _is_raw_question_echo(cls, query: str, research_question: str) -> bool:
        q = " ".join(str(query or "").split()).lower()
        rq = " ".join(str(research_question or "").split()).lower()
        if not q or not rq:
            return False
        if q == rq:
            return True
        return len(q) > 80 and (q in rq or rq in q)

    @classmethod
    def _merge_planned_queries(
        cls,
        queries: list[str],
        research_question: str,
        count: int,
    ) -> list[str]:
        useful = [q for q in queries if not cls._is_raw_question_echo(q, research_question)]
        merged = cls._normalize_queries(
            [*useful, *cls._fallback_plan_queries(research_question, count)]
        )
        return merged[:count] or cls._fallback_plan_queries(research_question, count)

    @classmethod
    def _fallback_plan_queries(cls, research_question: str, count: int) -> list[str]:
        """Heuristic academic phrases when the cloud LLM times out or returns junk."""
        raw = " ".join(str(research_question or "").split())
        if not raw:
            return []

        quoted = [
            cls._clean_query(match.group(1))
            for match in _QUOTED_STRING_RE.finditer(raw)
        ]
        words = [
            token
            for token in re.split(r"[^\w]+", raw)
            if token and token.lower() not in _QUERY_STOPWORDS and len(token) > 1
        ]
        short = " ".join(words[:5])
        core = " ".join(words[:8])
        candidates = [
            short,
            core,
            f"{short} survey" if short else "",
            f"{short} methods" if short else "",
            f"{short} evaluation" if short else "",
            *quoted,
        ]
        planned = cls._normalize_queries(candidates)
        if planned:
            return planned[:count]
        # Last resort: truncated raw question, not the full dump when very long.
        truncated = " ".join(raw.split()[:10])
        return cls._normalize_queries([truncated or raw])[:count]

    def _generate_follow_up_queries(
        self,
        original_query: str,
        papers: list[Paper],
        count: int,
        *,
        include_abstracts: bool = False,
    ) -> list[str]:
        if not papers or count == 0:
            return []

        if isinstance(self.llm, FakeLLM):
            return [
                f"{original_query} applications",
                f"{original_query} benchmarks",
            ][:count]

        if include_abstracts:
            paper_context = "\n\n".join(
                f"- Title: {p.title}\n  Abstract: {p.abstract or 'No abstract available.'}"
                for p in papers[:8]
            )
            context_label = "You found these papers and abstracts"
            guidance = (
                "Use both the titles and abstracts to invent more targeted follow-up "
                "topic phrases. "
            )
        else:
            paper_context = "\n".join(f"- {p.title}" for p in papers[:8])
            context_label = "You found these papers"
            guidance = "Use the titles to invent concise follow-up topic phrases. "

        prompt = (
            f"You are researching: '{original_query}'.\n\n"
            f"{context_label}:\n{paper_context}\n\n"
            f"Suggest {count} concise follow-up search queries that would "
            f"{guidance}uncover complementary or more recent work.\n"
            "Each item must be a real academic search phrase derived from the topic "
            'and papers — never labels such as "follow-up 1" or "query 2".\n'
            'Respond with JSON only: a top-level array of strings. No markdown.'
        )

        try:
            content = self._invoke_text(prompt, prefer_json=True)
            queries = self._parse_query_list(content)[:count]
            if queries:
                return queries
            logger.warning(
                "Follow-up planner returned no usable queries; raw=%r",
                content[:300],
            )
        except Exception as exc:
            logger.warning("Failed to generate follow-up queries: %s", exc)

        return self._fallback_follow_up_queries(original_query, papers, count)

    @staticmethod
    def _fallback_follow_up_queries(
        original_query: str,
        papers: list[Paper],
        count: int,
    ) -> list[str]:
        """Heuristic follow-ups when the LLM echoes placeholders or fails."""
        seeds: list[str] = []
        for paper in papers[:6]:
            title = " ".join(str(paper.title or "").split())
            if not title:
                continue
            # Keep a short distinctive phrase from the title.
            words = [w for w in re.split(r"[^\w]+", title) if len(w) > 2][:6]
            if words:
                seeds.append(" ".join(words))

        base = " ".join(str(original_query or "").split())
        candidates = [
            f"{base} survey" if base else "",
            f"{base} evaluation" if base else "",
            *seeds,
        ]
        return IterativeResearchAgent._normalize_queries(candidates)[:count]
    def _invoke_text(self, prompt: str, *, prefer_json: bool = False) -> str:
        """Invoke the LLM and normalize message content to plain text."""
        llm = self.llm
        # Ollama supports format=json. OpenAI-compatible gateways (Pardis, etc.)
        # often hang or ignore response_format on reasoning models, so keep JSON
        # as a prompt instruction only for those providers.
        if prefer_json and type(llm).__name__ == "ChatOllama":
            bind = getattr(llm, "bind", None)
            if callable(bind):
                try:
                    llm = bind(format="json")
                except Exception:
                    llm = self.llm

        response = llm.invoke(prompt)
        return self._message_text(response)

    @staticmethod
    def _message_text(response: Any) -> str:
        content = response.content if hasattr(response, "content") else response
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts: list[str] = []
            for part in content:
                if isinstance(part, str):
                    parts.append(part)
                    continue
                if isinstance(part, dict):
                    # Prefer final answer text over reasoning/thinking blocks.
                    part_type = str(part.get("type") or "").lower()
                    if part_type in {"reasoning", "thinking", "thought"}:
                        continue
                    text = part.get("text")
                    if isinstance(text, str):
                        parts.append(text)
                    continue
                part_type = str(getattr(part, "type", "") or "").lower()
                if part_type in {"reasoning", "thinking", "thought"}:
                    continue
                text = getattr(part, "text", None)
                if isinstance(text, str):
                    parts.append(text)
            return "\n".join(parts)
        return str(content or "")

    @classmethod
    def _parse_query_list(cls, text: str) -> list[str]:
        """Parse LLM output into search queries; tolerate gemma-style malformed JSON."""
        cleaned = cls._preprocess_llm_json_text(text)
        candidates: list[str] = []

        for blob in cls._json_array_candidates(cleaned):
            parsed = cls._loads_query_array(blob)
            if parsed:
                candidates = parsed
                break

        if not candidates:
            # Some cloud models return {"queries": [...]} without a top-level array.
            parsed_obj = cls._loads_query_array(cleaned)
            if parsed_obj:
                candidates = parsed_obj

        if not candidates:
            candidates = cls._extract_quoted_queries(cleaned)

        if not candidates:
            candidates = [
                cls._clean_query(line)
                for line in cleaned.splitlines()
                if line.strip() and not line.strip().startswith("{")
            ]

        return cls._normalize_queries(candidates)

    @staticmethod
    def _preprocess_llm_json_text(text: str) -> str:
        cleaned = str(text or "").strip()
        cleaned = _THINK_BLOCK_RE.sub("", cleaned)
        cleaned = _REASONING_BLOCK_RE.sub("", cleaned)
        # Unclosed <think> blocks: drop opener + prose, keep trailing JSON.
        open_think = _THINK_OPEN_RE.search(cleaned)
        if open_think:
            tail = cleaned[open_think.end():]
            json_at = min(
                (idx for idx in (tail.find("["), tail.find("{")) if idx >= 0),
                default=None,
            )
            if json_at is None:
                cleaned = cleaned[: open_think.start()]
            else:
                cleaned = cleaned[: open_think.start()] + tail[json_at:]
        cleaned = cleaned.replace(_SENTENCEPIECE_UNDERSCORE, "")
        fence = _FENCE_RE.search(cleaned)
        if fence:
            cleaned = fence.group(1).strip()
        cleaned = cleaned.strip()
        # Keep from the first JSON value if prose precedes it.
        for marker in ("[", "{"):
            idx = cleaned.find(marker)
            if idx > 0:
                cleaned = cleaned[idx:]
                break
        return cleaned.strip()

    @staticmethod
    def _json_array_candidates(text: str) -> list[str]:
        if "[" not in text:
            return [text] if text else []

        start = text.index("[")
        blobs = [text[start:]]
        if "]" in text[start:]:
            blobs.insert(0, text[start : text.rindex("]") + 1])

        # Incomplete arrays from small models often omit the closing bracket.
        repaired: list[str] = []
        for blob in blobs:
            stripped = blob.rstrip()
            if stripped.startswith("[") and not stripped.endswith("]"):
                repaired.append(stripped + "]")
        return blobs + repaired

    @staticmethod
    def _loads_query_array(blob: str) -> list[str] | None:
        try:
            parsed = json.loads(blob)
        except json.JSONDecodeError:
            return None
        if isinstance(parsed, list):
            return [str(item) for item in parsed]
        if isinstance(parsed, dict):
            for key in ("queries", "search_queries", "items"):
                value = parsed.get(key)
                if isinstance(value, list):
                    return [str(item) for item in value]
        return None

    @staticmethod
    def _extract_quoted_queries(text: str) -> list[str]:
        return [match.group(1) for match in _QUOTED_STRING_RE.finditer(text)]

    @classmethod
    def _normalize_queries(cls, queries: list[str]) -> list[str]:
        normalized: list[str] = []
        seen: set[str] = set()
        for raw in queries:
            query = cls._clean_query(raw)
            if not query or _JUNK_QUERY_RE.match(query):
                continue
            if _PLACEHOLDER_QUERY_RE.match(query):
                continue
            if len(query) < 3:
                continue
            key = " ".join(query.lower().split())
            if key in seen:
                continue
            seen.add(key)
            normalized.append(query)
        return normalized

    @staticmethod
    def _clean_query(value: str) -> str:
        query = str(value or "").strip()
        query = query.replace(_SENTENCEPIECE_UNDERSCORE, "")
        query = query.strip("`").strip()
        query = query.strip(",").strip()
        if (query.startswith('"') and query.endswith('"')) or (
            query.startswith("'") and query.endswith("'")
        ):
            query = query[1:-1].strip()
        query = query.strip("-* ").strip()
        # Drop leftover list bullets like "1. topic"
        query = re.sub(r"^\d+\.\s*", "", query)
        return " ".join(query.split())

    @staticmethod
    def _deduplicate(papers: list[Paper]) -> list[Paper]:
        seen: set[str] = set()
        unique: list[Paper] = []
        for paper in papers:
            key = " ".join(paper.title.lower().split())
            if key and key not in seen:
                seen.add(key)
                unique.append(paper)
        return unique

    def _synthesize_stream(
        self, query: str, papers: list[Paper], search_log: list[dict]
    ) -> Iterator[str]:
        if not papers:
            yield "No papers were found for this query."
            return

        if isinstance(self.llm, FakeLLM):
            rounds = len({entry["round"] for entry in search_log})
            titles = "; ".join(p.title for p in papers[:5])
            text = (
                f"Iterative search over {rounds} round(s) found {len(papers)} papers "
                f"related to '{query}'. Top results include: {titles}."
            )
            chunk_size = max(1, len(text) // 4)
            for i in range(0, len(text), chunk_size):
                yield text[i:i + chunk_size]
            return

        paper_texts = []
        for i, paper in enumerate(papers[:10], 1):
            paper_texts.append(
                f"{i}. {paper.title}\nAuthors: {', '.join(paper.authors)}\n"
                f"Abstract: {paper.abstract}\n"
            )
        papers_block = "\n\n".join(paper_texts)

        prompt = (
            f"You are a research assistant. The user asked: '{query}'.\n\n"
            f"You performed {len(search_log)} searches and found these papers:\n\n"
            f"{papers_block}\n\n"
            "Please provide a concise 3-paragraph synthesis covering: (1) the main themes, "
            "(2) key methods or findings, and (3) gaps or future directions."
        )

        try:
            for chunk in self.llm.stream(prompt):
                content = chunk.content if hasattr(chunk, "content") else str(chunk)
                if content:
                    yield content
        except Exception as exc:
            logger.warning("Failed to synthesize: %s", exc)
            yield f"Found {len(papers)} papers but synthesis failed: {exc}"
