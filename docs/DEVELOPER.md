# Developer Guide — Agentic Search

## Architecture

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
4. The LLM generates follow-up queries from intermediate results.
5. Papers are deduplicated and synthesized into a report.

## Key files

| Path | Role |
|------|------|
| `app/agents/iterative_research_agent.py` | Agentic search logic |
| `app/agents/llm.py` | Ollama / OpenAI / FakeLLM factory |
| `app/services/paper_discovery.py` | Multi-source search orchestrator |
| `app/services/discovery_factory.py` | Source selection helper |
| `app/api/v1/endpoints/agents.py` | `/agents/research/iterative` |
| `frontend/js/app.js` | Single-page agentic search UI |

## Adding a paper source

1. Create `app/services/sources/my_source.py` implementing `BasePaperSource`.
2. Register in `app/services/discovery_factory.py` `SOURCE_MAP`.
3. Add tests under `backend/tests/`.

## Worktree

```bash
# From the main repo
git worktree add ../ResearchPilot-agentic-search feature/agentic-search
```

This branch intentionally excludes library, vector index, PDF parsing, ranking, and other phase-2 features.
