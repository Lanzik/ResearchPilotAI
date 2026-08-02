# User Guide — STORM Perspectives (Phase 4)

ResearchPilot helps you explore academic literature and plan research with a local LLM. Phase 4 adds a **STORM Research Studio**: clarify the research goal, discover multiple perspectives, run grounded expert interviews, surface knowledge gaps, and produce a prioritized roadmap — without jumping to a final answer.

**Ports for this worktree (Phase 4 complete):** backend `8004`, frontend `3004`. Phase 3 Writing Studio remains available in the same UI.

## Quick start

### 1. Start Ollama

```bash
ollama pull gemma3:4b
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
python3 -m http.server 3004
```

Open [http://localhost:3004](http://localhost:3004).

API docs: [http://localhost:8004/docs](http://localhost:8004/docs)

## STORM workflow

```text
Topic
  → Research goal (domain, assumptions, ambiguous terms)
  → 5–10 perspectives with expert personas
  → Writer↔expert interviews grounded in retrieved papers
  → Knowledge gaps + research roadmap + mind map
  → Suggested next paper retrievals (no invented citations)
  → Optional STORM outline for later drafting
```

1. Open **STORM Studio** in the sidebar.
2. Enter a research topic (not a request for an immediate final answer).
3. Choose perspective count, interview turns, and papers per perspective.
4. Click **Run STORM** (or **Perspectives only** for a lighter first pass).
5. Review the report sections: goal, perspectives, discussions, gaps, roadmap, mind map, suggested next papers.

Expert answers cite retrieved titles/abstracts only. When evidence is missing, the report lists what should be retrieved next.

## Writing Studio (Phase 3)

The author-style writing workflow is unchanged: author corpus → style blueprint → paper outline → section draft/revise with a separate citation pool. Use it after STORM when you are ready to draft.

## Workflow overview (Phase 3)

```text
Topic search (many authors)
        +
Author corpus → Style blueprint (voice/structure only)
        +
Citation reference set (search and/or other authors)
        ↓
Paper blueprint (outline) → Stream draft / revise sections
```

Two pools stay separate:

| Pool | Purpose |
|------|---------|
| **Style corpus** | Papers by author X used only to learn tone, sections, phrasing |
| **Citation reference set** | Papers from search and/or authors Y/Z/M used as `[1]`, `[2]`, … when drafting |

Loading an author corpus does **not** replace your topic search results.

---

## Phase 3 — Writing Studio

### 1. Topic search (optional but recommended for citations)

1. Ask a research question and run the agent (same Phase 2 search UX).
2. Select papers from the multi-author results.
3. Keep that selection — you will add it to the citation set later.

### 2. Author search and style blueprint

1. In **Author search and corpus**, type a name (e.g. *Yann LeCun*) and click **Search Authors**.
2. Pick the matching author → **Load corpus**.
3. Check papers for style learning (default: top 8).
4. Click **Create Blueprint**.

The blueprint shows tone, section patterns, contribution framing, and sample phrases. It does **not** auto-fill the citation reference set.

### 3. Build a citation reference set

In **Writing studio → Citation reference set**:

- **Add selected search papers** — from the topic search selection (any authors).
- **Add selected corpus papers** — from the current author corpus (or load several authors over time and add each batch).
- Remove individual papers or **Clear** the set.

Deduplication is by `paper_id`.

### 4. Create a paper blueprint

1. Enter topic, optional venue, and claims (one per line).
2. Click **Create Paper Blueprint**.

You get a section outline aligned with the style blueprint, with the citation set attached for drafting.

### 5. Draft and revise

1. Choose a section → **Stream Draft**.
2. The editor fills with streamed text; the panel lists **References for this section** (`[1]`, `[2]`, …), marking which were cited.
3. Enter revision feedback → **Revise Draft**.

If you see citation markers but “undefined” references, add papers to the citation set and draft again. Draft/revise always sends the current citation set to the API.

---

## Phase 2 — Collections (still available)

You can still open **collection tabs** from search selections for metadata, on-demand synthesis, and RAG chat.

```text
Search  →  Select papers  →  Open collection tab  →  Metadata / Synthesis / Chat
```

Results are paginated (5 per page). Selections persist across pages. Collection synthesis is on demand — not automatic after search.

### Collection chat (RAG)

Ask questions grounded in selected abstracts (e.g. *What methods do these papers share?*). Answers cite titles when possible.

---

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
| `OLLAMA_MODEL` | `gemma3:4b` | Ollama model for agents |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server URL |
| `OPENAI_API_KEY` | — | Used if Ollama is disabled |
| `OPENAI_MODEL` | `gpt-4o-mini` | OpenAI model when using API key |

Set `OLLAMA_MODEL=""` to disable Ollama and use OpenAI (or FakeLLM in tests).

## API usage (without UI)

See [API.md](./API.md) for full endpoint documentation.

**Author search:**

```bash
curl "http://localhost:8002/api/v1/authors/search?q=Yann%20LeCun&max_results=5"
```

**Stream a section draft:**

```bash
curl -N -X POST http://localhost:8002/api/v1/writing/draft/stream \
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
| "Backend offline" | API not running on port **8002** |
| Topic search wiped after author load | Fixed in current UI — hard-refresh if you still see old behavior |
| Draft has `[1]`/`[2]` but empty references panel | Citation set empty when drafting — add papers, then stream again |
| Style author’s papers appear as citations | Only if you explicitly added them to the citation set |
| Few or no papers | Narrow query, source API limits, or network errors |

## Related docs

- [PHASE_3_WRITING_AGENT.md](./PHASE_3_WRITING_AGENT.md) — Phase 3 scope and milestones
- [PHASE_2_PAPER_RAG.md](./PHASE_2_PAPER_RAG.md) — collections / RAG baseline
- [AGENTS.md](./AGENTS.md) — how agents work internally
- [API.md](./API.md) — endpoint reference
