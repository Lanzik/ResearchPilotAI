# User Guide — Unified Workspace (Phase 6)

ResearchPilot helps you explore academic literature, learn an author’s writing style, and plan multi-perspective research with a local LLM. Phase 6 keeps the same capabilities as Phase 4 complete, but presents them in **one workspace shell**: Research Studio, Writing Studio, and STORM Studio share the left nav; author tools float beside search.

**Ports for this worktree:** backend `8004`, frontend `3006` (recommended). The API is unchanged from Phase 4 complete.

## Quick start

### 1. Start Ollama

```bash
ollama pull gemma3n:e4b
ollama serve
```

### 2. Start the backend

```bash
cd backend
uv sync
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8004
```

### 3. Open the UI

```bash
cd frontend
python3 -m http.server 3006
```

Open [http://localhost:3006](http://localhost:3006).

API docs: [http://localhost:8004/docs](http://localhost:8004/docs)

## Workspace overview

```text
Left sidebar
  ├── Research Studio   → search + collections + author / style rail
  ├── Writing Studio    → citation set + outline + draft / revise
  └── STORM Studio      → perspectives, interviews, gaps, roadmap

Collapse chevrons shrink left or right rails to icons.
Checkboxes under Collections / Right panel show or hide blocks.
```

Tips:

- Use **All / None** next to each checkbox group for bulk visibility.
- Collapse preferences are remembered in the browser (`localStorage`).
- Author Corpus **Reset** clears author search, loaded papers, and style blueprint UI — it does **not** clear topic search results or your citation reference set.

## Research Studio

1. Enter a research question and run the agent.
2. Select papers (selections persist across pages).
3. Open a **collection** for metadata, on-demand synthesis, and RAG chat (Collections sit above the results list).
4. Use the **right rail** to search an author, load a corpus, and create a **style blueprint** without leaving search.

Style learning and topic search stay independent: loading an author does not wipe search hits.

## Writing Studio (Phase 3)

```text
Topic search (many authors)
        +
Author corpus → Style blueprint (voice/structure only)
        +
Citation reference set (search and/or other authors)
        ↓
Paper blueprint (outline) → Stream draft / revise sections
```

| Pool | Purpose |
|------|---------|
| **Style corpus** | Papers by author X used only to learn tone, sections, phrasing |
| **Citation reference set** | Papers used as `[1]`, `[2]`, … when drafting |

### Build a citation reference set

In **Writing Studio → Citation reference set**:

- **Add selected search papers** — from Research Studio selection. If nothing is selected, you are taken to the search results to pick papers.
- **Add selected corpus papers** — from the author corpus. If nothing is selected, you are taken to the author tools rail.
- Remove individual papers or **Clear** the set.

Deduplication is by `paper_id`.

### Outline and draft

1. Enter topic, optional venue, and claims (one per line) → **Create Paper Blueprint**.
2. Choose a section → **Stream Draft**.
3. Enter revision feedback → **Revise Draft**.

Draft/revise always sends the current citation set to the API. If markers look “undefined”, add papers to the citation set and draft again.

## STORM Studio (Phase 4)

```text
Topic
  → Research goal (domain, assumptions, ambiguous terms)
  → 5–10 perspectives with expert personas
  → Writer↔expert interviews grounded in retrieved papers
  → Knowledge gaps + research roadmap + mind map
  → Suggested next paper retrievals (no invented citations)
```

1. Open **STORM Studio**.
2. Enter a research topic (not a request for an immediate final answer).
3. Choose perspective count, interview turns, and papers per perspective.
4. Click **Run full STORM** (or **Perspectives only** for a lighter first pass).
5. Review goal, perspectives, discussions, gaps, roadmap, mind map, and suggested next papers.

Expert answers cite retrieved titles/abstracts only. When evidence is missing, the report lists what to retrieve next.

## Collections (Phase 2)

```text
Search  →  Select papers  →  Open collection tab  →  Metadata / Synthesis / Chat
```

Results are paginated (5 per page). Collection synthesis is on demand — not automatic after search. Sidebar checkboxes can hide the whole Collections panel or only Metadata / Synthesis / Chat blocks.

## Search settings

| Control | What it does |
|---------|----------------|
| **Results / query** | Max papers per individual search query |
| **Rounds** | How many search cycles the agent may run |
| **Follow-ups** | New queries in each round after round 1 |
| **Deep search** | Uses abstracts when planning follow-ups (slower, often better) |
| **Sources** | arXiv, Semantic Scholar, OpenAlex |

## Configuration (environment)

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_MODEL` | `gemma3n:e4b` | Ollama model for agents |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server URL |
| `OPENAI_API_KEY` | — | Used if Ollama is disabled |
| `OPENAI_MODEL` | `gpt-4o-mini` | OpenAI model when using API key |

Set `OLLAMA_MODEL=""` to disable Ollama and use OpenAI (or FakeLLM in tests).

## API usage (without UI)

See [API.md](./API.md) for full endpoint documentation.

**Author search:**

```bash
curl "http://localhost:8004/api/v1/authors/search?q=Yann%20LeCun&max_results=5"
```

**Stream a section draft:**

```bash
curl -N -X POST http://localhost:8004/api/v1/writing/draft/stream \
  -H "Content-Type: application/json" \
  -d '{
    "paper_blueprint_id": "<uuid>",
    "section_name": "Introduction",
    "reference_papers": [
      {"paper_id": "openalex:W1", "title": "Example", "authors": ["A"], "year": 2024}
    ]
  }'
```

## Troubleshooting

| Problem | Likely cause |
|---------|----------------|
| "No LLM — set OLLAMA_MODEL" | Ollama not running or model not pulled |
| "Backend offline" | API not running on port **8004** |
| Right author rail missing | All Right panel checkboxes unchecked — turn one back on |
| Add search/corpus papers jumps away | Nothing selected — UI routes you to pick papers first |
| Topic search wiped after author load | Should not happen; hard-refresh if you still see old behavior |
| Draft has `[1]`/`[2]` but empty references panel | Citation set empty when drafting — add papers, then stream again |
| Style author’s papers appear as citations | Only if you explicitly added them to the citation set |
| Few or no papers | Narrow query, source API limits, or network errors |

## Related docs

- [PHASE_6_WORKSPACE.md](./PHASE_6_WORKSPACE.md) — Phase 6 scope and UX map
- [DEVELOPER.md](./DEVELOPER.md) — setup and code review guide
- [PHASE_4_STORM.md](./PHASE_4_STORM.md) — STORM design
- [PHASE_3_WRITING_AGENT.md](./PHASE_3_WRITING_AGENT.md) — writing milestones
- [PHASE_2_PAPER_RAG.md](./PHASE_2_PAPER_RAG.md) — collections / RAG baseline
- [AGENTS.md](./AGENTS.md) — how agents work internally
- [API.md](./API.md) — endpoint reference
