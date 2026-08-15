# ResearchPilot — Complete Presentation Guide

**Audience:** Technical / product presentation  
**Current version:** Phase 6 — Unified Workspace (`feature/phase-6`)  
**Scope:** All phases (1 → 2 → 3 → 4 → 6), architecture, concepts, agents, flows, demo plan

---

## 1. One-line pitch

**ResearchPilot** is an agentic research workspace that helps scholars **discover** academic papers, **analyze** a selected set with grounded synthesis and chat, **write** in a learned author style with controlled citations, and **plan** multi-perspective research (STORM) — powered by a local LLM by default.

---

## 2. Problem → product value

| Researcher pain | ResearchPilot response |
|-----------------|------------------------|
| Searching across many siloed sources | Multi-round agentic search over arXiv, Semantic Scholar, OpenAlex |
| Too many results, shallow summaries | **Select-then-analyze** — synthesis only on chosen papers |
| Unreliable “global” AI summaries | Collection RAG grounded in titles + abstracts |
| Style drift when drafting | Author style blueprint ≠ citation reference set |
| Thin topic planning before writing | STORM: perspectives → interviews → gaps → roadmap → mind map |

---

## 3. Product story — all phases

```mermaid
timeline
    title ResearchPilot phase evolution
    section Phase 1
        Agentic search : Multi-round query planning
                       : Parallel source retrieval
                       : Optional global synthesis
    section Phase 2
        Select-then-analyze : Collections + metadata
                            : On-demand synthesis + RAG chat
                            : CrewAI orchestrator
    section Phase 3
        Author-centric writing : Style blueprint from corpus
                               : Separate citation set
                               : Outline → draft → revise
    section Phase 4
        STORM planning : Perspectives + expert interviews
                       : Gaps, roadmap, mind map, report
    section Phase 6
        Unified workspace : One shell for three studios
                          : Collapsible rails, no API change
```

| Phase | Branch | What shipped |
|-------|--------|--------------|
| 1 | `feature/agentic-search` | Multi-round search + post-search synthesis |
| 2 | `feature/paper-rag` | Paper selection, collections, metadata, synthesis, RAG chat, CrewAI |
| 3 | `feature/writing-agent` | Author corpus, style/paper blueprints, guided draft/revise |
| 4 | `feature/storm-complete` | STORM pipeline + studio UI |
| 6 | `feature/phase-6` | Unified workspace UX (API unchanged) |

**Presentation note:** Phase 6 is a frontend shell polish. Backend agents and `/api/v1/*` contracts match Phase 4 complete.

---

## 4. Three studios (user-facing map)

```mermaid
flowchart LR
    subgraph Workspace["Unified Workspace Shell (Phase 6)"]
        L[Left nav]
        L --> R[Research Studio]
        L --> W[Writing Studio]
        L --> S[STORM Studio]
    end

    R --> R1[Search + Collections]
    R --> R2[Author corpus + Style blueprint]
    W --> W1[Citation set]
    W --> W2[Paper blueprint]
    W --> W3[Draft / Revise]
    S --> S1[Perspectives]
    S --> S2[Interviews]
    S --> S3[Gaps / Roadmap / Mind map]
```

| Studio | Job in the demo |
|--------|-----------------|
| **Research** | Discover papers; open collections; learn author style on the side |
| **Writing** | Build citation set; outline; stream section drafts with `[n]` markers |
| **STORM** | Multi-perspective research planning before committing to prose |

---

## 5. System architecture

```mermaid
flowchart TB
    UI["Frontend<br/>HTML · Tailwind CDN · Vanilla JS · vis-network"]
    API["FastAPI /api/v1<br/>agents · collections · authors · blueprints<br/>writing · storm · orchestrator · discovery"]

    UI <-->|"HTTP / SSE"| API

    API --> A1[IterativeResearchAgent]
    API --> A2[PaperChatAgent]
    API --> A3[StyleBlueprintAgent]
    API --> A4[WritingAgent]
    API --> A5[StormResearchAgent]
    API --> ORCH[ResearchCrewOrchestrator]

    A1 --> DISC[PaperDiscoveryService]
    A5 --> DISC
    DISC --> SRC1[arXiv]
    DISC --> SRC2[Semantic Scholar]
    DISC --> SRC3[OpenAlex]

    A2 --> RAG[PaperRAGService]
    A3 --> BS[BlueprintStore]
    A4 --> BS
    A4 --> DS[DraftStore]
    A2 --> CS[CollectionStore]
    A5 --> SS[StormStore]
    ORCH --> A1
    ORCH --> A2

    LLM[(LLM layer<br/>Ollama → OpenAI → FakeLLM)]
    A1 --> LLM
    A2 --> LLM
    A3 --> LLM
    A4 --> LLM
    A5 --> LLM
    ORCH --> LLM
```

### Logical layers

| Layer | Responsibility |
|-------|----------------|
| **UI** | Studio navigation, selection, streaming rendering |
| **API** | Stable REST + SSE contracts |
| **Agents** | LLM planning, synthesis, drafting, STORM |
| **Services** | Discovery, RAG context, in-memory stores |
| **Sources** | External academic APIs |
| **Orchestrator** | Programmatic multi-agent workflows (CrewAI) |

### Repository layout

```text
ResearchPilot-phase-6/
├── backend/app/
│   ├── agents/          # search, chat, style, writing, STORM
│   ├── orchestrator/    # CrewAI + tools
│   ├── api/v1/endpoints/
│   ├── models/ · schemas/
│   └── services/        # discovery, stores, RAG, sources/
├── frontend/            # workspace shell + studios
└── docs/
```

---

## 6. Core concepts glossary

### Select-then-analyze

Search finds candidates. The user **selects** a subset into a **collection**. Metadata, synthesis, and chat run only on that subset — never automatically on the full result list (Phase 2+).

### Agentic iterative search

LLM plans queries → parallel multi-source search → optional follow-up queries from titles (or abstracts if *deep search*) → dedupe/rank. Default UI search skips final synthesis (`skip_synthesis=true`).

### Simple abstract RAG

Collection synthesis/chat builds context from **title, authors, abstract** (up to ~20 papers). **No PDF parsing.**

### Style ≠ citations

```mermaid
flowchart LR
    AC[Author corpus] --> SB[Style blueprint]
    SB --> VOICE[Voice / structure only]
    SEARCH[Topic search picks] --> CITE[Citation reference set]
    CORPUS_PICK[Other corpus picks] --> CITE
    CITE --> DRAFT[Draft with 1 2 markers]
    VOICE --> DRAFT
```

| Pool | Purpose |
|------|---------|
| **Style corpus** | Learn tone, section patterns, phrasing |
| **Citation set** | Allowed `[1]`, `[2]`, … when drafting |

Creating a style blueprint does **not** fill the citation pool.

### Writing citation grounding (important)

In Writing Studio, draft/revise prompts receive **bibliographic lines** (title, authors, year) — **not** full paper text and **not** abstracts. Relevance ranking for section refs also uses **titles**. Full PDFs are never ingested.

| Feature | What the LLM sees |
|---------|-------------------|
| Writing citations | Title / authors / year |
| Style blueprint | Titles + abstracts |
| Collection synthesis / chat | Titles + abstracts |
| STORM expert answers | Retrieved titles + abstracts |

### STORM (adapted)

Inspired by Stanford STORM (*Synthesis of Topic Outlines through Retrieval and Multi-perspective Question Asking*). Not a port of the original DSPy/web-search stack — adapted to ResearchPilot’s paper discovery layer.

### CrewAI orchestrator

API path `POST /orchestrator/run` wraps existing agents as tools (`search`, `analyze`, `full`). If a small local model fails to call tools, **deterministic fallbacks** still populate papers/metadata/synthesis.

### Streaming first

Search, synthesis, chat, drafts, and STORM expose SSE so the UI updates live.

### In-memory MVP stores

Collections, blueprints, drafts, and STORM sessions live in process memory and reset on server restart.

---

## 7. Agents deep dive

### Agent landscape

```mermaid
flowchart TB
    subgraph Phase2["Phase 2"]
        IRA[IterativeResearchAgent]
        PCA[PaperChatAgent]
        RCO[ResearchCrewOrchestrator]
        RCO -->|tools| IRA
        RCO -->|tools| PCA
        RCO -->|tools| META[Metadata extractor]
    end

    subgraph Phase3["Phase 3"]
        ADS[AuthorDiscoveryService]
        SBA[StyleBlueprintAgent]
        WA[WritingAgent]
        ADS --> SBA
        SBA --> WA
    end

    subgraph Phase4["Phase 4"]
        PA[PerspectiveAgent]
        CSIM[ConversationSimulator]
        OS[OutlineSynthesizer]
        SRA[StormResearchAgent]
        SRA --> PA
        SRA --> CSIM
        SRA --> OS
    end
```

### Shared agent types

| Type | Role |
|------|------|
| `AgentContext` | `query` + `data` params + optional history |
| `AgentResult` | `agent_name`, structured `output`, `metadata` |
| `BaseAgent` | Subclasses implement `run(context) → AgentResult` |

### IterativeResearchAgent

**Role:** Turn a research question into multi-round paper discovery.

| Parameter | Typical default | Meaning |
|-----------|-----------------|---------|
| `max_rounds` | 2 | Search cycles |
| `initial_queries` | 3 | Round-1 planned queries |
| `follow_up_queries` | 2 | Follow-ups per later round |
| `max_results_per_query` | 5 | Papers per search call |
| `deep_search` | false | Use abstracts in follow-up planning |
| `skip_synthesis` | true (UI) | Defer synthesis to collections |

**SSE event types:** `status`, `planned_queries`, `search_start`, `search`, `paper`, `follow_up_queries`, optional `synthesis_chunk`, final `result`.

**LLM cost (typical UI search):** plan + follow-up ≈ **2 LLM calls**; searches are non-LLM.

### PaperChatAgent

- No external search — fixed paper set only  
- Grounded replies; admits missing evidence  
- `synthesize_stream`: themes → methods/findings → gaps  
- `chat_stream`: abstract RAG + short history  

### StyleBlueprintAgent + WritingAgent

```mermaid
sequenceDiagram
    participant U as User
    participant API as FastAPI
    participant SBA as StyleBlueprintAgent
    participant WA as WritingAgent

    U->>API: Author papers → create style blueprint
    API->>SBA: Analyze titles + abstracts
    SBA-->>API: tone, patterns, phrases
    U->>API: Topic + claims + citation set → paper blueprint
    API->>WA: Outline sections
    WA-->>API: PaperBlueprint
    U->>API: Draft section (SSE)
    API->>WA: Rank refs by title → prompt with [n] list
    WA-->>U: Streamed section text
```

| Writing mode | Behavior |
|--------------|----------|
| Outline | Topic + style → section briefs |
| Draft | Stream one section; cite only allowed refs |
| Revise | Apply feedback; keep valid `[n]` markers |

### StormResearchAgent — six phases

```mermaid
flowchart TD
    T[Topic] --> G[1. Research goal]
    G --> P[2. Perspectives + personas]
    P --> I[3. Writer↔expert interviews]
    I --> K[4. Knowledge gap analysis]
    K --> R[5. Research roadmap]
    R --> M[6. Mind map + next papers + Markdown report]
```

**Hard rules in prompts/heuristics:** never invent citations; separate facts from hypotheses; state confidence; prefer “what to retrieve next” over hallucinated answers.

---

## 8. End-to-end data flows

### 8.1 Research search

```mermaid
sequenceDiagram
    participant U as User
    participant FE as Frontend
    participant API as Agents API
    participant IRA as IterativeResearchAgent
    participant PD as PaperDiscoveryService

    U->>FE: Research question
    FE->>API: POST .../iterative/stream
    API->>IRA: run_stream(skip_synthesis)
    IRA->>IRA: Plan queries (LLM)
    loop Each query
        IRA->>PD: search(query)
        PD-->>IRA: Papers from 3 sources
        IRA-->>FE: SSE paper / search events
    end
    IRA->>IRA: Follow-up queries (LLM)
    IRA-->>FE: SSE result
```

### 8.2 Collection analyze + chat

```mermaid
flowchart LR
    SEL[Selected papers] --> COL[POST /collections]
    COL --> MD[GET metadata]
    MD --> SYN[synthesize/stream]
    MD --> CHAT[chat/stream]
    SYN --> PCA[PaperChatAgent]
    CHAT --> PCA
    PCA --> ABS[Abstract context]
```

### 8.3 Writing handoff

```mermaid
flowchart TB
    RS[Research Studio] -->|Add selected search papers| CITE[Citation set]
    RAIL[Author rail corpus] -->|Add selected corpus papers| CITE
    RAIL -->|Style blueprint| STYLE[Voice only]
    CITE --> PB[Paper blueprint]
    STYLE --> PB
    PB --> DR[Draft / Revise SSE]
```

### 8.4 Orchestrator

```mermaid
flowchart TB
    REQ["POST /orchestrator/run<br/>workflow: search | analyze | full"] --> CREW[CrewAI kickoff]
    CREW --> T1[search_academic_papers]
    CREW --> T2[extract_paper_metadata]
    CREW --> T3[synthesize_selected_papers]
    CREW --> T4[chat_about_selected_papers]
    CREW --> FB[_ensure_*_state fallbacks]
    FB --> OUT[JSON: papers, metadata, synthesis, crew_output]
```

### 8.5 STORM run

```mermaid
sequenceDiagram
    participant U as User
    participant FE as STORM Studio
    participant API as /storm/*
    participant SRA as StormResearchAgent
    participant PD as Discovery

    U->>FE: Topic + params
    FE->>API: POST /storm/run/stream
    API->>SRA: Full pipeline
    SRA->>SRA: Goal + perspectives
    loop Per perspective
        SRA->>PD: Retrieve papers
        SRA->>SRA: Writer↔expert turns
    end
    SRA->>SRA: Gaps + roadmap + mind map + report
    SRA-->>FE: SSE progress + dossier
```

---

## 9. Paper discovery

```mermaid
flowchart LR
    Q[Query] --> PDS[PaperDiscoveryService]
    PDS --> A[arXiv]
    PDS --> S[Semantic Scholar]
    PDS --> O[OpenAlex]
    A --> M[Merge]
    S --> M
    O --> M
    M --> D[Dedupe by normalized title]
    D --> R[Rank + cap]
    R --> P[Paper list]
```

Agents orchestrate; **services fetch**. Discovery APIs stay out of agent classes.

---

## 10. Frontend workspace (Phase 6)

```mermaid
flowchart TB
    subgraph Shell["#workspaceShell"]
        LEFT["#leftSidebar<br/>Studios · visibility toggles"]
        MAIN["#workspacePanels"]
        RIGHT["#authorCorpusSidebar<br/>Research only"]
    end

    LEFT --> MAIN
    MAIN --> STORM["#feature-storm"]
    MAIN --> WRITE["#feature-writing-studio"]
    MAIN --> DISC["#feature-discovery"]
    DISC --> SEARCH[Search + Collections + Results]
    DISC --> RIGHT
```

| CSS class | Effect |
|-----------|--------|
| `sidebar-collapsed` | Left rail icons-only |
| `right-sidebar-collapsed` | Right rail icons-only |
| `right-sidebar-hidden` | Right rail fully hidden |
| `aside-user-hidden` / `collection-user-hidden` | Per-section hide |

Collapse prefs persist in `localStorage`. Empty “add papers” actions navigate to Research to pick first.

**Ports (this worktree):** backend `8004`, frontend `3006`.

---

## 11. Design principles

```mermaid
mindmap
  root((ResearchPilot<br/>design principles))
    Agents orchestrate
      Services fetch data
    Streaming first
      SSE for long work
    Select then analyze
      No auto post-search synthesis
    CrewAI wraps
      Does not replace agents
    Local LLM default
      Ollama small models
    No PDF parsing
      Metadata + abstracts
    In-memory MVP
      Stores reset on restart
    Style ≠ citations
      Two explicit pools
    One workspace shell
      Phase 6 panels swap
```

---

## 12. Technology stack

| Layer | Technology |
|-------|------------|
| API | FastAPI, Pydantic v2, uvicorn |
| Agents | Custom `BaseAgent` + LangChain LLMs |
| Orchestrator | CrewAI 1.x |
| LLM | Ollama (default), OpenAI, FakeLLM (tests) |
| Frontend | Static HTML, Tailwind CDN, Vanilla JS, vis-network |
| Tests | pytest |

```mermaid
flowchart LR
    REQ[Agent needs LLM] --> O{Ollama available?}
    O -->|yes| OL[ChatOllama / gemma3n:e4b]
    O -->|no| K{OPENAI_API_KEY?}
    K -->|yes| OA[ChatOpenAI]
    K -->|no| F[FakeLLM]
```

---

## 13. API map (presentation overview)

Base: `http://localhost:8004/api/v1` · Interactive: `/docs`

```mermaid
flowchart TB
    API["/api/v1"]
    API --> AG[agents]
    API --> COL[collections]
    API --> AUTH[authors]
    API --> BP[blueprints]
    API --> WR[writing]
    API --> ST[storm]
    API --> OR[orchestrator]
    API --> DI[discovery]
```

| Group | Highlights |
|-------|------------|
| **agents** | LLM status; iterative research JSON + stream |
| **collections** | Create/get; metadata; synthesize/chat (+ stream) |
| **authors / blueprints / writing** | Author search; style + paper blueprints; draft/revise stream |
| **storm** | Perspectives, conversations, outline, run/stream, sessions |
| **orchestrator** | `search` / `analyze` / `full` workflows |
| **discovery** | Source list / low-level search |

Full schemas: [`API.md`](./API.md).

---

## 14. LLM call summary (talking points)

| Workflow | Typical LLM usage |
|----------|-------------------|
| UI search (`skip_synthesis`) | ~2 calls (plan + follow-ups) |
| Collection synthesis | 1 streamed call |
| Collection chat | 1 streamed call per message |
| Style blueprint | 1 call (heuristic fallback) |
| Paper outline | 1 call (heuristic fallback) |
| Section draft / revise | 1 streamed call each |
| STORM full run | Many (goal, perspectives, Q&A turns, gaps, outline, …) |
| Orchestrator analyze | Crew reasoning + synthesis (+ optional chat) |

---

## 15. Suggested demo script (12–15 min)

```mermaid
gantt
    title Demo timeline
    dateFormat mm
    axisFormat %M min
    section Hook
    Pitch + three studios           :a1, 00, 1m
    section Research
    Live search + select papers     :a2, 01, 3m
    Collection synthesis + chat     :a3, 04, 2m
    section Style
    Author corpus → style blueprint :a4, 06, 2m
    section Writing
    Citation set → draft section    :a5, 08, 3m
    section STORM
    Perspectives / gaps / mind map  :a6, 11, 3m
    section Close
    Principles + Q&A                :a7, 14, 1m
```

| Minute | Action | Message |
|--------|--------|---------|
| 0–1 | Show shell + studios | One product, three modes |
| 1–4 | Research search stream | Agent plans queries; multi-source fetch |
| 4–6 | Collection synth + chat | Select-then-analyze; abstract RAG |
| 6–8 | Author → style blueprint | Style is voice, not citations |
| 8–11 | Writing draft with `[n]` | Controlled bibliographic citation pool |
| 11–14 | STORM run highlights | Multi-perspective planning dossier |
| 14–15 | Principles slide | Agents / services / stream / local LLM |

---

## 16. Honest limitations

- **In-memory stores** — no durable DB in MVP  
- **No PDF / full-text ingestion**  
- **Writing citations** use title/author/year, not abstract or body  
- Quality depends on the local model; **heuristic fallbacks** keep tests/offline paths stable  
- Phase 6 adds **no new API** — UX unification only  

---

## 17. Closing slide

**ResearchPilot** is an end-to-end agentic research loop:

1. **Discover** — iterative multi-source search  
2. **Analyze** — grounded synthesis & chat on a chosen set  
3. **Write** — author voice + separate citation control  
4. **Plan** — STORM multi-perspective research dossier  
5. **Present** — one unified workspace (Phase 6)

```mermaid
flowchart LR
    D[Discover] --> A[Analyze]
    A --> W[Write]
    D --> P[Plan STORM]
    P --> W
    D & A & W & P --> U[Unified Workspace]
```

---

## 18. Quick start (backup slide)

```bash
# Local model
ollama pull gemma3n:e4b && ollama serve

# Backend
cd backend && uv sync
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8004

# Frontend
cd frontend && python3 -m http.server 3006
```

- UI: http://localhost:3006  
- API docs: http://localhost:8004/docs  

Tests without a live LLM:

```bash
cd backend && OLLAMA_MODEL="" uv run pytest -v
```

---

## 19. Related docs

| Doc | Use when |
|-----|----------|
| [`ARCHITECTURE.md`](./ARCHITECTURE.md) | System layout & worktrees |
| [`AGENTS.md`](./AGENTS.md) | Agent internals & LLM budgets |
| [`USER_GUIDE.md`](./USER_GUIDE.md) | End-user walkthrough |
| [`PHASE_6_WORKSPACE.md`](./PHASE_6_WORKSPACE.md) | Phase 6 UX scope |
| [`PHASE_4_STORM.md`](./PHASE_4_STORM.md) | STORM design |
| [`PHASE_3_WRITING_AGENT.md`](./PHASE_3_WRITING_AGENT.md) | Writing design |
| [`PHASE_2_PAPER_RAG.md`](./PHASE_2_PAPER_RAG.md) | Collections & RAG |
| [`API.md`](./API.md) | Endpoint schemas |
| [`DEVELOPER.md`](./DEVELOPER.md) | Setup & review checklist |
| [`PRESENTATION_FA.md`](./PRESENTATION_FA.md) | Persian presentation twin |

---

## 20. Slide checklist (printable)

- [ ] Pitch + problem/value table  
- [ ] Phase timeline (Mermaid)  
- [ ] Three studios  
- [ ] System architecture diagram  
- [ ] Style ≠ citations + writing citation caveat  
- [ ] Agent landscape  
- [ ] Search / collection / writing / STORM flows  
- [ ] Design principles mind map  
- [ ] Stack + LLM priority  
- [ ] Live demo  
- [ ] Limitations + closing loop diagram  
