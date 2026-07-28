# ResearchPilot — Phase 2: Paper RAG

**Branch:** `feature/paper-rag`  
**Worktree:** `ResearchPilot-paper-rag`

Build on Phase 1 agentic search: after papers are found, **select many papers**, extract **metadata**, run **focused synthesis**, and **chat** with an agent about those papers (simple RAG).

## Phase 1 vs Phase 2

| Phase | Branch | What it does |
|-------|--------|--------------|
| 1 | `feature/agentic-search` | Multi-round search + global synthesis |
| 2 | `feature/paper-rag` (this) | Select papers → metadata → chat |

Phase 1 lives in `ResearchPilot-agentic-search`. This worktree adds collections, metadata, synthesis, and chat.

## Start here

1. Implementation plan: [docs/PHASE_2_PAPER_RAG.md](docs/PHASE_2_PAPER_RAG.md)
2. Phase 1 reference: [docs/AGENTS.md](docs/AGENTS.md), [docs/USER_GUIDE.md](docs/USER_GUIDE.md)

## Development

```bash
cd backend && uv sync
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8001

cd frontend && python3 -m http.server 3001
```

Use port 8001/3001 if Phase 1 runs on 8000/3000.

## Tests

```bash
cd backend
OLLAMA_MODEL="" uv run pytest -v
```
