# ResearchPilot — Phase 3: Writing Agent

**Branch:** `feature/writing-agent`  
**Worktree:** `ResearchPilot-writing-agent`

Author-centric research writing: fetch an author's corpus, learn their style and structure, build a paper blueprint, and get guided help drafting sections.

## What this phase does

| Step | Capability | Status |
|------|------------|--------|
| 1 | **Author lookup** — find author by name across OpenAlex, Semantic Scholar, arXiv | Planned |
| 2 | **Author corpus** — fetch and rank papers by a specific author | Planned |
| 3 | **Style blueprint** — extract writing patterns, section structure, tone from corpus | Planned |
| 4 | **Paper blueprint** — outline a new paper inspired by the author's style | Planned |
| 5 | **Guided writing** — section-by-section drafting with author-style grounding | Planned |
| 6 | **Revision** — refine sections against blueprint and related papers | Planned |

## Phase overview

| Phase | Branch | What it does |
|-------|--------|--------------|
| 1 | `feature/agentic-search` | Multi-round search + global post-search synthesis |
| 2 | `feature/paper-rag` | Search → select papers → metadata → synthesis → chat |
| 3 | `feature/writing-agent` (this) | Author corpus → style blueprint → guided paper writing |

Phase 3 builds on Phase 2 discovery, collections, and RAG. It adds an **author-first** workflow for learning from a researcher’s published work and applying that style to new drafts.

## Documentation

| Doc | Audience | Contents |
|-----|----------|----------|
| [docs/PHASE_3_WRITING_AGENT.md](docs/PHASE_3_WRITING_AGENT.md) | Everyone | Phase 3 scope, architecture, milestones |
| [docs/USER_GUIDE.md](docs/USER_GUIDE.md) | End users | Phase 2 UI (reference until Phase 3 UI ships) |
| [docs/API.md](docs/API.md) | Integrators | REST/SSE endpoints (Phase 2 + new writing endpoints) |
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

Inherited Phase 2 test suite — writing-agent tests to be added.
