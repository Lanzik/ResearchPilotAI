# Phase 2 — Selected Papers, Metadata, and RAG Chat

**Branch:** `feature/paper-rag`  
**Worktree:** `ResearchPilot-paper-rag`

This phase starts **after** agentic search. The user selects one or many papers from results, then works with a **new agent** that understands only those papers.

## Goals

1. **Multi-select papers** in the UI after search (or from a saved list).
2. **Extract / normalize metadata** for selected papers (structured bibliographic record).
3. **Summary & synthesis** focused on the **selected** set (not the whole search run).
4. **Chat agent** — simple RAG: user asks questions; agent answers from selected paper context.

## User flow (target)

```text
1. Run agentic search (Phase 1)
2. User checks papers in results list
3. Click "Analyze selected" (or similar)
4. Backend builds a paper collection / session
5. Optional: enrich metadata from source APIs
6. User gets:
   - structured metadata export (JSON / table)
   - synthesis of selected papers only
   - chat panel: "What methods do these papers share?"
```

## Scope (MVP)

### In scope

- Paper selection in frontend (checkboxes + select all)
- `POST /api/v1/collections` — create collection from paper IDs / payloads
- `GET /api/v1/collections/{id}` — metadata for papers in collection
- `POST /api/v1/collections/{id}/synthesize` — LLM summary of selected papers
- `POST /api/v1/collections/{id}/chat` — RAG chat (streamed)
- In-memory or simple file-backed collection store (no DB required for MVP)
- RAG retrieval: **abstract + title + authors** as chunks (no vector DB required for MVP — top-k by keyword or full context if N papers small)

### Out of scope (later)

- PDF download and full-text parsing
- Vector database / embeddings at scale
- Persistent user accounts
- Cross-session library management

## Proposed architecture

```text
┌─────────────────────────────────────────────────────────────┐
│  Frontend                                                   │
│  Search results + checkboxes + Chat panel                   │
└───────────────────────────┬─────────────────────────────────┘
                            │
┌───────────────────────────▼─────────────────────────────────┐
│  API                                                        │
│  collections.py   chat.py (or agents/paper_chat.py)         │
└───────────────────────────┬─────────────────────────────────┘
                            │
        ┌───────────────────┼───────────────────┐
        ▼                   ▼                   ▼
 PaperCollection      MetadataService      PaperChatAgent
 (store selected)     (normalize/enrich)   (RAG + stream)
```

## New components (planned)

### Backend

| Component | Path (planned) | Role |
|-----------|----------------|------|
| `PaperCollection` model | `app/models/collection.py` | ID, papers[], created_at |
| `CollectionStore` | `app/services/collection_store.py` | Create/read collections |
| `MetadataExtractor` | `app/services/metadata_extractor.py` | Normalize `Paper` → citation metadata |
| `PaperChatAgent` | `app/agents/paper_chat_agent.py` | Chat with paper context |
| `PaperRAGService` | `app/services/paper_rag.py` | Build context from selected papers |
| Endpoints | `app/api/v1/endpoints/collections.py` | CRUD + synthesize + chat |

### Frontend

| Area | Changes |
|------|---------|
| Results list | Checkboxes, selected count, "Analyze selected" |
| Collection view | Metadata table, export JSON |
| Chat | Message list + input, streamed replies |

## API sketch (MVP)

### Create collection

`POST /api/v1/collections`

```json
{
  "papers": [
    { "id": "arxiv:2301.12345", "source": "arxiv", ... }
  ]
}
```

Response: `{ "collection_id": "...", "paper_count": 5 }`

### Get metadata

`GET /api/v1/collections/{id}/metadata`

Returns normalized bibliographic records per paper.

### Synthesize selected papers

`POST /api/v1/collections/{id}/synthesize`

```json
{
  "focus": "methods and limitations",
  "stream": true
}
```

### Chat (RAG)

`POST /api/v1/collections/{id}/chat`

```json
{
  "message": "Which papers use retrieval augmentation?",
  "stream": true
}
```

SSE events: `chunk`, `done`, `error`.

## Simple RAG strategy (MVP)

For small selections (≤ ~15 papers):

1. Build context string from each paper: title, authors, abstract, key metadata.
2. Optionally split each abstract into chunks if long.
3. For each user message:
   - If papers fit in context window → **full context** (no retrieval needed).
   - Else → keyword match or simple embedding-free scoring on abstracts.
4. Prompt: system role + paper context + user message + chat history (last N turns).

Upgrade path: embeddings + vector store when collections grow.

## `PaperChatAgent` behavior (planned)

Similar to `IterativeResearchAgent` but:

- **No external search** — only answers from provided papers
- **Grounded responses** — cite paper title or id when possible
- **Streaming** — same SSE pattern as iterative search
- Uses shared `get_llm()` and `AgentContext`

## Implementation checklist

### Phase 2.1 — Backend foundation

- [ ] `PaperCollection` model + in-memory store
- [ ] `POST/GET /collections`
- [ ] `MetadataExtractor` from existing `Paper` dicts
- [ ] Tests for collection + metadata

### Phase 2.2 — Synthesis on selection

- [ ] `POST /collections/{id}/synthesize` (+ stream)
- [ ] Reuse synthesis prompt patterns from `IterativeResearchAgent`
- [ ] All selected papers in context (with truncation strategy)

### Phase 2.3 — Chat agent

- [ ] `PaperChatAgent` + `PaperRAGService`
- [ ] `POST /collections/{id}/chat` (+ stream)
- [ ] Session message history (in collection or separate chat session)

### Phase 2.4 — Frontend

- [ ] Paper checkboxes on search results
- [ ] Collection / analyze panel
- [ ] Metadata display + JSON export
- [ ] Chat UI with streaming

### Phase 2.5 — Polish

- [ ] Error states, empty selection
- [ ] Docs update
- [ ] Integration tests

## Dependencies on Phase 1

Phase 2 reuses:

- `Paper` model and paper JSON shape from search results
- `get_llm()` / streaming patterns
- SSE client code in `app.js` (extend for chat)
- Source metadata fields already on papers

## Development setup (RAG worktree)

```bash
cd /home/farhad/ResearchPilotAI/ResearchPilot-paper-rag
cd backend && uv sync
uv run uvicorn app.main:app --reload --port 8001
```

Use a different port if agentic-search worktree runs on 8000.

## Related docs

- [AGENTS.md](./AGENTS.md) — Phase 1 agent details
- [USER_GUIDE.md](./USER_GUIDE.md) — current UI usage
- [ARCHITECTURE.md](./ARCHITECTURE.md) — worktrees and layout
