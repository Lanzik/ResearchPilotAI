# ResearchPilot — Phase 3: Writing Agent

**Branch:** `feature/writing-agent`  
**Worktree:** `ResearchPilot-writing-agent`

Author-centric research writing: fetch an author's corpus, learn their style and structure, attach a separate citation set from any authors, build a paper blueprint, and draft/revise sections with inline references.

## What this phase does

| Step | Capability | Status |
|------|------------|--------|
| 1 | **Author lookup** — find author by name across OpenAlex / Semantic Scholar | Done |
| 2 | **Author corpus** — fetch and select papers by a specific author | Done |
| 3 | **Style blueprint** — extract writing patterns, section structure, tone from corpus | Done |
| 4 | **Citation reference set** — attach papers from topic search and/or other authors (separate from style) | Done |
| 5 | **Paper blueprint** — outline a new paper inspired by the author's style | Done |
| 6 | **Guided writing** — section-by-section drafting with numbered citations | Done |
| 7 | **Revision** — refine sections against feedback and allowed references | Done |

## Phase overview

| Phase | Branch | What it does |
|-------|--------|--------------|
| 1 | `feature/agentic-search` | Multi-round search + global post-search synthesis |
| 2 | `feature/paper-rag` | Search → select papers → metadata → synthesis → chat |
| 3 | `feature/writing-agent` (this) | Author style + separate citations → outline → guided drafting |

Phase 3 builds on Phase 2 discovery, collections, and RAG. Style learning (author X) and citations (authors Y/Z/M or search hits) are independent.

## Documentation

| Doc | Audience | Contents |
|-----|----------|----------|
| [docs/PHASE_3_WRITING_AGENT.md](docs/PHASE_3_WRITING_AGENT.md) | Everyone | Phase 3 scope, architecture, milestones |
| [docs/USER_GUIDE.md](docs/USER_GUIDE.md) | End users | Writing Studio + collections UI |
| [docs/API.md](docs/API.md) | Integrators | REST/SSE endpoints (authors, blueprints, writing) |
| [docs/AGENTS.md](docs/AGENTS.md) | Developers | Agents, orchestrator, LLM calls |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Developers | System layout, worktrees |
| [docs/DEVELOPER.md](docs/DEVELOPER.md) | Contributors | Setup, tests, extending the codebase |
| [docs/PHASE_2_PAPER_RAG.md](docs/PHASE_2_PAPER_RAG.md) | Everyone | Phase 2 scope (inherited baseline) |

## Quick start

### 1. Start Ollama

```bash
ollama pull gemma3:4b
ollama serve
```

### 2. Backend

```bash
cd backend && uv sync
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8002
```

### 3. Frontend

```bash
cd frontend && python3 -m http.server 3002
```

Open [http://localhost:3002](http://localhost:3002). API docs: [http://localhost:8002/docs](http://localhost:8002/docs).

Use port **8002/3002** so Phase 1 (8000/3000) and Phase 2 (8001/3001) can run in parallel.

## Tests

```bash
cd backend
OLLAMA_MODEL="" uv run pytest -v
```
