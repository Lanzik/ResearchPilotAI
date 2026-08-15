# ResearchPilot — Phase 6: Unified Workspace UI/UX

**Branch:** `feature/phase-6`  
**Worktree:** `ResearchPilot-phase-6`  
**Base:** `feature/storm-complete` (Phase 4 complete)

Polish the product shell so Research Studio, Writing Studio, and STORM Studio share one workspace: collapsible sidebars, floating author/style tools beside search, Collections above results, and clearer handoffs into citation drafting.

## Focus of this worktree

| Area | Goal |
|------|------|
| **Workspace shell** | Left nav + collapsible rails; studio panels without siloed pages |
| **Research Studio** | Search, collections, author corpus, and style blueprint on one surface |
| **Writing handoff** | Route “add papers” actions to the right picker when nothing is selected |
| **Docs** | Developer + review guide for the frontend-heavy delta |

## Inherited capabilities

| Phase | Capability | Status |
|-------|------------|--------|
| 1–2 | Agentic search, collections, RAG chat, CrewAI orchestrator | Done |
| 3 | Author corpus, style/paper blueprints, guided draft/revise | Done |
| 4 | STORM perspectives, interviews, gaps, roadmap, mind map | Done |
| 6 | Unified workspace UX (this branch) | Done |

## Phase overview

| Phase | Branch | What it does |
|-------|--------|--------------|
| 1 | `feature/agentic-search` | Multi-round search + global post-search synthesis |
| 2 | `feature/paper-rag` | Search → select papers → metadata → synthesis → chat |
| 3 | `feature/writing-agent` | Author style + separate citations → outline → guided drafting |
| 4 | `feature/storm-perspectives` | STORM pre-writing + perspective-guided research |
| 4 complete | `feature/storm-complete` | STORM integration + studio UI baseline |
| 6 | `feature/phase-6` (this) | Unified workspace UI/UX |

## Documentation

| Doc | Audience | Contents |
|-----|----------|----------|
| [docs/PHASE_6_WORKSPACE.md](docs/PHASE_6_WORKSPACE.md) | Everyone | Phase 6 scope, UX map, milestones |
| [docs/DEVELOPER.md](docs/DEVELOPER.md) | Contributors | Setup + **code review guide** |
| [docs/USER_GUIDE.md](docs/USER_GUIDE.md) | End users | Workspace walkthrough |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Developers | Layout and worktrees |
| [docs/API.md](docs/API.md) | Integrators | REST/SSE (unchanged in Phase 6) |
| [docs/AGENTS.md](docs/AGENTS.md) | Developers | Agents and LLM flows |
| [docs/PHASE_4_STORM.md](docs/PHASE_4_STORM.md) | Everyone | STORM baseline |
| [docs/PHASE_3_WRITING_AGENT.md](docs/PHASE_3_WRITING_AGENT.md) | Everyone | Writing baseline |

## Quick start

### 1. Start Ollama

```bash
ollama pull gemma3n:e4b
ollama serve
```

### 2. Backend (API unchanged — port 8004)

```bash
cd backend && uv sync
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8004
```

### 3. Frontend (recommend 3006 for this worktree)

```bash
cd frontend && python3 -m http.server 3006
```

Open [http://localhost:3006](http://localhost:3006). API docs: [http://localhost:8004/docs](http://localhost:8004/docs).

`frontend/js/app.js` expects the API at `http://localhost:8004`.

## What changed in Phase 6 (review this first)

Primary diff vs `feature/storm-complete`:

- `frontend/index.html` — workspace shell, left/right toggles, Author Corpus Reset
- `frontend/js/app.js` — sidebar UX, visibility, reset, empty-selection navigation
- `frontend/css/styles.css` — collapse / float / hide layout rules

Backend agents and `/api/v1/*` contracts are unchanged. Start with [docs/DEVELOPER.md](docs/DEVELOPER.md#code-review-guide-phase-6).

## Tests

```bash
cd backend
OLLAMA_MODEL="" uv run pytest -v
```

Inherited Phase 2–4 suite (`tests/test_storm.py`, writing, collections, …). Phase 6 has no new backend tests; verify UI manually with the checklist in the developer guide.
