# Agents — Design and Behavior

This document explains every agent, the CrewAI orchestrator, LLM calls, data flows, and key functions across Phase 2 and Phase 3.

## Overview

```text
                    ┌─────────────────────────┐
                    │  ResearchCrewOrchestrator│
                    │  (CrewAI)               │
                    └───────────┬─────────────┘
                                │ tools
              ┌─────────────────┼─────────────────┐
              ▼                 ▼                 ▼
   IterativeResearchAgent   MetadataExtractor   PaperChatAgent
   (search)                (normalize)         (synthesis + chat)
```

Phase 2 has two production agents plus a CrewAI orchestrator that coordinates them:

| Component | File | Role |
|-----------|------|------|
| `IterativeResearchAgent` | `iterative_research_agent.py` | Multi-round paper search |
| `PaperChatAgent` | `paper_chat_agent.py` | Synthesis + RAG chat on selected papers |
| `ResearchCrewOrchestrator` | `orchestrator/research_crew.py` | CrewAI workflow manager |

## Core types

### `AgentContext` (`app/agents/base.py`)

Shared input/state for a run.

| Field | Purpose |
|-------|---------|
| `query` | User's research question or message |
| `data` | Run parameters (`max_rounds`, `skip_synthesis`, etc.) |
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

## LLM layer (`app/agents/llm.py`)

### `get_llm()`

Returns the active LLM with this priority:

1. **Ollama** — if `OLLAMA_MODEL` is set or defaults to `gemma3n:e4b`
2. **OpenAI** — if `OPENAI_API_KEY` is set and Ollama unavailable
3. **FakeLLM** — tests and offline fallback

### `FakeLLM`

Deterministic stub. Implements `invoke()` and `stream()` for tests.

### `get_llm_status()`

Used by `/api/v1/agents/status` to report provider and model.

### `get_crew_llm()` (`app/orchestrator/crew_llm.py`)

Returns a CrewAI-compatible LLM:

| Input | CrewAI adapter |
|-------|----------------|
| `FakeLLM` | `LangChainCrewLLM` (custom `BaseLLM` wrapper) |
| `ChatOllama` | CrewAI `LLM` with `openai/{model}` + Ollama `/v1` endpoint |
| `ChatOpenAI` | CrewAI `LLM` with OpenAI model |
| Other | `LangChainCrewLLM` fallback |

---

## IterativeResearchAgent

**File:** `app/agents/iterative_research_agent.py`

**Role:** Turn a research question into multi-round paper search. Synthesis is optional (`skip_synthesis`).

### Constructor parameters

| Parameter | Default | Meaning |
|-----------|---------|---------|
| `discovery` | `PaperDiscoveryService()` | Search orchestrator |
| `llm` | from `get_llm()` | Planning, follow-ups, synthesis |
| `max_rounds` | 2 | Max search rounds |
| `follow_up_queries` | 2 | Follow-ups per round 2+ |
| `max_results_per_query` | 5 | Papers per search call |
| `initial_queries` | 3 | Planned queries in round 1 |

### Context overrides (`AgentContext.data`)

| Key | API field | Description |
|-----|-----------|-------------|
| `max_rounds` | `max_rounds` | Search rounds |
| `follow_up_queries` | `follow_up_queries` | Follow-ups per round 2+ |
| `max_results_per_query` | `max_results_per_query` | Papers per query |
| `initial_queries` | `initial_queries` | Round-1 planned query count |
| `deep_search` | `deep_search` | Use abstracts in follow-up planning |
| `skip_synthesis` | `skip_synthesis` | Skip final synthesis (Phase 2 default: `true`) |

### Public methods

#### `run(context) -> AgentResult`

Runs `run_stream()`, collects the final `result` event.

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
| `synthesis_chunk` | During synthesis (if not skipped) | `chunk` |
| `result` | End of run | `output`, `metadata` |

When `skip_synthesis` is `true`, the final status is `"Found N papers. Select papers to analyze."` and no `synthesis_chunk` events are emitted.

### Internal methods

| Method | LLM? | Purpose |
|--------|------|---------|
| `_plan_search_queries` | Yes | Round-1 query planning |
| `_generate_follow_up_queries` | Yes | Round 2+ follow-ups from titles/abstracts |
| `_synthesize_stream` | Yes (stream) | 3-paragraph synthesis (skipped when `skip_synthesis`) |
| `_safe_search` | No | Calls `discovery.search()` with error handling |
| `_deduplicate` | No | Dedup by normalized title |
| `_paper_to_dict` | No | Serialize `Paper` to JSON dict |

---

## PaperChatAgent

**File:** `app/agents/paper_chat_agent.py`

**Role:** Synthesize and chat over a **fixed set of selected papers** (simple RAG).

### Behavior

- **No external search** — only uses provided papers
- **Grounded responses** — cites paper titles/ids; says when info is missing
- **Streaming** — `synthesize_stream()` and `chat_stream()` yield text chunks

### Public methods

#### `synthesize_stream(papers, focus="") -> Iterator[str]`

Builds context via `build_paper_context()`, prompts LLM for a 3-paragraph synthesis:
1. Main themes
2. Key methods or findings
3. Gaps or open questions

Optional `focus` narrows the synthesis (e.g. *methods*, *limitations*).

#### `chat_stream(message, papers, history=None) -> Iterator[str]`

RAG chat:
1. `build_paper_context(papers)` — up to 20 papers
2. `format_chat_history(history)` — last 8 turns
3. Single LLM call with grounded prompt

#### `run(context) -> AgentResult`

Non-streaming wrapper around `chat_stream()`.

Used by: collection chat endpoints and orchestrator tools.

---

## Paper RAG service (`app/services/paper_rag.py`)

Not an agent, but used by `PaperChatAgent`.

| Function | Purpose |
|----------|---------|
| `build_paper_context(papers, max_papers=20)` | Format title, authors, abstract per paper |
| `format_chat_history(history, max_turns=8)` | Format recent chat turns for prompt |

---

## Metadata extractor (`app/services/metadata_extractor.py`)

| Function | Purpose |
|----------|---------|
| `extract_paper_metadata(paper)` | Normalize one paper dict |
| `extract_collection_metadata(papers)` | Batch normalize |

Output fields: `id`, `source`, `title`, `authors`, `year`, `citation_count`, `abstract`, `url`, `pdf_url`, etc.

---

## CrewAI orchestrator

**File:** `app/orchestrator/research_crew.py`

**Class:** `ResearchCrewOrchestrator`

Coordinates specialist CrewAI agents via tools that wrap the agents above.

### Workflows

| Workflow | Process | Crew members | Task order |
|----------|---------|--------------|------------|
| `search` | Sequential | Paper Search Specialist | Search |
| `analyze` | Sequential | Metadata Analyst → Synthesis Writer | Metadata → Synthesis |
| `full` | Hierarchical | Research Orchestrator (manager) + 3 specialists | Search → Metadata → Synthesis |

### OrchestratorState (`app/orchestrator/state.py`)

Shared mutable state passed to tools during a run:

| Field | Purpose |
|-------|---------|
| `query` | Research question |
| `papers` | Papers found or provided |
| `metadata` | Extracted bibliographic records |
| `synthesis` | Generated synthesis text |
| `search_log` | Search round log |
| `planned_queries` | Round-1 queries |
| `follow_up_queries` | Follow-up queries |
| `focus` | Synthesis focus |
| `chat_history` | Chat turns (orchestrator chat) |
| `search_*` | Search parameter overrides |

### Tools (`app/orchestrator/tools.py`)

| Tool | Wraps | Mutates state |
|------|-------|---------------|
| `search_academic_papers` | `IterativeResearchAgent.run()` | `papers`, `search_log`, queries |
| `extract_paper_metadata` | `extract_collection_metadata()` | `metadata` |
| `synthesize_selected_papers` | `PaperChatAgent.synthesize_stream()` | `synthesis` |
| `chat_about_selected_papers` | `PaperChatAgent.chat_stream()` | `chat_history` |

Tools are created per-run via `build_orchestrator_tools(state, search_agent, chat_agent)`.

### Tool fallback

After `crew.kickoff()`, the orchestrator calls:

- `_ensure_search_state()` — runs search tool if no papers found
- `_ensure_analyze_state()` — runs metadata + synthesis tools if not populated

This keeps API responses reliable when the LLM does not invoke tools (common with small/local models and in tests).

### `run()` return value

```python
{
    "workflow": "analyze",
    "crew_output": "...",      # CrewAI narrative output
    "query": "...",
    "total_papers": 3,
    "papers": [...],
    "metadata": [...],
    "synthesis": "...",
    "search_log": [...],
    "planned_queries": [...],
    "follow_up_queries": [...],
    "focus": "...",
    "chat_reply": "..."       # if message provided
}
```

---

## Paper discovery (used by search agent)

### `PaperDiscoveryService` (`app/services/paper_discovery.py`)

| Method | Behavior |
|--------|----------|
| `search(query, max_results)` | Parallel search all sources, dedupe, rank, cap |

### Sources (`app/services/sources/`)

| Source | Class | `name` |
|--------|-------|--------|
| arXiv | `ArxivSource` | `arxiv` |
| Semantic Scholar | `SemanticScholarSource` | `semantic_scholar` |
| OpenAlex | `OpenAlexSource` | `openalex` |

---

## Collection store (`app/services/collection_store.py`)

In-memory store for paper collections.

| Method | Purpose |
|--------|---------|
| `create(papers)` | New collection with UUID |
| `get(id)` | Retrieve collection |
| `append_chat(id, role, content)` | Store chat message |

Collections are lost on server restart.

---

## API endpoints

### Agents (`app/api/v1/endpoints/agents.py`)

| Endpoint | Action |
|----------|--------|
| `GET /agents/status` | `get_llm_status()` |
| `POST /agents/research/iterative` | `IterativeResearchAgent.run()` |
| `POST /agents/research/iterative/stream` | `IterativeResearchAgent.run_stream()` |

### Collections (`app/api/v1/endpoints/collections.py`)

| Endpoint | Action |
|----------|--------|
| `POST /collections` | Create collection |
| `GET /collections/{id}` | Get collection |
| `GET /collections/{id}/metadata` | Extract metadata |
| `POST /collections/{id}/synthesize` | Synthesis (JSON) |
| `POST /collections/{id}/synthesize/stream` | Synthesis (SSE) |
| `POST /collections/{id}/chat` | Chat (JSON) |
| `POST /collections/{id}/chat/stream` | Chat (SSE) |

### Orchestrator (`app/api/v1/endpoints/orchestrator.py`)

| Endpoint | Action |
|----------|--------|
| `POST /orchestrator/run` | `ResearchCrewOrchestrator.run()` |

---

## Frontend (`frontend/js/app.js`)

Phase 6 wraps studios in one workspace shell (see [PHASE_6_WORKSPACE.md](./PHASE_6_WORKSPACE.md)).

| Function | Role |
|----------|------|
| `bindSidebarUX()` | Left/right collapse, visibility toggles, bulk All/None |
| `showWorkspacePanel()` | Switch Research / Writing / STORM; optional scroll target |
| `applyAsideSectionVisibility()` | Right-rail section show/hide |
| `applyCollectionSectionVisibility()` | Collections panel / block show/hide |
| `resetAuthorCorpus()` | Clear author search, corpus, and style blueprint UI |
| `addSelectedSearchToReferences()` | Merge search picks into citation set (or navigate to pick) |
| `addSelectedCorpusToReferences()` | Merge corpus picks into citation set (or navigate to pick) |
| `searchPapers()` | Streaming search with `skip_synthesis: true` |
| `consumeAgentStream()` | Parse SSE events |
| `renderSearchResults()` | Progress card + paper list |
| `renderPapersGrid()` | Paginated paper cards (5/page) |
| `updateSelectionUI()` | Selection bar + sticky dock |
| `openSelectedPapersTab()` | Create collection, load metadata |
| `requestCollectionSynthesis()` | Stream synthesis for active tab |
| `sendCollectionChat()` | Stream chat for active tab |
| `renderCollectionWorkspace()` | Collection tabs UI |

---

## LLM call summary

### Search run (`skip_synthesis: true`, default)

For `max_rounds=2`, `follow_up_queries=2`, `initial_queries=3`:

| Step | LLM? |
|------|------|
| Plan 3 queries | Yes |
| 3 searches | No |
| Plan 2 follow-ups | Yes |
| 2 searches | No |
| Synthesis | **Skipped** |

Total: **2 LLM calls** (plan + follow-up batch).

### Collection synthesis

| Step | LLM? |
|------|------|
| Metadata extraction | No (rule-based normalization) |
| Synthesis | Yes (1 streamed call) |

### Collection chat (per message)

| Step | LLM? |
|------|------|
| RAG reply | Yes (1 streamed call) |

### Orchestrator `analyze` workflow

| Step | LLM? |
|------|------|
| Crew kickoff | Yes (agent reasoning) |
| Metadata tool | No |
| Synthesis tool | Yes |
| Optional chat | Yes |

---

## Phase 3 agents

Phase 3 adds author-style analysis and guided drafting. Style corpus and citation references are **separate**.

```text
AuthorDiscoveryService → StyleBlueprintAgent → WritingAgent (outline)
                                              ↓
                         reference_papers  →  draft / revise (SSE)
```

| Component | File | Role |
|-----------|------|------|
| `AuthorDiscoveryService` | `author_discovery.py` | Resolve author name; fetch author papers |
| `StyleBlueprintAgent` | `style_blueprint_agent.py` | Tone, section patterns, phrasing from corpus |
| `WritingAgent` | `writing_agent.py` | Paper outline, section draft stream, revision |
| `BlueprintStore` / `PaperBlueprintStore` | `blueprint_store.py` | In-memory style + paper blueprints |
| `DraftStore` | `draft_store.py` | In-memory section drafts with versioning |

### StyleBlueprintAgent

- Input: `author_id`, `author_name`, `papers[]` (titles/abstracts).
- Output: stored style blueprint (`section_patterns`, `tone`, `contribution_framing`, `sample_phrases`, …).
- Analyzed papers may be stored on the blueprint for audit; they are **not** the drafting citation pool.

### WritingAgent

| Mode | Method | Behavior |
|------|--------|----------|
| Outline | `run()` | Topic + style → `PaperBlueprint` sections |
| Draft | `draft_section_stream()` | Streams one section; cites only `reference_papers` |
| Revise | `revise_section_stream()` | Applies feedback; preserves valid `[n]` markers |

`select_relevant_references()` ranks the citation corpus per section (topic/brief/keywords) before drafting.

### Writing API metadata

Draft/revise responses include `allowed_references` (defines `[1]`, `[2]`, …), cited `references`, and `unresolved_citations` when the text invents markers outside the pool. Optional request `reference_papers` overrides an empty blueprint corpus.

### Phase 3 LLM call summary

| Step | LLM? |
|------|------|
| Style blueprint | Yes (heuristic fallback) |
| Paper outline | Yes (heuristic fallback) |
| Section draft | Yes, streamed (heuristic fallback) |
| Section revise | Yes, streamed (heuristic fallback) |

---

## Phase 4 agents (STORM)

Phase 4 adds Stanford STORM-style multi-perspective research planning.

```text
PerspectiveAgent → ConversationSimulator (per perspective)
                 → gap analysis / roadmap / mind map
                 → OutlineSynthesizer
StormResearchAgent orchestrates the full pipeline
```

| Component | File | Role |
|-----------|------|------|
| `PerspectiveAgent` | `perspective_agent.py` | Research goal + 5–10 perspectives |
| `ConversationSimulator` | `conversation_simulator.py` | Writer↔expert Q&A grounded in papers |
| `OutlineSynthesizer` | `outline_synthesizer.py` | Draft + refine hierarchical outline |
| `StormResearchAgent` | `storm_research_agent.py` | Full 6-phase planner + Markdown report |
| `StormStore` | `storm_store.py` | In-memory sessions / dossier |

### StormResearchAgent phases

1. Understand research goal (domain, assumptions, ambiguous terms)
2. Generate perspectives with expert personas
3. Simulated expert interviews (3–5 challenging questions each)
4. Knowledge gap analysis (ranked)
5. Research roadmap (objective, evidence, output, priority, deps)
6. Mind map + suggested next papers + report Markdown

Rules enforced in prompts/heuristics: never invent citations; distinguish facts from hypotheses; state confidence; prefer retrieval recommendations over hallucinated answers.

### STORM API

| Endpoint | Action |
|----------|--------|
| `POST /storm/perspectives` | Discover perspectives |
| `POST /storm/conversations` | One perspective interview (JSON) |
| `POST /storm/conversations/stream` | Interview SSE |
| `POST /storm/outline` | Build/refine outline |
| `POST /storm/run` | Full pipeline |
| `POST /storm/run/stream` | Full pipeline SSE |
| `GET /storm/sessions/{id}` | Retrieve dossier |

### Phase 4 LLM call summary

| Step | LLM? |
|------|------|
| Research goal | Yes (heuristic fallback) |
| Perspectives | Yes (heuristic fallback) |
| Questions per perspective | Yes (heuristic fallback) |
| Expert answers per turn | Yes (heuristic fallback; grounded on retrieved abstracts) |
| Gap analysis / roadmap | Yes (heuristic fallback) |
| Outline draft + refine | Yes (heuristic fallback) |

---

## Testing without a real LLM

```bash
cd backend
OLLAMA_MODEL="" uv run pytest -v
```

Tests use `FakeLLM`, mocked `PaperDiscoveryService`, and orchestrator tool fallbacks.

## Related docs

- [PHASE_6_WORKSPACE.md](./PHASE_6_WORKSPACE.md) — unified workspace UI
- [PHASE_4_STORM.md](./PHASE_4_STORM.md) — Phase 4 STORM scope
- [USER_GUIDE.md](./USER_GUIDE.md) — workspace walkthrough
- [API.md](./API.md) — endpoint schemas
- [ARCHITECTURE.md](./ARCHITECTURE.md) — system layout
- [PHASE_3_WRITING_AGENT.md](./PHASE_3_WRITING_AGENT.md) — Phase 3 scope
- [PHASE_2_PAPER_RAG.md](./PHASE_2_PAPER_RAG.md) — Phase 2 baseline
- [DEVELOPER.md](./DEVELOPER.md) — setup and code review guide
