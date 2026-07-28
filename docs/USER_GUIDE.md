# User Guide — Paper RAG (Phase 2)

ResearchPilot helps you explore academic literature with a local LLM agent. Search for papers, select the ones you care about, then analyze them in collection tabs — metadata, synthesis, and chat.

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
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8001
```

### 3. Open the UI

```bash
cd frontend
python3 -m http.server 3001
```

Open [http://localhost:3001](http://localhost:3001).

API docs: [http://localhost:8001/docs](http://localhost:8001/docs)

## Workflow overview

```text
Search  →  Select papers  →  Open collection tab  →  Metadata / Synthesis / Chat
```

Phase 2 does **not** write a synthesis after search. You choose which papers to analyze.

## Step 1 — Search

### Ask a question

Type a research question, for example:

- *How do retrieval-augmented LLMs reduce hallucination?*
- *Survey of few-shot learning methods in LLMs*

Click **Run Agent** or press Enter.

### Search settings

| Control | What it does |
|---------|----------------|
| **Results / query** | Max papers returned per individual search query |
| **Rounds** | How many search cycles the agent may run |
| **Follow-ups** | New queries generated in each round after round 1 |
| **Deep search** | Uses paper **abstracts** when planning follow-up queries (slower, often better) |
| **Sources** | arXiv, Semantic Scholar, OpenAlex |

### What you see while streaming

1. Status messages (planning, follow-ups, found N papers)
2. Planned queries (round 1)
3. Search log (each query and paper count)
4. Follow-up queries (rounds 2+)
5. Paper cards as they are discovered

There is **no** automatic synthesis after search in Phase 2.

## Step 2 — Select papers

Results are paginated — **5 papers per page**.

- Check papers on any page; selections persist when you change pages.
- Use **Select all** to select every paper in the result set.
- A **sticky bar at the bottom** appears when at least one paper is selected, showing the count and **Open collection tab**.

## Step 3 — Open a collection tab

Click **Open collection tab** (bottom bar or inline button above the paper list).

A new tab opens in the **Paper collections** section (between search progress and the paper list):

1. **Metadata** — extracted automatically (title, authors, year, citations)
2. **Synthesis** — click **Generate synthesis** when you want a summary (optional focus field)
3. **Chat** — ask questions about the selected papers

You can open **multiple tabs** for different paper sets. Close a tab with the **×** button.

## Rounds and follow-ups

These control **how deeply** the agent searches, not synthesis length.

### Round 1

The LLM turns your question into several short academic search queries (default: 3). Each query runs against selected sources.

### Round 2+

For each extra round:

1. The agent reviews papers found so far.
2. It generates up to **Follow-ups** new search queries.
3. It runs those queries and adds more papers.

### Deep search

| Deep search | Follow-up planning uses |
|-------------|-------------------------|
| Off | Paper **titles** only (fast) |
| On | **Titles + abstracts** (slower, more context-aware) |

Deep search affects follow-up query planning only. It does not change collection synthesis or chat.

## Collection synthesis

Unlike Phase 1, synthesis is **on demand**:

1. Open a collection tab.
2. Optionally enter a focus (e.g. *methods*, *limitations*, *comparisons*).
3. Click **Generate synthesis**.

The LLM writes a concise multi-paragraph summary covering themes, methods/findings, and gaps — using **only** the selected papers.

## Collection chat (RAG)

In the chat panel, ask questions such as:

- *What methods do these papers share?*
- *Which paper has the strongest empirical results?*
- *What gaps remain in this literature?*

Answers are grounded in the selected paper abstracts. The agent cites paper titles when possible and says when information is not in the papers.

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

**Search (streaming, no synthesis):**

```bash
curl -N -X POST http://localhost:8001/api/v1/agents/research/iterative/stream \
  -H "Content-Type: application/json" \
  -d '{
    "query": "retrieval augmented generation",
    "skip_synthesis": true,
    "max_rounds": 2,
    "sources": ["arxiv", "openalex"]
  }'
```

**Create collection and chat:**

```bash
# Create
curl -X POST http://localhost:8001/api/v1/collections \
  -H "Content-Type: application/json" \
  -d '{"papers": [...]}'

# Chat
curl -N -X POST http://localhost:8001/api/v1/collections/{id}/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"message": "What methods are used?"}'
```

**CrewAI orchestrator:**

```bash
curl -X POST http://localhost:8001/api/v1/orchestrator/run \
  -H "Content-Type: application/json" \
  -d '{
    "workflow": "analyze",
    "query": "methods in selected papers",
    "papers": [...],
    "focus": "methods"
  }'
```

## Troubleshooting

| Problem | Likely cause |
|---------|----------------|
| "No LLM — set OLLAMA_MODEL" | Ollama not running or model not pulled |
| "Backend offline" | API not running on port 8001 |
| Few or no papers | Narrow query, source API limits, or network errors |
| Selection bar not visible | Wait for search to finish; hard-refresh the page |
| No synthesis after search | Expected in Phase 2 — open a collection tab and click Generate synthesis |
| Chat answers seem generic | Selected papers may lack relevant abstracts; try fewer, more focused papers |

## Related docs

- [PHASE_2_PAPER_RAG.md](./PHASE_2_PAPER_RAG.md) — scope and architecture
- [AGENTS.md](./AGENTS.md) — how agents work internally
- [API.md](./API.md) — endpoint reference
