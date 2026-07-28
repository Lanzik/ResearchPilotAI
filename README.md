# ResearchPilot — Phase 2: Paper RAG

**Branch:** `feature/paper-rag`  
**Worktree:** `ResearchPilot-paper-rag`

Agentic paper search, multi-select collections, metadata extraction, focused synthesis, RAG chat, and a **CrewAI orchestrator** that coordinates specialist agents.

## What this phase does

| Step | Capability |
|------|------------|
| 1 | **Search** — multi-round agentic search across arXiv, OpenAlex, Semantic Scholar |
| 2 | **Select** — choose papers from paginated results (5 per page) |
| 3 | **Collect** — open selected papers in a collection tab |
| 4 | **Metadata** — extract normalized bibliographic records |
| 5 | **Synthesize** — on-demand summary of selected papers only |
| 6 | **Chat** — RAG Q&A grounded in selected paper abstracts |
| 7 | **Orchestrate** — CrewAI workflows via `/api/v1/orchestrator/run` |

## Phase 1 vs Phase 2

| Phase | Branch | What it does |
|-------|--------|--------------|
| 1 | `feature/agentic-search` | Multi-round search + global post-search synthesis |
| 2 | `feature/paper-rag` (this) | Search → select papers → metadata → synthesis → chat |

Phase 2 **does not** auto-synthesize after search (`skip_synthesis: true` by default). Synthesis happens only on papers you select.

## Documentation

| Doc | Audience | Contents |
|-----|----------|----------|
| [docs/USER_GUIDE.md](docs/USER_GUIDE.md) | End users | UI walkthrough, search, collections, chat |
| [docs/API.md](docs/API.md) | Integrators | REST/SSE endpoints |
| [docs/AGENTS.md](docs/AGENTS.md) | Developers | Agents, orchestrator, LLM calls |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Developers | System layout, worktrees |
| [docs/DEVELOPER.md](docs/DEVELOPER.md) | Contributors | Setup, tests, extending the codebase |
| [docs/PHASE_2_PAPER_RAG.md](docs/PHASE_2_PAPER_RAG.md) | Everyone | Phase 2 scope, status, design decisions |

## Quick start

### 1. Start Ollama

```bash
ollama pull gemma3:4b
ollama serve
```

### 2. Backend

```bash
cd backend && uv sync
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8001
```

### 3. Frontend

```bash
cd frontend && python3 -m http.server 3001
```

Open [http://localhost:3001](http://localhost:3001). API docs: [http://localhost:8001/docs](http://localhost:8001/docs).

Use port **8001/3001** if Phase 1 runs on 8000/3000.

## Tests

```bash
cd backend
OLLAMA_MODEL="" uv run pytest -v
```

37 tests — agents, collections, orchestrator, discovery.
