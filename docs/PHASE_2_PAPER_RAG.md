# Phase 2 — Selected Papers, Metadata, RAG Chat & CrewAI Orchestrator

**Branch:** `feature/paper-rag`  
**Worktree:** `ResearchPilot-paper-rag`  
**Status:** Implemented (MVP)

## Summary

Phase 2 extends Phase 1 agentic search with a **select-then-analyze** workflow. Search finds papers; the user picks a subset; a collection session provides metadata, optional synthesis, and RAG chat. A **CrewAI orchestrator** coordinates specialist agents for programmatic/API-driven workflows.

## Goals (completed)

1. Multi-select papers in the UI after search (paginated, 5 per page).
2. Extract / normalize metadata for selected papers.
3. On-demand synthesis focused on the **selected** set (not the whole search run).
4. Chat agent — simple RAG over selected paper abstracts.
5. CrewAI orchestrator for `search`, `analyze`, and `full` workflows.

## User flow

```text
1. Run agentic search
2. Browse paginated results; check papers on any page
3. Click "Open collection tab" (sticky bottom bar or inline button)
4. Collection tab opens between search results and paper list:
   a. Metadata extracted automatically
   b. User clicks "Generate synthesis" when ready
   c. User chats about the selected papers (RAG)
5. Open multiple collection tabs for different paper sets
```

## Architecture

```text
┌─────────────────────────────────────────────────────────────────┐
│  Frontend (index.html + app.js)                                 │
│  Search → paginated results → selection dock → collection tabs  │
└────────────────────────────┬────────────────────────────────────┘
                             │ HTTP / SSE
┌────────────────────────────▼────────────────────────────────────┐
│  FastAPI                                                          │
│  /agents/*   /collections/*   /orchestrator/*   /discovery/*      │
└────────────────────────────┬────────────────────────────────────┘
                             │
     ┌───────────────────────┼───────────────────────┐
     ▼                       ▼                       ▼
IterativeResearchAgent   PaperChatAgent      ResearchCrewOrchestrator
(search)                 (synthesis + chat)  (CrewAI crews + tools)
     │                       │                       │
     ▼                       ▼                       ▼
PaperDiscoveryService   PaperRAGService       Orchestrator tools
                        MetadataExtractor     (wrap agents above)
     │
     ▼
CollectionStore (in-memory)
```

## Implemented components

### Backend

| Component | Path | Role |
|-----------|------|------|
| `PaperCollection` | `app/models/collection.py` | ID, papers[], created_at |
| `CollectionStore` | `app/services/collection_store.py` | In-memory create/read/chat history |
| `MetadataExtractor` | `app/services/metadata_extractor.py` | Normalize paper dict → bibliographic record |
| `PaperRAGService` | `app/services/paper_rag.py` | Build LLM context from selected papers |
| `PaperChatAgent` | `app/agents/paper_chat_agent.py` | Synthesis + RAG chat (streaming) |
| `IterativeResearchAgent` | `app/agents/iterative_research_agent.py` | Multi-round search (`skip_synthesis` default) |
| `ResearchCrewOrchestrator` | `app/orchestrator/research_crew.py` | CrewAI crews for search/analyze/full |
| `LangChainCrewLLM` | `app/orchestrator/crew_llm.py` | Bridge Ollama/OpenAI/FakeLLM to CrewAI |
| Orchestrator tools | `app/orchestrator/tools.py` | CrewAI tools wrapping agents |
| Collections API | `app/api/v1/endpoints/collections.py` | CRUD + metadata + synthesize + chat |
| Orchestrator API | `app/api/v1/endpoints/orchestrator.py` | `POST /orchestrator/run` |
| Agents API | `app/api/v1/endpoints/agents.py` | Search + status (unchanged surface) |

### Frontend

| Area | Implementation |
|------|----------------|
| Search results | Progress card, search log, no post-search synthesis |
| Paper list | 5 papers per page with pagination controls |
| Selection | Checkboxes persist across pages; sticky bottom dock |
| Collection tabs | Metadata table, on-demand synthesis, chat panel |
| Layout | Collections sit between search progress and paper list |

## RAG strategy (MVP)

For small selections (≤ ~20 papers):

1. Build context from title, authors, abstract per paper (`build_paper_context`).
2. Full context passed to LLM — no vector DB, no embeddings.
3. Chat history: last 8 turns included in prompt.
4. Responses must cite paper titles/ids; agent says when info is missing.

**Upgrade path:** embeddings + vector store for larger collections.

## CrewAI orchestrator

Three workflows via `POST /api/v1/orchestrator/run`:

| Workflow | Crew process | Agents | Tools used |
|----------|--------------|--------|------------|
| `search` | Sequential | Paper Search Specialist | `search_academic_papers` |
| `analyze` | Sequential | Metadata Analyst → Synthesis Writer | `extract_paper_metadata`, `synthesize_selected_papers` |
| `full` | Hierarchical | Research Orchestrator (manager) + specialists | All tools |

Tools always execute after crew kickoff to ensure state is populated even when the LLM does not invoke tools (e.g. tests with `FakeLLM`).

See [AGENTS.md](./AGENTS.md#crewai-orchestrator) for details.

## API overview

| Endpoint | Purpose |
|----------|---------|
| `POST /api/v1/collections` | Create collection from selected papers |
| `GET /api/v1/collections/{id}` | Get collection detail |
| `GET /api/v1/collections/{id}/metadata` | Normalized metadata records |
| `POST /api/v1/collections/{id}/synthesize` | Synthesis (JSON) |
| `POST /api/v1/collections/{id}/synthesize/stream` | Synthesis (SSE) |
| `POST /api/v1/collections/{id}/chat` | Chat (JSON) |
| `POST /api/v1/collections/{id}/chat/stream` | Chat (SSE) |
| `POST /api/v1/orchestrator/run` | CrewAI workflow run |
| `POST /api/v1/agents/research/iterative/stream` | Streaming search (no synthesis by default) |

Full schemas: [API.md](./API.md).

## Design decisions

### No post-search synthesis

Phase 1 synthesized all found papers automatically. Phase 2 sets `skip_synthesis: true` by default so the user controls when and which papers get analyzed.

### Collections are in-memory

`CollectionStore` is a process-local dict. Collections are lost on server restart. Sufficient for MVP; persistent storage is a future upgrade.

### CrewAI + existing agents

The orchestrator does not replace `IterativeResearchAgent` or `PaperChatAgent`. CrewAI tools call into them, preserving test coverage and allowing direct API use without CrewAI.

### Tool fallback

`_ensure_search_state` and `_ensure_analyze_state` run tools directly if the crew did not populate state. This keeps API responses reliable with small/local models.

## Out of scope (future)

- PDF download and full-text parsing
- Vector database / embeddings at scale
- Persistent user accounts and cross-session libraries
- Frontend integration with `/orchestrator/run` (API-only for now)
- Streaming orchestrator runs

## Implementation checklist

### Phase 2.1 — Backend foundation

- [x] `PaperCollection` model + in-memory store
- [x] `POST/GET /collections`
- [x] `MetadataExtractor` from existing `Paper` dicts
- [x] Tests for collection + metadata

### Phase 2.2 — Synthesis on selection

- [x] `POST /collections/{id}/synthesize` (+ stream)
- [x] Synthesis prompt in `PaperChatAgent`
- [x] On-demand (not automatic on collection open)

### Phase 2.3 — Chat agent

- [x] `PaperChatAgent` + `PaperRAGService`
- [x] `POST /collections/{id}/chat` (+ stream)
- [x] Chat history in request body

### Phase 2.4 — Frontend

- [x] Paper checkboxes on search results
- [x] Paginated results (5 per page)
- [x] Sticky selection dock
- [x] Collection tabs (metadata, synthesis, chat)
- [x] No post-search synthesis in UI

### Phase 2.5 — Orchestrator

- [x] CrewAI dependency
- [x] `ResearchCrewOrchestrator` with search/analyze/full workflows
- [x] `POST /api/v1/orchestrator/run`
- [x] Tests

### Phase 2.6 — Docs

- [x] README, USER_GUIDE, API, AGENTS, ARCHITECTURE, DEVELOPER updated

## Dependencies on Phase 1

- `Paper` model and paper JSON shape from search results
- `get_llm()` / streaming patterns
- `IterativeResearchAgent` for search (with `skip_synthesis`)
- `PaperDiscoveryService` and source adapters
- SSE client patterns in `app.js`

## Development setup

```bash
cd /home/farhad/ResearchPilotAI/ResearchPilot-paper-rag
cd backend && uv sync
uv run uvicorn app.main:app --reload --port 8001

cd frontend && python3 -m http.server 3001
```

## Related docs

- [USER_GUIDE.md](./USER_GUIDE.md) — how to use the UI
- [API.md](./API.md) — endpoint reference
- [AGENTS.md](./AGENTS.md) — agent and orchestrator internals
- [ARCHITECTURE.md](./ARCHITECTURE.md) — system layout
- [DEVELOPER.md](./DEVELOPER.md) — contributor guide
