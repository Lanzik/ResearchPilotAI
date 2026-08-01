# ResearchPilot — Phase 4: STORM & Perspective-Guided Conversations

**Branch:** `feature/storm-perspectives`  
**Worktree:** `ResearchPilot-storm-perspectives`

Topic-first long-form research writing inspired by Stanford **STORM** (*Synthesis of Topic Outlines through Retrieval and Multi-perspective Question Asking*; Shao et al., NAACL 2024): discover perspectives, run perspective-guided expert conversations grounded in retrieved papers, curate an outline, then draft a cited article.

## What this phase does

| Step | Capability | Status |
|------|------------|--------|
| 1 | **Perspective discovery** — research goal analysis + diverse viewpoints (5–10) | Done |
| 2 | **Perspective-guided conversations** — writer↔expert dialogues grounded in retrieved papers | Done |
| 3 | **Information curation** — dossier with turns, gaps, roadmap, mind map, suggested retrievals | Done |
| 4 | **STORM outline** — draft outline from prior, refine with conversation evidence | Done |
| 5 | **Section writing with citations** — write the article section-by-section from the outline + refs | Planned (reuse Phase 3 WritingAgent) |
| 6 | **Polish / export** — coherence pass and Markdown export | Partial (report Markdown available) |

## Phase overview

| Phase | Branch | What it does |
|-------|--------|--------------|
| 1 | `feature/agentic-search` | Multi-round search + global post-search synthesis |
| 2 | `feature/paper-rag` | Search → select papers → metadata → synthesis → chat |
| 3 | `feature/writing-agent` | Author style + separate citations → outline → guided drafting |
| 4 | `feature/storm-perspectives` (this) | STORM pre-writing + perspective-guided research → outline → article |

Phase 4 builds on Phase 3 discovery, RAG, and drafting stores. It shifts from **author-style emulation** to **topic-centric multi-perspective research** before writing.

## Relation to Stanford STORM

[STORM](https://storm-project.stanford.edu/research/storm/) (Shao et al., 2024) focuses on the **pre-writing** stage:

1. Discover diverse **perspectives** on a topic.
2. Run **perspective-guided** simulated conversations (writer asking, expert answering from retrieved sources).
3. Curate evidence into a hierarchical **outline**.
4. Write a full-length article with citations.

ResearchPilot adapts this to the academic stack already in-repo: OpenAlex / Semantic Scholar / arXiv retrieval, in-memory stores, SSE streaming, and local Ollama by default — not a fork of [stanford-oval/storm](https://github.com/stanford-oval/storm).

## Documentation

| Doc | Audience | Contents |
|-----|----------|----------|
| [docs/PHASE_4_STORM.md](docs/PHASE_4_STORM.md) | Everyone | Phase 4 scope, architecture, milestones |
| [docs/PHASE_3_WRITING_AGENT.md](docs/PHASE_3_WRITING_AGENT.md) | Everyone | Phase 3 baseline (inherited) |
| [docs/USER_GUIDE.md](docs/USER_GUIDE.md) | End users | Current UI (Phase 3 until Phase 4 UI ships) |
| [docs/API.md](docs/API.md) | Integrators | REST/SSE endpoints |
| [docs/AGENTS.md](docs/AGENTS.md) | Developers | Agents and LLM flows |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Developers | Worktrees and system layout |
| [docs/DEVELOPER.md](docs/DEVELOPER.md) | Contributors | Setup and contribution |

## Quick start

### 1. Start Ollama

```bash
ollama pull gemma3:4b
ollama serve
```

### 2. Backend

```bash
cd backend && uv sync
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8003
```

### 3. Frontend

```bash
cd frontend && python3 -m http.server 3003
```

Open [http://localhost:3003](http://localhost:3003). API docs: [http://localhost:8003/docs](http://localhost:8003/docs).

Use port **8003/3003** so Phases 1–3 can run in parallel (8000–8002 / 3000–3002).

## Tests

```bash
cd backend
OLLAMA_MODEL="" uv run pytest -v
```

Inherited Phase 3 suite plus `tests/test_storm.py` for perspectives, conversations, outline, and full STORM runs.
