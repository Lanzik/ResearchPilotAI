# Phase 4 — STORM & Perspective-Guided Conversations

**Branch:** `feature/storm-complete`  
**Worktree:** `ResearchPilot-storm-complete`  
**Base:** `feature/storm-perspectives`  
**Status:** Phase 4.1–4.3 done; this worktree completes Phase 4 — article integration (4.4) + full UI/UX (4.5)

## Summary

Phase 4 adds a **topic-centric STORM-style pipeline**: discover perspectives on a research topic, run **perspective-guided conversations** grounded in retrieved academic sources, curate an outline from that research, then draft a long-form article with citations.

This adapts Stanford STORM (*Synthesis of Topic Outlines through Retrieval and Multi-perspective Question Asking*; Shao et al., NAACL 2024) to ResearchPilot’s paper discovery stack — not a direct port of the original DSPy/internet-search codebase.

## Goals

1. **Perspective discovery** — given a topic, produce a diverse set of research perspectives (e.g. methods, theory, applications, critique, history).
2. **Perspective-guided conversations** — for each perspective, simulate multi-turn writer↔expert Q&A grounded in retrieved papers/abstracts.
3. **Research dossier** — store turns, citations, and open questions per perspective.
4. **Outline synthesis** — draft outline from topic prior, then refine using conversation evidence (STORM-style).
5. **Article generation** — section-by-section writing with inline citations from the curated pool.
6. **UI** — topic → perspectives → conversation viewer → outline → draft export.

## User flow (target)

```text
1. Enter a topic (e.g. "retrieval-augmented generation for long documents")
2. System discovers N perspectives for researching the topic
3. For each perspective:
   a. Retrieve relevant papers (reuse PaperDiscoveryService)
   b. Run perspective-guided writer↔expert conversation (SSE)
   c. Accumulate Q&A + source snippets into a dossier
4. Generate / refine hierarchical outline from dossier + draft outline
5. Draft article sections with citations (reuse WritingAgent patterns)
6. Review, revise, export Markdown
```

## Architecture (planned)

```text
┌─────────────────────────────────────────────────────────────────┐
│  Frontend — topic, perspectives, conversation panes, outline    │
└────────────────────────────┬────────────────────────────────────┘
                             │ HTTP / SSE
┌────────────────────────────▼────────────────────────────────────┐
│  FastAPI                                                        │
│  /storm/*   /perspectives/*   (+ Phase 2–3 routes)              │
└────────────────────────────┬────────────────────────────────────┘
                             │
     ┌───────────────────────┼───────────────────────┐
     ▼                       ▼                       ▼
PerspectiveAgent      ConversationSimulator    OutlineSynthesizer
(discover views)      (writer ↔ expert)        (STORM outline)
     │                       │                       │
     ▼                       ▼                       ▼
PaperDiscovery         PaperRAG / dossier      WritingAgent /
Service                store                   article polish
```

## Core STORM concepts (mapped)

| STORM idea | ResearchPilot Phase 4 |
|------------|------------------------|
| Perspective discovery | `PerspectiveAgent` — LLM + optional related-topic survey |
| Perspective-guided question asking | Writer persona conditioned on a perspective label |
| Simulated conversation | Multi-turn SSE between Writer and Expert |
| Expert grounded on sources | Expert answers only from retrieved paper abstracts/metadata |
| Outline from conversations | Draft outline → refine with dossier |
| Article writing | Section drafts + citation markers (Phase 3 writing patterns) |

## New components

| Component | Path | Role |
|-----------|------|------|
| `PerspectiveAgent` | `app/agents/perspective_agent.py` | Discover perspectives for a topic |
| `ConversationSimulator` | `app/agents/conversation_simulator.py` | Perspective-guided multi-turn Q&A |
| `OutlineSynthesizer` | `app/agents/outline_synthesizer.py` | Draft + refine STORM outline |
| `StormResearchAgent` | `app/agents/storm_research_agent.py` | End-to-end 6-phase research planner |
| `StormStore` | `app/services/storm_store.py` | In-memory perspectives, turns, outlines |
| Storm API | `app/api/v1/endpoints/storm.py` | REST + SSE endpoints |

## API endpoints (planned)

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/storm/perspectives` | Discover perspectives for a topic |
| `POST` | `/storm/conversations` | Run one perspective-guided conversation (JSON) |
| `POST` | `/storm/conversations/stream` | Run one perspective-guided conversation (SSE) |
| `POST` | `/storm/outline` | Build / refine outline from dossier |
| `POST` | `/storm/run` | Full STORM pipeline |
| `POST` | `/storm/run/stream` | Full STORM pipeline (SSE) |
| `GET` | `/storm/sessions/{id}` | Retrieve session dossier + outline |

## Data models (planned)

### Perspective

```json
{
  "id": "uuid",
  "label": "Evaluation methodology",
  "description": "How systems are measured and what baselines matter",
  "priority": 1
}
```

### ConversationTurn

```json
{
  "role": "writer",
  "perspective_id": "uuid",
  "content": "What failure modes appear under long-context retrieval?",
  "citations": []
}
```

### StormOutline

```json
{
  "id": "uuid",
  "topic": "...",
  "sections": [
    { "name": "Background", "brief": "...", "children": [] }
  ],
  "source_conversation_ids": ["..."]
}
```

## Milestones

### Phase 4.0 — Baseline ✅

- [x] Worktree `ResearchPilot-storm-perspectives` on branch `feature/storm-perspectives`
- [x] Phase 4 README + this scope doc
- [x] Ports reserved: backend `8003`, frontend `3003`
- [x] Completion worktree `ResearchPilot-storm-complete` on `feature/storm-complete` (ports `8004` / `3004`)

### Phase 4.1 — Perspective discovery

- [x] `PerspectiveAgent` + `POST /storm/perspectives`
- [x] Tests with FakeLLM

### Phase 4.2 — Perspective-guided conversations

- [x] Writer/Expert simulator grounded in retrieved papers
- [x] `POST /storm/conversations/stream` SSE
- [x] Dossier store for turns + refs

### Phase 4.3 — Outline synthesis

- [x] Draft outline + refine-with-conversations
- [x] `POST /storm/outline`

### Phase 4.3b — Full research planner

- [x] `StormResearchAgent` 6-phase pipeline (`/storm/run`, `/storm/run/stream`)
- [x] Knowledge gaps, roadmap, mind map, suggested next papers, Markdown report

### Phase 4.4 — Article generation

- [ ] Section writing with citations from dossier
- [ ] Optional polish pass
- [ ] Handoff from STORM outline/session → Writing Studio draft flow

### Phase 4.5 — Frontend & docs (complete)

- [x] STORM studio UI (baseline)
- [x] USER_GUIDE / API.md / AGENTS.md updates
- [x] End-to-end studio UX: stages, conversation viewer, dossier, outline, draft export (baseline in `storm-complete`)
- [x] Integrate Search / Writing / STORM surfaces into one coherent flow — continued in [PHASE_6_WORKSPACE.md](./PHASE_6_WORKSPACE.md)

## Dependencies on earlier phases

| Capability | Phase 4 use |
|------------|-------------|
| `PaperDiscoveryService` | Retrieve papers for expert grounding |
| `PaperRAGService` / chat patterns | Ground expert answers |
| `WritingAgent` / draft store | Section writing + revision |
| Collections / reference sets | Optional user-curated citation pools |
| CrewAI orchestrator | Optional full-pipeline workflow |

## Design principles

1. **Perspectives first** — breadth of questions before drafting.
2. **Grounded expert** — answers must cite retrieved sources; say when missing.
3. **Conversations are first-class** — inspectable turns, not a hidden prompt dump.
4. **Outline before article** — match STORM’s pre-writing emphasis.
5. **Academic sources by default** — OpenAlex / S2 / arXiv (not open web) for MVP.
6. **Streaming** — conversations and drafts use SSE.
7. **In-memory MVP** — no database required initially.

## Ports

| Worktree | Backend | Frontend |
|----------|---------|----------|
| Phase 1 (`agentic-search`) | 8000 | 3000 |
| Phase 2 (`paper-rag`) | 8001 | 3001 |
| Phase 3 (`writing-agent`) | 8002 | 3002 |
| Phase 4 (`storm-perspectives`) | 8003 | 3003 |
| Phase 4 complete (`storm-complete`) | 8004 | 3004 |
| Phase 6 (`phase-6`) | 8004 | 3006 |

## References

- Shao et al., *Assisting in Writing Wikipedia-like Articles From Scratch with Large Language Models*, NAACL 2024. https://aclanthology.org/2024.naacl-long.347/
- Stanford STORM project: https://storm-project.stanford.edu/research/storm/
- Reference implementation: https://github.com/stanford-oval/storm

## Related docs

- [PHASE_6_WORKSPACE.md](./PHASE_6_WORKSPACE.md) — unified workspace UI (Phase 6)
- [PHASE_3_WRITING_AGENT.md](./PHASE_3_WRITING_AGENT.md) — inherited writing baseline
- [ARCHITECTURE.md](./ARCHITECTURE.md) — worktrees and system layout
- [AGENTS.md](./AGENTS.md) — existing agents
- [DEVELOPER.md](./DEVELOPER.md) — setup and code review guide
