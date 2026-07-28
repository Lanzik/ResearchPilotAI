# Developer Guide — Agentic Search

## Documentation index

| Doc | Audience | Contents |
|-----|----------|----------|
| [USER_GUIDE.md](./USER_GUIDE.md) | End users | UI, rounds, deep search, synthesis |
| [AGENTS.md](./AGENTS.md) | Developers | Agents, LLM calls, functions, data flow |
| [API.md](./API.md) | Integrators | REST/SSE endpoints and schemas |
| [ARCHITECTURE.md](./ARCHITECTURE.md) | Developers | Layout, worktrees, phase boundaries |
| [PHASE_2_PAPER_RAG.md](./PHASE_2_PAPER_RAG.md) | Next phase | Selected papers + RAG chat plan |

## Architecture (summary)

```text
┌─────────────────────────────────────┐
│  API (FastAPI)                      │
│  agents.py, discovery.py (sources)  │
├─────────────────────────────────────┤
│  IterativeResearchAgent + Ollama    │
├─────────────────────────────────────┤
│  PaperDiscoveryService              │
│  arXiv, Semantic Scholar, OpenAlex  │
└─────────────────────────────────────┘
```

## Agentic search flow

1. User sends a natural-language research question.
2. `IterativeResearchAgent` asks the LLM to plan concise academic search queries.
3. `PaperDiscoveryService` searches configured sources in parallel.
4. The LLM generates follow-up queries from intermediate results (titles, or titles+abstracts if `deep_search`).
5. Papers are deduplicated and synthesized into a report (streamed).

## Key files

| Path | Role |
|------|------|
| `app/agents/iterative_research_agent.py` | Agentic search logic + streaming events |
| `app/agents/llm.py` | Ollama / OpenAI / FakeLLM factory |
| `app/agents/base.py` | `AgentContext`, `AgentResult`, `BaseAgent` |
| `app/services/paper_discovery.py` | Multi-source search orchestrator |
| `app/services/discovery_factory.py` | Source selection helper |
| `app/api/v1/endpoints/agents.py` | `/agents/research/iterative` (+ stream) |
| `frontend/js/app.js` | Streaming search UI |

## Adding a paper source

1. Create `app/services/sources/my_source.py` implementing `BasePaperSource`.
2. Register in `app/services/discovery_factory.py` `SOURCE_MAP`.
3. Add tests under `backend/tests/`.

## Worktrees

```bash
# Main repo root
cd /path/to/ResearchPilotAI

# This phase (agentic search)
git worktree add ../ResearchPilot-agentic-search feature/agentic-search

# Next phase (paper selection + RAG chat)
git worktree add ../ResearchPilot-paper-rag -b feature/paper-rag feature/agentic-search
```

| Worktree | Branch | Scope |
|----------|--------|--------|
| `ResearchPilot-agentic-search` | `feature/agentic-search` | Multi-round search + synthesis |
| `ResearchPilot-paper-rag` | `feature/paper-rag` | Select papers, metadata, RAG chat |

This branch intentionally excludes library, vector index, PDF parsing, and ranking beyond basic discovery scoring.

## Tests

```bash
cd backend
OLLAMA_MODEL="" uv run pytest -v
```

## Next phase

See [PHASE_2_PAPER_RAG.md](./PHASE_2_PAPER_RAG.md) for the implementation plan in `ResearchPilot-paper-rag`.
