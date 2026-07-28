# Agents — Design and Behavior

This document explains every agent, LLM call, data flow, and function in the current agentic search phase.

## Overview

```text
User question
    │
    ▼
┌───────────────────────────────────────┐
│  IterativeResearchAgent               │
│  1. Plan queries (LLM)                │
│  2. Search sources (no LLM)           │
│  3. Follow-up queries (LLM)           │
│  4. Synthesize (LLM, streamed)        │
└───────────────────────────────────────┘
    │
    ▼
Papers + synthesis + search log
```

There is **one** production agent today: `IterativeResearchAgent`. The codebase is structured so more agents can share `BaseAgent`, `AgentContext`, and `get_llm()`.

## Core types

### `AgentContext` (`app/agents/base.py`)

Shared input/state for a run.

| Field | Purpose |
|-------|---------|
| `query` | User's research question |
| `data` | Run parameters (`max_rounds`, `deep_search`, etc.) |
| `history` | Reserved for multi-agent pipelines |

Methods: `add(key, value)`, `get(key, default)`.

### `AgentResult` (`app/agents/base.py`)

Output of `agent.run()`:

| Field | Purpose |
|-------|---------|
| `agent_name` | e.g. `iterative_research_agent` |
| `output` | Structured dict (papers, synthesis, logs) |
| `metadata` | Run metadata (rounds, sources, deep_search) |

### `BaseAgent` (`app/agents/base.py`)

Abstract base. Subclasses implement `run(context) -> AgentResult`.

`IterativeResearchAgent` also implements `run_stream(context)` for SSE progress events.

## LLM layer (`app/agents/llm.py`)

### `get_llm()`

Returns the active LLM with this priority:

1. **Ollama** — if `OLLAMA_MODEL` is set or defaults to `gemma3:4b`
2. **OpenAI** — if `OPENAI_API_KEY` is set and Ollama unavailable
3. **FakeLLM** — tests and offline fallback

### `FakeLLM`

Deterministic stub. Implements `invoke()` and `stream()` for tests.

### `get_llm_status()`

Used by `/api/v1/agents/status` to report provider and model.

## IterativeResearchAgent

**File:** `app/agents/iterative_research_agent.py`

**Role:** Turn a research question into multi-round paper search plus a final synthesis.

### Constructor parameters

| Parameter | Default | Meaning |
|-----------|---------|---------|
| `discovery` | `PaperDiscoveryService()` | Search orchestrator |
| `llm` | from `get_llm()` | Planning, follow-ups, synthesis |
| `max_rounds` | 2 | Max search rounds (overridable via context) |
| `follow_up_queries` | 2 | Follow-ups per round 2+ |
| `max_results_per_query` | 5 | Papers per search call |
| `initial_queries` | 3 | Planned queries in round 1 |

### Context overrides (`AgentContext.data`)

API request fields map into `context.data`:

| Key | API field | Description |
|-----|-----------|-------------|
| `max_rounds` | `max_rounds` | Search rounds |
| `follow_up_queries` | `follow_up_queries` | Follow-ups per round 2+ |
| `max_results_per_query` | `max_results_per_query` | Papers per query |
| `initial_queries` | `initial_queries` | Round-1 planned query count |
| `deep_search` | `deep_search` | Use abstracts in follow-up planning |

### Public methods

#### `run(context) -> AgentResult`

Runs `run_stream()`, collects the final `result` event, returns `AgentResult`.

Used by: `POST /api/v1/agents/research/iterative`

#### `run_stream(context) -> Iterator[dict]`

Yields SSE-style event dicts. Always ends with `type: "result"`.

| Event type | When | Payload |
|------------|------|---------|
| `status` | Progress | `message` |
| `planned_queries` | After round-1 planning | `queries` |
| `search_start` | Before each search | `round`, `query`, `planned` |
| `search` | After each search | `round`, `query`, `papers_found`, `planned` |
| `paper` | Per paper found | `paper` (full dict) |
| `follow_up_queries` | After follow-up planning | `queries`, `round` |
| `synthesis_chunk` | During synthesis stream | `chunk` |
| `result` | End of run | `output`, `metadata` |

Used by: `POST /api/v1/agents/research/iterative/stream`

### Internal methods

#### `_plan_search_queries(research_question, count)`

**LLM call #1** (round 1 only).

- Input: natural-language research question
- Output: JSON array of short search query strings
- FakeLLM: deterministic stubs (`question`, `question survey`, `question methods`)
- Fallback on failure: `[research_question]`

#### `_generate_follow_up_queries(original_query, papers, count, include_abstracts=False)`

**LLM call** (each round 2+).

- Input: original question + up to **8** papers from **all rounds so far**
- `include_abstracts=False` (default / Deep search off): **titles only**
- `include_abstracts=True` (Deep search on): **title + abstract** per paper
- Output: JSON array of follow-up query strings
- FakeLLM: `applications`, `benchmarks` suffix stubs

#### `_synthesize_stream(query, papers, search_log)`

**LLM call** (final step, streamed).

- Input:
  - User question
  - Count of searches (`len(search_log)`)
  - Up to **10** papers: **title, authors, full abstract** each
- Output: streamed text chunks
- Prompt structure: 3-part synthesis (themes, methods/findings, gaps/directions)
- FakeLLM: short stub mentioning round count and top titles
- No papers: `"No papers were found for this query."`

**Note:** Synthesis does **not** use `deep_search`. It always includes abstracts for up to 10 papers when a real LLM is configured.

#### `_safe_search(query, max_results)`

Calls `discovery.search()`. On failure logs warning and returns `[]`.

#### `_deduplicate(papers)`

Deduplicates by normalized lowercase title (agent-level, after all rounds).

#### `_paper_to_dict(paper)`

Serializes `Paper` model to API/JSON dict including `id`, `source`, `metadata`, etc.

#### `_parse_query_list(text)`

Parses LLM output into query strings (JSON array or bullet lines).

## Paper discovery (not an agent, but used by the agent)

### `PaperDiscoveryService` (`app/services/paper_discovery.py`)

| Method | Behavior |
|--------|----------|
| `search(query, max_results)` | Parallel search all sources, dedupe, rank, cap results |

Ranking heuristic: citation count → author count → abstract length.

### Sources (`app/services/sources/`)

| Source | Class | `name` |
|--------|-------|--------|
| arXiv | `ArxivSource` | `arxiv` |
| Semantic Scholar | `SemanticScholarSource` | `semantic_scholar` |
| OpenAlex | `OpenAlexSource` | `openalex` |

Each implements `BasePaperSource.search(query, max_results) -> list[Paper]`.

### `build_discovery_service(source_names)` (`discovery_factory.py`)

Builds a `PaperDiscoveryService` limited to requested source names.

## Paper model (`app/models/paper.py`)

| Field | Description |
|-------|-------------|
| `source` | `arxiv`, `semantic_scholar`, `openalex` |
| `external_id` | ID in source system |
| `title`, `abstract`, `authors` | Core bibliographic data |
| `categories` | Subject tags when available |
| `published`, `updated` | Dates |
| `url`, `pdf_url` | Links |
| `metadata` | Source-specific extras (e.g. `citation_count`) |
| `id` (property) | `{source}:{external_id}` |

## API endpoints (`app/api/v1/endpoints/agents.py`)

| Endpoint | Agent action |
|----------|----------------|
| `GET /agents/status` | `get_llm_status()` |
| `POST /agents/research/iterative` | `agent.run()` |
| `POST /agents/research/iterative/stream` | `agent.run_stream()` → SSE |

Dependency: `get_iterative_research_agent()` wires default discovery + LLM.

## Frontend agent client (`frontend/js/app.js`)

| Function | Role |
|----------|------|
| `searchPapers()` | POST stream endpoint with UI settings |
| `consumeAgentStream()` | Parse SSE `data:` lines |
| `applyStreamEvent()` | Update state per event type |
| `renderSearchResults()` | Stable DOM updates (no full-page flash) |
| `queueSynthesisText()` / `stepTypingAnimation()` | Typewriter synthesis display |

## LLM call summary per full run

For `max_rounds=2`, `follow_up_queries=2`, `initial_queries=3`:

| Step | LLM? | Uses |
|------|------|------|
| Plan 3 queries | Yes | User question |
| 3 searches | No | External APIs |
| Plan 2 follow-ups | Yes | Question + up to 8 papers (titles or titles+abstracts) |
| 2 searches | No | External APIs |
| Synthesis | Yes (stream) | Question + up to 10 papers (title, authors, abstract) |

Total: **3 LLM calls** (1 plan + 1 follow-up batch + 1 synthesis) for that configuration.

## Testing without a real LLM

```bash
cd backend
OLLAMA_MODEL="" uv run pytest -v
```

Tests use `FakeLLM` and mocked `PaperDiscoveryService`.

## Related docs

- [USER_GUIDE.md](./USER_GUIDE.md) — UI and settings
- [API.md](./API.md) — request/response schemas
- [ARCHITECTURE.md](./ARCHITECTURE.md) — system layout
- [PHASE_2_PAPER_RAG.md](./PHASE_2_PAPER_RAG.md) — next phase: select papers + RAG chat
