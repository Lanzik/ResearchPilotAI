# Developer Guide — Unified Workspace (Phase 6)

## Documentation index

| Doc | Audience | Contents |
|-----|----------|----------|
| [USER_GUIDE.md](./USER_GUIDE.md) | End users | Research / Writing / STORM workspace |
| [PHASE_6_WORKSPACE.md](./PHASE_6_WORKSPACE.md) | Everyone | Phase 6 scope and UX milestones |
| [AGENTS.md](./AGENTS.md) | Developers | Phase 2–4 agents and LLM flows |
| [API.md](./API.md) | Integrators | REST/SSE endpoints and schemas |
| [ARCHITECTURE.md](./ARCHITECTURE.md) | Developers | Layout, worktrees, data flows |
| [PHASE_4_STORM.md](./PHASE_4_STORM.md) | Everyone | STORM baseline |
| [PHASE_3_WRITING_AGENT.md](./PHASE_3_WRITING_AGENT.md) | Everyone | Writing baseline |
| [PHASE_2_PAPER_RAG.md](./PHASE_2_PAPER_RAG.md) | Everyone | Collections / RAG baseline |

## Setup

```bash
cd backend && uv sync
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8004

cd frontend && python3 -m http.server 3006
```

Requires Python ≥ 3.13, [uv](https://docs.astral.sh/uv/), and optionally Ollama.

Open [http://localhost:3006](http://localhost:3006). Confirm the header LLM badge is healthy before reviewing UI flows.

## Architecture (summary)

```text
┌─────────────────────────────────────────────┐
│  Frontend workspace shell                   │
│  Left nav · Research / Writing / STORM      │
│  Right rail · Author corpus + style         │
├─────────────────────────────────────────────┤
│  API (FastAPI) — unchanged in Phase 6       │
│  agents, authors, blueprints, writing,      │
│  collections, storm, orchestrator           │
├─────────────────────────────────────────────┤
│  Agents + services (Phases 2–4)             │
└─────────────────────────────────────────────┘
```

## Key files

### Frontend (Phase 6 primary review surface)

| Path | Role |
|------|------|
| `frontend/index.html` | Workspace shell, studio panels, sidebar toggles, Author Corpus Reset |
| `frontend/js/app.js` | Panel switching, collapse/visibility, corpus reset, citation picking |
| `frontend/css/styles.css` | `.workspace-shell`, `.paper-search-layout`, collapse / float / hide |

### Agents (inherited)

| Path | Role |
|------|------|
| `app/agents/iterative_research_agent.py` | Multi-round search + optional synthesis |
| `app/agents/paper_chat_agent.py` | Synthesis + RAG chat over selected papers |
| `app/agents/style_blueprint_agent.py` | Style blueprint from author corpus |
| `app/agents/writing_agent.py` | Outline, draft stream, revise |
| `app/agents/storm_research_agent.py` | Full STORM pipeline |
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
| `app/services/author_discovery.py` | Author resolve + author papers |
| `app/services/collection_store.py` | In-memory collection storage |
| `app/services/blueprint_store.py` | Style + paper blueprints |
| `app/services/draft_store.py` | Section drafts |
| `app/services/storm_store.py` | STORM sessions / dossier |
| `app/services/paper_rag.py` | Context building for chat/synthesis |

### API

| Path | Role |
|------|------|
| `app/api/v1/endpoints/agents.py` | Search + LLM status |
| `app/api/v1/endpoints/authors.py` | Author search + corpus |
| `app/api/v1/endpoints/blueprints.py` | Style + paper blueprints |
| `app/api/v1/endpoints/writing.py` | Draft / revise streams |
| `app/api/v1/endpoints/collections.py` | Collections CRUD + synthesize + chat |
| `app/api/v1/endpoints/storm.py` | STORM REST + SSE |
| `app/api/v1/endpoints/orchestrator.py` | `POST /orchestrator/run` |
| `app/api/v1/endpoints/discovery.py` | Source listing |

---

## Code review guide (Phase 6)

Use this when reviewing `feature/phase-6` against `feature/storm-complete`.

### Scope

| In scope | Out of scope |
|----------|--------------|
| `frontend/index.html`, `frontend/js/app.js`, `frontend/css/styles.css` | New backend endpoints / agent behavior |
| Workspace navigation and visibility UX | Changing citation vs style pool API contracts |
| Docs under `docs/` + root `README.md` | Database / auth / PDF parsing |

### Suggested review order

1. Read [PHASE_6_WORKSPACE.md](./PHASE_6_WORKSPACE.md) for the UX map and milestones.
2. Diff frontend only:

   ```bash
   git diff feature/storm-complete...feature/phase-6 -- frontend/ docs/ README.md
   ```

3. Walk the HTML shell (`#workspaceShell` → left nav → `#workspacePanels` → `#authorCorpusSidebar`).
4. Trace JS entry points: `bindSidebarUX()`, `showWorkspacePanel()`, `resetAuthorCorpus()`, reference add helpers.
5. Spot-check CSS for collapse/hidden classes interacting correctly.
6. Run backend tests (regression) and the manual UI checklist below.

### Invariants reviewers should enforce

1. **API stability** — Phase 6 must not change request/response shapes under `/api/v1/*`.
2. **Style ≠ citations** — Author corpus / style blueprint must not silently fill `state.referencePapers`.
3. **Aliases resolve to Research Studio** — `PANEL_ALIASES` targets (`feature-collections`, `feature-author-corpus`, …) open `feature-discovery`.
4. **Hide vs collapse** — Unchecking sections removes content (`aside-user-hidden` / `collection-user-hidden`); collapse only shrinks chrome.
5. **All-off right rail** — Unchecking every aside checkbox sets `right-sidebar-hidden` and hides `#authorCorpusSidebar`.
6. **Empty add-paper actions navigate** — `addSelectedSearchToReferences` / `addSelectedCorpusToReferences` scroll to the picker when selection is empty.
7. **Reset is local** — `resetAuthorCorpus()` clears author/corpus/blueprint UI state only (not topic search results or citation set).
8. **Persistence is limited** — only `rp-sidebar-collapsed` and `rp-right-sidebar-collapsed` in `localStorage`.

### Key symbols to read carefully

| Symbol | File | Why |
|--------|------|-----|
| `PANEL_ALIASES` / `showWorkspacePanel` | `app.js` | Studio switching + scroll targets |
| `applyAsideSectionVisibility` | `app.js` | Right-rail show/hide + full hide |
| `applyCollectionSectionVisibility` | `app.js` | Collections panel / block visibility |
| `setSidebarCollapsed` / `setRightSidebarCollapsed` | `app.js` | Collapse + persistence |
| `syncRightSidebarIconStates` | `app.js` | Icon strip matches real visibility |
| `resetAuthorCorpus` | `app.js` | Author tools reset |
| `addSelectedSearchToReferences` | `app.js` | Writing ← Research handoff |
| `.workspace-shell` / `.paper-search-layout` | `styles.css` | Grid + collapsed / hidden modes |
| `#authorCorpusResetBtn` | `index.html` | Reset control wiring |

### Manual UI checklist

With backend on `8004` and UI on `3006`:

- [ ] Left nav switches Research / Writing / STORM; only one `.workspace-panel` visible
- [ ] Collapse left sidebar → icons remain usable; preference survives refresh
- [ ] Collapse right sidebar → icon strip shows only currently visible sections
- [ ] Uncheck all Right panel toggles → right rail fully hidden; re-check restores it
- [ ] Collections All/None toggles metadata / synthesis / chat blocks independently of the panel toggle
- [ ] Author search → load corpus → Create Blueprint still works beside search results
- [ ] **Reset** clears author input, matches, corpus, and blueprint UI without wiping topic search papers
- [ ] Writing Studio → Add search papers with no selection jumps to Research Studio results
- [ ] Writing Studio → Add corpus papers with no selection jumps to author tools (and re-enables author search if hidden)
- [ ] Citation reference set still independent of style corpus unless papers were explicitly added

### Automated regression

```bash
cd backend
OLLAMA_MODEL="" uv run pytest -v
```

Expect the inherited Phase 2–4 suite to stay green. Phase 6 adds no backend tests.

### Common review pitfalls

| Pitfall | What to check |
|---------|----------------|
| Broken scroll targets | `scrollTarget` ids still exist in `index.html` |
| Stale icon strip | `syncRightSidebarIconStates` after visibility and collapse changes |
| Style blueprint gated twice | User toggle + `updateStyleBlueprintVisibility()` (needs loaded blueprint) |
| Hard-coded API port | `API_BASE_URL` is `http://localhost:8004` — document if reviewers run another port |

---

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
git worktree add ../ResearchPilot-phase-6 -b feature/phase-6 feature/storm-complete
```

| Worktree | Branch | Scope |
|----------|--------|--------|
| `ResearchPilot-agentic-search` | `feature/agentic-search` | Phase 1 |
| `ResearchPilot-paper-rag` | `feature/paper-rag` | Phase 2 |
| `ResearchPilot-writing-agent` | `feature/writing-agent` | Phase 3 |
| `ResearchPilot-storm-perspectives` | `feature/storm-perspectives` | Phase 4 baseline |
| `ResearchPilot-storm-complete` | `feature/storm-complete` | Phase 4 complete |
| `ResearchPilot-phase-6` | `feature/phase-6` | Phase 6 unified workspace (this) |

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
| `test_authors.py` | Author discovery |
| `test_blueprints.py` / `test_paper_blueprints.py` | Style + paper blueprints |
| `test_writing.py` | Draft / revise |
| `test_storm.py` | STORM pipeline |

## Environment variables

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_MODEL` | `gemma3n:e4b` | Ollama model; set `""` to disable |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama URL |
| `OPENAI_API_KEY` | — | OpenAI fallback |
| `OPENAI_MODEL` | `gpt-4o-mini` | OpenAI model name |

## Conventions

- **Streaming**: prefer `*_stream` methods; aggregate in non-stream endpoints.
- **Agents**: implement `run()` via `run_stream()` where applicable.
- **Schemas**: Pydantic models in `app/schemas/`; one file per domain.
- **Tests**: use `FakeLLM` and mocked discovery; no network in unit tests.
- **CrewAI tools**: always include docstrings; bind to `OrchestratorState` via closure.
- **Frontend state**: keep style corpus and `referencePapers` citation set separate.
- **Workspace UX**: panel aliases and scroll targets stay in sync with `index.html` ids.

## Related docs

- [PHASE_6_WORKSPACE.md](./PHASE_6_WORKSPACE.md) — Phase 6 design
- [AGENTS.md](./AGENTS.md) — detailed agent behavior
- [API.md](./API.md) — endpoint reference
- [ARCHITECTURE.md](./ARCHITECTURE.md) — system layout
