# Architecture

## System diagram

```text
┌─────────────────────────────────────────────────────────────┐
│  Frontend (static HTML + app.js)                            │
│  - Search form, streaming results, typewriter synthesis     │
└───────────────────────────┬─────────────────────────────────┘
                            │ HTTP / SSE
┌───────────────────────────▼─────────────────────────────────┐
│  FastAPI (`app/main.py`)                                    │
│  `/api/v1/agents/*`  `/api/v1/discovery/*`                  │
└───────────────────────────┬─────────────────────────────────┘
                            │
        ┌───────────────────┴───────────────────┐
        ▼                                       ▼
┌───────────────────┐                 ┌───────────────────┐
│ IterativeResearch │                 │ PaperDiscovery    │
│ Agent + LLM       │                 │ Service           │
│ (Ollama/OpenAI)   │                 │ (parallel search) │
└───────────────────┘                 └─────────┬─────────┘
                                              │
                    ┌─────────────────────────┼─────────────────────────┐
                    ▼                         ▼                         ▼
              ArxivSource            SemanticScholarSource        OpenAlexSource
```

## Repository layout

```text
ResearchPilot-agentic-search/     # worktree: feature/agentic-search
├── backend/
│   ├── app/
│   │   ├── agents/           # Agents + LLM factory
│   │   ├── api/v1/           # FastAPI routes
│   │   ├── models/           # Paper datamodel
│   │   ├── schemas/          # Pydantic API schemas
│   │   └── services/
│   │       ├── paper_discovery.py
│   │       ├── discovery_factory.py
│   │       └── sources/      # arXiv, S2, OpenAlex
│   └── tests/
├── frontend/
│   ├── index.html
│   └── js/app.js
└── docs/
```

## Git worktrees

This project uses multiple worktrees from one git repo:

| Path | Branch | Focus |
|------|--------|--------|
| `ResearchPilotAI` | `main` | Main repo root |
| `ResearchPilot-agentic-search` | `feature/agentic-search` | Agentic search (this phase) |
| `ResearchPilot-paper-discovery` | `feature/paper-discovery` | Broader discovery prototype |
| `ResearchPilot-paper-rag` | `feature/paper-rag` | Phase 2: selected papers + RAG chat |

Create the RAG worktree (from main repo):

```bash
cd /path/to/ResearchPilotAI
git worktree add ../ResearchPilot-paper-rag -b feature/paper-rag feature/agentic-search
```

## Design principles (current phase)

1. **Agents orchestrate; services fetch** — search APIs stay in `PaperDiscoveryService`.
2. **Streaming first** — `run_stream()` is the source of truth; `run()` aggregates.
3. **No PDF parsing yet** — metadata from discovery APIs only.
4. **Local LLM default** — Ollama + small model for development.

## Phase boundaries

| Phase | Branch | Capabilities |
|-------|--------|--------------|
| 1 (current) | `feature/agentic-search` | Multi-round agent search + synthesis |
| 2 (next) | `feature/paper-rag` | Select papers, extract metadata, RAG chat |

See [PHASE_2_PAPER_RAG.md](./PHASE_2_PAPER_RAG.md).
