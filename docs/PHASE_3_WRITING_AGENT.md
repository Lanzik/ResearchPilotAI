# Phase 3 — Writing Agent (Author Style & Guided Drafting)

**Branch:** `feature/writing-agent`  
**Worktree:** `ResearchPilot-writing-agent`  
**Status:** In progress

## Summary

Phase 3 adds an **author-centric writing workflow**. The user names a researcher; the system gathers their papers, builds a **style blueprint** from recurring structure and language patterns, then helps outline and draft a new paper in that voice.

## Goals

1. **Author discovery** — resolve author name → canonical author id (OpenAlex, Semantic Scholar).
2. **Author corpus** — fetch papers by author, dedupe, rank by relevance/citations/recency.
3. **Style blueprint** — LLM analysis of corpus: section patterns, tone, typical contributions, citation habits.
4. **Paper blueprint** — user provides topic/claims → structured outline aligned with author style.
5. **Guided writing** — draft sections (abstract, intro, methods, …) grounded in blueprint + corpus.
6. **Revision loop** — refine sections with feedback; compare against blueprint constraints.

## User flow (target)

```text
1. Enter author name (e.g. "Yann LeCun", "Geoffrey Hinton")
2. Review fetched papers — select subset for style learning (or use top N by default)
3. Generate author style blueprint
   a. Section structure tendencies
   b. Writing tone and phrasing patterns
   c. Typical argument flow and contribution framing
4. Build a separate citation reference set (not the style corpus):
   a. Add papers from topic search multi-select (any authors)
   b. And/or add papers from one or more author corpora
5. Define new paper intent (topic, claims, target venue optional)
6. Generate paper blueprint (outline with section briefs + attached references)
7. Draft sections one-by-one with streaming output and inline citations
8. Revise sections; export draft (Markdown)
```

**Design note:** Style corpus (author X) and citation references (authors Y/Z/M or search hits) are independent. Creating a style blueprint does **not** auto-fill the citation pool; references are attached explicitly before/when creating the paper blueprint.

## Architecture (planned)

```text
┌─────────────────────────────────────────────────────────────────┐
│  Frontend — author search, corpus review, blueprint, draft editor │
└────────────────────────────┬────────────────────────────────────┘
                             │ HTTP / SSE
┌────────────────────────────▼────────────────────────────────────┐
│  FastAPI                                                          │
│  /authors/*   /blueprints/*   /writing/*   (+ Phase 2 routes)   │
└────────────────────────────┬────────────────────────────────────┘
                             │
     ┌───────────────────────┼───────────────────────┐
     ▼                       ▼                       ▼
AuthorCorpusAgent    StyleBlueprintAgent    WritingAgent
(fetch by author)    (analyze corpus)         (outline + draft)
     │                       │                       │
     ▼                       ▼                       ▼
AuthorDiscoveryService  BlueprintStore         PaperDraftStore
(OpenAlex, S2)          (in-memory MVP)        (in-memory MVP)
```

## New components (planned)

| Component | Path (planned) | Role |
|-----------|----------------|------|
| `AuthorDiscoveryService` | `app/services/author_discovery.py` | Resolve author, search papers by author |
| `AuthorCorpusAgent` | `app/agents/author_corpus_agent.py` | Orchestrate corpus fetch and normalization |
| `StyleBlueprintAgent` | `app/agents/style_blueprint_agent.py` | Extract style blueprint from paper set |
| `WritingAgent` | `app/agents/writing_agent.py` | Generate outline and section drafts |
| `BlueprintStore` | `app/services/blueprint_store.py` | In-memory style + paper blueprints |
| `DraftStore` | `app/services/draft_store.py` | In-memory section drafts |

## API endpoints (planned)

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/authors/search?q=` | Search authors by name |
| `GET` | `/authors/{id}/papers` | List papers for author |
| `POST` | `/blueprints/style` | Create style blueprint from paper ids |
| `GET` | `/blueprints/style/{id}` | Get style blueprint |
| `POST` | `/blueprints/paper` | Create paper outline from style blueprint + intent |
| `GET` | `/blueprints/paper/{id}` | Get paper blueprint |
| `POST` | `/writing/draft` | Start or continue section draft |
| `POST` | `/writing/draft/stream` | Stream section draft (SSE) |
| `POST` | `/writing/revise` | Revise section with feedback |

## Data models (planned)

### StyleBlueprint

```json
{
  "id": "uuid",
  "author_id": "openalex:A123",
  "author_name": "Jane Researcher",
  "paper_ids": ["..."],
  "section_patterns": ["Problem → Related → Method → Experiments → Conclusion"],
  "tone": "formal, first-person plural, cautious claims",
  "contribution_framing": "emphasizes novelty vs prior work in intro",
  "citation_style_notes": "heavy related-work in intro; compares to 3–5 baselines",
  "sample_phrases": ["We propose...", "Our main contribution is..."]
}
```

### PaperBlueprint

```json
{
  "id": "uuid",
  "style_blueprint_id": "uuid",
  "topic": "Efficient attention for long documents",
  "sections": [
    { "name": "Abstract", "brief": "..." },
    { "name": "Introduction", "brief": "..." }
  ]
}
```

## Milestones

### Phase 3.1 — Author corpus ✅

- [x] `AuthorDiscoveryService` with OpenAlex author search + works (`app/services/author_discovery.py`)
- [x] Optional Semantic Scholar author lookup (parallel, deduped by name)
- [x] `GET /authors/search`, `GET /authors/{id}/papers` (`app/api/v1/endpoints/authors.py`)
- [x] Pydantic schemas: `AuthorResult`, `AuthorSearchResponse`, `AuthorPaper`, `AuthorPapersResponse` (`app/schemas/authors.py`)
- [x] Tests with mocked APIs — 6 tests, all passing (`tests/test_authors.py`)

### Phase 3.2 — Style blueprint ✅

- [x] `StyleBlueprintAgent` — analyses titles + abstracts; uses LLM when available, heuristic fallback otherwise (`app/agents/style_blueprint_agent.py`)
- [x] `POST /blueprints/style` — create blueprint from paper list; `GET /blueprints/style/{id}` — retrieve by UUID (`app/api/v1/endpoints/blueprints.py`)
- [x] In-memory `BlueprintStore` with create/get/delete/list (`app/services/blueprint_store.py`)
- [x] Pydantic schemas: `StyleBlueprintCreate`, `StyleBlueprintResponse`, `PaperInput` (`app/schemas/blueprints.py`)
- [x] 7 tests — API, store CRUD, agent heuristic, error cases; 20 total tests pass (`tests/test_blueprints.py`)

### Phase 3.3 — Paper blueprint ✅

- [x] `WritingAgent` outline mode — topic + optional style blueprint → `SectionBrief` list; LLM prompt when available, heuristic fallback otherwise (`app/agents/writing_agent.py`)
- [x] `PaperBlueprint` dataclass + `PaperBlueprintStore` in-memory store (`app/services/blueprint_store.py`)
- [x] `POST /blueprints/paper` — create paper outline (201); `GET /blueprints/paper/{id}` — retrieve by UUID (`app/api/v1/endpoints/blueprints.py`)
- [x] Pydantic schemas: `PaperBlueprintCreate`, `PaperBlueprintResponse`, `SectionBriefSchema` (`app/schemas/blueprints.py`)
- [x] 9 tests — API create/get/404, store CRUD, agent heuristic with/without style blueprint, missing topic error, store persistence; 29 total tests pass (`tests/test_paper_blueprints.py`)

### Phase 3.4 — Guided drafting ✅

- [x] Section streaming drafts grounded in paper blueprint context via `WritingAgent.draft_section_stream()` with LLM + heuristic fallback (`app/agents/writing_agent.py`)
- [x] `POST /writing/draft/stream` SSE endpoint and `POST /writing/revise` revision endpoint (`app/api/v1/endpoints/writing.py`)
- [x] In-memory `DraftStore` with latest-version tracking per paper blueprint + section (`app/services/draft_store.py`)
- [x] Draft/revision schemas: `DraftRequest`, `ReviseRequest`, `DraftResponse` (`app/schemas/blueprints.py`)
- [x] 6 writing tests — stream, revise, 404 cases, and versioning; 35 total tests pass (`tests/test_writing.py`)

### Phase 3.5 — Frontend ✅

- [x] Author search UI backed by `GET /authors/search` with author pick-list and corpus loading
- [x] Corpus selection + blueprint preview with selected-paper summary and stored style blueprint rendering
- [x] Paper intent form + section editor with streaming draft generation and revision controls
- [x] Sidebar navigation/toggles extended with a dedicated Writing Studio panel
- [x] Separate **Citation reference set** (search + multi-author corpus) from style corpus; topic search preserved when loading an author
- [x] Draft references panel shows numbered `allowed_references` and undefined citation markers
- [x] Frontend JS syntax verified with `node --check`; writing/blueprint regression tests pass

### Phase 3.6 — Docs & orchestrator

- [x] USER_GUIDE and API.md updated for Phase 3 writing + citation workflow
- [ ] Extend CrewAI orchestrator with `author_write` workflow (optional / deferred)

## Dependencies on Phase 2

| Phase 2 capability | Phase 3 use |
|--------------------|-------------|
| `PaperDiscoveryService` / sources | Extend for author-scoped queries |
| `PaperChatAgent` / `paper_rag.py` | Context building for corpus |
| `collection_store` pattern | Blueprint and draft storage pattern |
| CrewAI orchestrator | Optional multi-step author → blueprint → draft workflow |

## Design principles

1. **Author-first, not search-first** — corpus drives style; user topic drives content.
2. **Style ≠ citations** — style corpus and citation reference set are independent.
3. **Abstracts for MVP** — no PDF parsing; same constraint as Phase 2.
4. **Explicit blueprints** — style and structure are inspectable before drafting.
5. **Streaming drafts** — section generation uses SSE like synthesis/chat.
6. **In-memory stores** — no database required for MVP.
7. **Reuse agents** — new agents wrap existing LLM and discovery layers.

## Ports

| Worktree | Backend | Frontend |
|----------|---------|----------|
| Phase 1 (`agentic-search`) | 8000 | 3000 |
| Phase 2 (`paper-rag`) | 8001 | 3001 |
| Phase 3 (`writing-agent`) | 8002 | 3002 |

## Related docs

- [PHASE_2_PAPER_RAG.md](./PHASE_2_PAPER_RAG.md) — inherited baseline
- [ARCHITECTURE.md](./ARCHITECTURE.md) — worktrees and system layout
- [AGENTS.md](./AGENTS.md) — agents including style + writing
- [USER_GUIDE.md](./USER_GUIDE.md) — Writing Studio usage
- [API.md](./API.md) — authors, blueprints, writing endpoints
- [DEVELOPER.md](./DEVELOPER.md) — setup and contribution guide
