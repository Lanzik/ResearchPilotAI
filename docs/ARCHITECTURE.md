# Architecture

## System diagram (Phase 2)

```text
┌──────────────────────────────────────────────────────────────────┐
│  Frontend (static HTML + app.js)                                 │
│  Search form → streaming results → paginated papers → selection  │
│  → collection tabs (metadata / synthesis / chat)                 │
└────────────────────────────┬─────────────────────────────────────┘
                             │ HTTP / SSE
┌────────────────────────────▼─────────────────────────────────────┐
│  FastAPI (`app/main.py`)                                         │
│  `/api/v1/agents/*`  `/api/v1/collections/*`                     │
│  `/api/v1/orchestrator/*`  `/api/v1/discovery/*`                │
└────────────────────────────┬─────────────────────────────────────┘
                             │
     ┌───────────────────────┼───────────────────────┐
     ▼                       ▼                       ▼
┌─────────────┐    ┌─────────────────┐    ┌──────────────────────┐
│ Iterative   │    │ PaperChatAgent  │    │ ResearchCrew         │
│ Research    │    │ (synthesis +    │    │ Orchestrator         │
│ Agent       │    │  RAG chat)      │    │ (CrewAI)             │
└──────┬──────┘    └────────┬────────┘    └──────────┬───────────┘
       │                    │                        │
       ▼                    ▼                        ▼
┌─────────────┐    ┌─────────────────┐    ┌──────────────────────┐
│ Paper       │    │ PaperRAGService │    │ Orchestrator tools   │
│ Discovery   │    │ MetadataExtract │    │ (wrap agents above)  │
│ Service     │    │ CollectionStore │    └──────────────────────┘
└──────┬──────┘    └─────────────────┘
       │
       ├──────────── arXiv ────────────┐
       ├──────── Semantic Scholar ─────┤
       └──────── OpenAlex ─────────────┘
```

## Repository layout

```text
ResearchPilot-paper-rag/          # worktree: feature/paper-rag
├── backend/
│   ├── app/
│   │   ├── agents/               # IterativeResearchAgent, PaperChatAgent, LLM
│   │   ├── orchestrator/         # CrewAI orchestrator + tools
│   │   ├── api/v1/endpoints/     # agents, collections, orchestrator, discovery
│   │   ├── models/               # Paper, PaperCollection
│   │   ├── schemas/              # Pydantic request/response models
│   │   └── services/
│   │       ├── paper_discovery.py
│   │       ├── collection_store.py
│   │       ├── metadata_extractor.py
│   │       ├── paper_rag.py
│   │       └── sources/          # arXiv, S2, OpenAlex
│   └── tests/
├── frontend/
│   ├── index.html
│   ├── js/app.js
│   └── css/styles.css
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
| `ResearchPilot-storm-complete` | `feature/storm-complete` | Phase 4 complete: integration + UI/UX |
| `ResearchPilot-paper-discovery` | `feature/paper-discovery` | Broader discovery prototype |

Create the storm-complete worktree:

```bash
cd /path/to/ResearchPilotAI/ResearchPilot-storm-perspectives
git worktree add ../ResearchPilot-storm-complete -b feature/storm-complete feature/storm-perspectives
```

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
    → SSE events → frontend renders papers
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
2. **Streaming first** — search, synthesis, and chat support SSE.
3. **Select-then-analyze** — no automatic post-search synthesis in Phase 2.
4. **CrewAI wraps, does not replace** — orchestrator tools call existing agents.
5. **Local LLM default** — Ollama + small model for development.
6. **No PDF parsing** — metadata from discovery APIs and abstracts only.
7. **In-memory collections** — no database required for MVP.

## Phase boundaries

| Phase | Branch | Capabilities |
|-------|--------|--------------|
| 1 | `feature/agentic-search` | Multi-round search + global synthesis |
| 2 | `feature/paper-rag` | Select papers, metadata, synthesis, chat, CrewAI orchestrator |
| 3 | `feature/writing-agent` | Author corpus, style blueprint, paper outline, guided drafting |
| 4 | `feature/storm-perspectives` | STORM perspectives, guided conversations, outline, article |

## Technology stack

| Layer | Technology |
|-------|------------|
| API | FastAPI, Pydantic v2, uvicorn |
| Agents | Custom `BaseAgent` + LangChain LLMs |
| Orchestrator | CrewAI 1.x |
| LLM | Ollama (default), OpenAI, FakeLLM (tests) |
| Frontend | Static HTML, Tailwind CDN, vanilla JS |
| Tests | pytest |

## Related docs

- [PHASE_4_STORM.md](./PHASE_4_STORM.md) — Phase 4 STORM scope
- [PHASE_3_WRITING_AGENT.md](./PHASE_3_WRITING_AGENT.md) — Phase 3 writing baseline
- [PHASE_2_PAPER_RAG.md](./PHASE_2_PAPER_RAG.md) — Phase 2 scope
- [AGENTS.md](./AGENTS.md) — agent and orchestrator details
- [API.md](./API.md) — endpoints
- [DEVELOPER.md](./DEVELOPER.md) — contributor guide
