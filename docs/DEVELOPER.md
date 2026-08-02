# Developer Guide — STORM Perspectives (Phase 4)

## Documentation index

| Doc | Audience | Contents |
|-----|----------|----------|
| [USER_GUIDE.md](./USER_GUIDE.md) | End users | Writing Studio, search, collections, chat |
| [AGENTS.md](./AGENTS.md) | Developers | Phase 2–3 agents (Phase 4 agents TBD) |
| [API.md](./API.md) | Integrators | REST/SSE endpoints and schemas |
| [ARCHITECTURE.md](./ARCHITECTURE.md) | Developers | Layout, worktrees, data flows |
| [PHASE_4_STORM.md](./PHASE_4_STORM.md) | Everyone | Phase 4 STORM scope and milestones |
| [PHASE_3_WRITING_AGENT.md](./PHASE_3_WRITING_AGENT.md) | Everyone | Phase 3 writing baseline |
| [PHASE_2_PAPER_RAG.md](./PHASE_2_PAPER_RAG.md) | Everyone | Phase 2 inherited baseline |

## Setup

```bash
cd backend && uv sync
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8004

cd frontend && python3 -m http.server 3004
```

Requires Python ≥ 3.13, [uv](https://docs.astral.sh/uv/), and optionally Ollama.

## Architecture (summary)

```text
┌─────────────────────────────────────────────┐
│  API (FastAPI)                              │
│  agents.py, collections.py, orchestrator  │
├─────────────────────────────────────────────┤
│  Agents: IterativeResearch, PaperChat       │
│  Orchestrator: ResearchCrewOrchestrator     │
├─────────────────────────────────────────────┤
│  Services: discovery, collections, RAG    │
└─────────────────────────────────────────────┘
```

## Key files

### Agents

| Path | Role |
|------|------|
| `app/agents/iterative_research_agent.py` | Multi-round search + optional synthesis |
| `app/agents/paper_chat_agent.py` | Synthesis + RAG chat over selected papers |
| `app/agents/llm.py` | Ollama / OpenAI / FakeLLM factory |
| `app/agents/base.py` | `AgentContext`, `AgentResult`, `BaseAgent` |

### Orchestrator (CrewAI)

| Path | Role |
|------|------|
| `app/orchestrator/research_crew.py` | `ResearchCrewOrchestrator` — search/analyze/full crews |
| `app/orchestrator/tools.py` | CrewAI tools wrapping agents |
| `app/orchestrator/crew_llm.py` | `LangChainCrewLLM` — bridge to CrewAI |
| `app/orchestrator/state.py` | `OrchestratorState` shared tool state |

### Services

| Path | Role |
|------|------|
| `app/services/paper_discovery.py` | Multi-source search |
| `app/services/collection_store.py` | In-memory collection storage |
| `app/services/metadata_extractor.py` | Paper dict → bibliographic record |
| `app/services/paper_rag.py` | Context building for chat/synthesis |

### API

| Path | Role |
|------|------|
| `app/api/v1/endpoints/agents.py` | Search + LLM status |
| `app/api/v1/endpoints/collections.py` | Collections CRUD + synthesize + chat |
| `app/api/v1/endpoints/orchestrator.py` | `POST /orchestrator/run` |
| `app/api/v1/endpoints/discovery.py` | Source listing |

### Frontend

| Path | Role |
|------|------|
| `frontend/js/app.js` | Search streaming, pagination, selection, collection tabs |
| `frontend/index.html` | Layout and form controls |
| `frontend/css/styles.css` | Paper cards, tabs, selection dock |

## Adding a paper source

1. Create `app/services/sources/my_source.py` implementing `BasePaperSource`.
2. Register in `app/services/discovery_factory.py` `SOURCE_MAP`.
3. Add tests under `backend/tests/`.

## Adding an orchestrator workflow

1. Add a value to `OrchestratorWorkflow` in `research_crew.py`.
2. Define agents, tasks, and crew in a `_run_*_crew` method.
3. Add or reuse tools in `tools.py`.
4. Extend `OrchestratorRunRequest` schema if new parameters are needed.
5. Add tests in `tests/test_orchestrator.py`.

## Adding a CrewAI tool

```python
@tool("my_tool_name")
def my_tool(arg: str) -> str:
  """Docstring required by CrewAI."""
  # mutate state, call existing agent/service
  return json.dumps(result)
```

Register in `build_orchestrator_tools()` and assign to the relevant agent.

## Worktrees

```bash
cd /path/to/ResearchPilotAI

git worktree add ../ResearchPilot-agentic-search feature/agentic-search
git worktree add ../ResearchPilot-paper-rag -b feature/paper-rag feature/agentic-search
git worktree add ../ResearchPilot-writing-agent -b feature/writing-agent feature/paper-rag
git worktree add ../ResearchPilot-storm-perspectives -b feature/storm-perspectives feature/writing-agent
git worktree add ../ResearchPilot-storm-complete -b feature/storm-complete feature/storm-perspectives
```

| Worktree | Branch | Scope |
|----------|--------|--------|
| `ResearchPilot-agentic-search` | `feature/agentic-search` | Phase 1 |
| `ResearchPilot-paper-rag` | `feature/paper-rag` | Phase 2 |
| `ResearchPilot-writing-agent` | `feature/writing-agent` | Phase 3 |
| `ResearchPilot-storm-perspectives` | `feature/storm-perspectives` | Phase 4 baseline |
| `ResearchPilot-storm-complete` | `feature/storm-complete` | Phase 4 complete (this) |

## Tests

```bash
cd backend
OLLAMA_MODEL="" uv run pytest -v
```

| Test file | Covers |
|-----------|--------|
| `test_iterative_research.py` | Search agent |
| `test_collections.py` | Collection API |
| `test_paper_chat.py` | PaperChatAgent |
| `test_orchestrator.py` | CrewAI tools + orchestrator |
| `test_orchestrator_api.py` | Orchestrator endpoint |
| `test_api.py` | Agents API |
| `test_paper_discovery.py` | Discovery service |

## Environment variables

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_MODEL` | `gemma3:4b` | Ollama model; set `""` to disable |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama URL |
| `OPENAI_API_KEY` | — | OpenAI fallback |
| `OPENAI_MODEL` | `gpt-4o-mini` | OpenAI model name |

## Conventions

- **Streaming**: prefer `*_stream` methods; aggregate in non-stream endpoints.
- **Agents**: implement `run()` via `run_stream()` where applicable.
- **Schemas**: Pydantic models in `app/schemas/`; one file per domain.
- **Tests**: use `FakeLLM` and mocked discovery; no network in unit tests.
- **CrewAI tools**: always include docstrings; bind to `OrchestratorState` via closure.

## Related docs

- [AGENTS.md](./AGENTS.md) — detailed agent behavior
- [API.md](./API.md) — endpoint reference
- [PHASE_2_PAPER_RAG.md](./PHASE_2_PAPER_RAG.md) — phase design
