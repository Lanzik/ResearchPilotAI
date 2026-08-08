# Architecture

## System diagram (Phase 6 workspace)

```text
┌──────────────────────────────────────────────────────────────────┐
│  Frontend workspace shell                                        │
│  Left: Research / Writing / STORM + visibility toggles           │
│  Main: active studio panel                                       │
│  Right (Research): author corpus + style blueprint float rail    │
└────────────────────────────┬─────────────────────────────────────┘
                             │ HTTP / SSE
┌────────────────────────────▼─────────────────────────────────────┐
│  FastAPI (`app/main.py`) — Phase 2–4 APIs (unchanged in Phase 6) │
│  `/api/v1/agents/*`  `/api/v1/collections/*`  `/api/v1/authors/*`│
│  `/api/v1/blueprints/*`  `/api/v1/writing/*`  `/api/v1/storm/*`  │
│  `/api/v1/orchestrator/*`  `/api/v1/discovery/*`                 │
└────────────────────────────┬─────────────────────────────────────┘
                             │
     ┌───────────────────────┼───────────────────────┐
     ▼                       ▼                       ▼
┌─────────────┐    ┌─────────────────┐    ┌──────────────────────┐
│ Iterative   │    │ Writing / Style │    │ StormResearchAgent   │
│ Research +  │    │ + PaperChat     │    │ + perspectives /     │
│ Collections │    │ Agents          │    │   conversations      │
└──────┬──────┘    └────────┬────────┘    └──────────┬───────────┘
       │                    │                        │
       ▼                    ▼                        ▼
 PaperDiscovery      Blueprint/Draft stores    StormStore + discovery
 + CollectionStore
```

## Repository layout

```text
ResearchPilot-phase-6/            # worktree: feature/phase-6
├── backend/
│   ├── app/
│   │   ├── agents/               # search, chat, style, writing, STORM
│   │   ├── orchestrator/         # CrewAI orchestrator + tools
│   │   ├── api/v1/endpoints/     # agents, collections, authors, …
│   │   ├── models/
│   │   ├── schemas/
│   │   └── services/             # discovery, stores, RAG, sources/
│   └── tests/
├── frontend/
│   ├── index.html                # workspace shell + studio panels
│   ├── js/app.js                 # UX state, streaming clients
│   └── css/styles.css            # shell / collapse / float layout
└── docs/
```

## Git worktrees

| Path | Branch | Focus |
|------|--------|--------|
| `ResearchPilotAI` | `main` | Main repo root |
| `ResearchPilot-agentic-search` | `feature/agentic-search` | Phase 1: search + synthesis |
| `ResearchPilot-paper-rag` | `feature/paper-rag` | Phase 2: collections + RAG + orchestrator |
| `ResearchPilot-writing-agent` | `feature/writing-agent` | Phase 3: author corpus, blueprints, guided writing |
| `ResearchPilot-storm-perspectives` | `feature/storm-perspectives` | Phase 4: STORM + perspective-guided conversations |
| `ResearchPilot-storm-complete` | `feature/storm-complete` | Phase 4 complete: integration + studio UI |
| `ResearchPilot-phase-6` | `feature/phase-6` | Phase 6: unified workspace UI/UX |
| `ResearchPilot-paper-discovery` | `feature/paper-discovery` | Broader discovery prototype |

Create the Phase 6 worktree:

```bash
cd /path/to/ResearchPilotAI/ResearchPilot-storm-complete
git worktree add ../ResearchPilot-phase-6 -b feature/phase-6 feature/storm-complete
```

## Frontend workspace layout (Phase 6)

```text
#workspaceShell
├── #leftSidebar
│   ├── Studio nav → feature-discovery | feature-writing-studio | feature-storm
│   ├── Collections visibility (.sidebar-collection-cb)
│   └── Right panel visibility (.sidebar-aside-cb)
└── #workspacePanels
    ├── #feature-storm
    ├── #feature-writing-studio
    └── #feature-discovery
        └── .paper-search-layout
            ├── .paper-search-main
            │   ├── search form
            │   ├── #collectionsSection
            │   └── #searchResultsSection
            └── #authorCorpusSidebar
                ├── collapse + icon strip
                └── author search / matches / corpus / style blueprint
```

Collapse / visibility classes: `sidebar-collapsed`, `right-sidebar-collapsed`, `right-sidebar-hidden`, `aside-user-hidden`, `collection-user-hidden`.

## Data flow — search

```text
User query
    → POST /agents/research/iterative/stream
    → IterativeResearchAgent.run_stream()
        → LLM: plan queries
        → PaperDiscoveryService: parallel source search
        → LLM: follow-up queries (optional)
        → more searches
        → skip synthesis (default)
    → SSE events → frontend renders papers in Research Studio
```

## Data flow — collection analysis

```text
User selects papers → Open collection tab
    → POST /collections (create)
    → GET /collections/{id}/metadata
    → User clicks Generate synthesis
        → POST /collections/{id}/synthesize/stream
        → PaperChatAgent.synthesize_stream()
    → User sends chat message
        → POST /collections/{id}/chat/stream
        → PaperChatAgent.chat_stream()
        → PaperRAGService builds context from abstracts
```

## Data flow — writing (style vs citations)

```text
Author corpus (right rail) → style blueprint  (voice only)
Topic search / corpus picks → referencePapers (citation set)
        ↓
Paper blueprint → draft/revise with allowed_references
```

## Data flow — orchestrator

```text
POST /orchestrator/run { workflow, query, papers? }
    → ResearchCrewOrchestrator.run()
    → build_orchestrator_tools(state)
    → CrewAI Crew.kickoff()
        → Agents invoke tools:
            search_academic_papers
            extract_paper_metadata
            synthesize_selected_papers
            chat_about_selected_papers
    → _ensure_*_state() fallback if tools not invoked
    → JSON response with papers, metadata, synthesis, crew_output
```

## Design principles

1. **Agents orchestrate; services fetch** — search APIs stay in `PaperDiscoveryService`.
2. **Streaming first** — search, synthesis, chat, STORM, and drafts support SSE.
3. **Select-then-analyze** — no automatic post-search synthesis.
4. **CrewAI wraps, does not replace** — orchestrator tools call existing agents.
5. **Local LLM default** — Ollama + small model for development.
6. **No PDF parsing** — metadata from discovery APIs and abstracts only.
7. **In-memory stores** — collections, blueprints, drafts, STORM sessions (MVP).
8. **Style ≠ citations** — author corpus teaches voice; citation set is explicit.
9. **One workspace shell** — studios share chrome; panels swap content (Phase 6).

## Phase boundaries

| Phase | Branch | Capabilities |
|-------|--------|--------------|
| 1 | `feature/agentic-search` | Multi-round search + global synthesis |
| 2 | `feature/paper-rag` | Select papers, metadata, synthesis, chat, CrewAI orchestrator |
| 3 | `feature/writing-agent` | Author corpus, style blueprint, paper outline, guided drafting |
| 4 | `feature/storm-perspectives` / `storm-complete` | STORM perspectives, conversations, outline, studio UI |
| 6 | `feature/phase-6` | Unified workspace UI/UX (no API change) |

## Technology stack

| Layer | Technology |
|-------|------------|
| API | FastAPI, Pydantic v2, uvicorn |
| Agents | Custom `BaseAgent` + LangChain LLMs |
| Orchestrator | CrewAI 1.x |
| LLM | Ollama (default), OpenAI, FakeLLM (tests) |
| Frontend | Static HTML, Tailwind CDN, vanilla JS, vis-network (mind map) |
| Tests | pytest |

## Related docs

- [PHASE_6_WORKSPACE.md](./PHASE_6_WORKSPACE.md) — Phase 6 workspace scope
- [DEVELOPER.md](./DEVELOPER.md) — setup and code review guide
- [PHASE_4_STORM.md](./PHASE_4_STORM.md) — Phase 4 STORM scope
- [PHASE_3_WRITING_AGENT.md](./PHASE_3_WRITING_AGENT.md) — Phase 3 writing baseline
- [PHASE_2_PAPER_RAG.md](./PHASE_2_PAPER_RAG.md) — Phase 2 scope
- [AGENTS.md](./AGENTS.md) — agent and orchestrator details
- [API.md](./API.md) — endpoints
- [USER_GUIDE.md](./USER_GUIDE.md) — end-user walkthrough
