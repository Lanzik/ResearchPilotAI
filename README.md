# ResearchPilot — Phase 4 Complete: STORM Integration & UI/UX

**Branch:** `feature/storm-complete`  
**Worktree:** `ResearchPilot-storm-complete`  
**Base:** `feature/storm-perspectives` (Phase 4.1–4.3)

Finish Phase 4 by integrating STORM pipeline elements end-to-end and completing the UI/UX: perspectives → conversations → dossier → outline → article drafting → export, as one polished studio flow.

## Focus of this worktree

| Area | Goal |
|------|------|
| **Integration** | Wire Phase 4.4 article generation into the STORM session (dossier refs → WritingAgent) |
| **UI/UX** | Complete studio flow: clear stages, conversation viewer, outline/report, draft handoff |
| **Polish** | Coherent navigation across Search / Writing / STORM; export Markdown |

## Inherited Phase 4 capabilities

| Step | Capability | Status |
|------|------------|--------|
| 1 | Perspective discovery | Done (4.1) |
| 2 | Perspective-guided conversations | Done (4.2) |
| 3 | Information curation (gaps, roadmap, mind map) | Done (4.3b) |
| 4 | STORM outline | Done (4.3) |
| 5 | Section writing with citations from dossier | In progress (4.4) |
| 6 | Polish / export + complete UI | In progress (4.5) |

## Phase overview

| Phase | Branch | What it does |
|-------|--------|--------------|
| 1 | `feature/agentic-search` | Multi-round search + global post-search synthesis |
| 2 | `feature/paper-rag` | Search → select papers → metadata → synthesis → chat |
| 3 | `feature/writing-agent` | Author style + separate citations → outline → guided drafting |
| 4 | `feature/storm-perspectives` | STORM pre-writing + perspective-guided research |
| 4 complete | `feature/storm-complete` (this) | Integrate elements + complete UI/UX |

## Documentation

| Doc | Audience | Contents |
|-----|----------|----------|
| [docs/PHASE_4_STORM.md](docs/PHASE_4_STORM.md) | Everyone | Phase 4 scope, architecture, milestones |
| [docs/PHASE_3_WRITING_AGENT.md](docs/PHASE_3_WRITING_AGENT.md) | Everyone | Phase 3 baseline (inherited) |
| [docs/USER_GUIDE.md](docs/USER_GUIDE.md) | End users | STORM + Writing Studio |
| [docs/API.md](docs/API.md) | Integrators | REST/SSE endpoints |
| [docs/AGENTS.md](docs/AGENTS.md) | Developers | Agents and LLM flows |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Developers | Worktrees and system layout |
| [docs/DEVELOPER.md](docs/DEVELOPER.md) | Contributors | Setup and contribution |

## Quick start

### 1. Start Ollama

```bash
ollama pull gemma3:4b
ollama serve
```

### 2. Backend

```bash
cd backend && uv sync
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8004
```

### 3. Frontend

```bash
cd frontend && python3 -m http.server 3004
```

Open [http://localhost:3004](http://localhost:3004). API docs: [http://localhost:8004/docs](http://localhost:8004/docs).

Use port **8004/3004** so Phase 4 perspectives (`8003/3003`) and Phases 1–3 can run in parallel.

## Tests

```bash
cd backend
OLLAMA_MODEL="" uv run pytest -v
```

Inherited Phase 3–4 suite plus `tests/test_storm.py`.
