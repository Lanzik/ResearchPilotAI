# User Guide — Agentic Search

ResearchPilot helps you explore academic literature with a local LLM agent. You ask a research question in natural language; the agent plans search queries, searches paper databases, refines with follow-up searches, and writes a synthesis.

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
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 3. Open the UI

```bash
cd frontend
python3 -m http.server 3000
```

Open [http://localhost:3000](http://localhost:3000).

API docs: [http://localhost:8000/docs](http://localhost:8000/docs)

## Using the UI

### Ask a question

Type a research question, for example:

- *How do retrieval-augmented LLMs reduce hallucination?*
- *Survey of few-shot learning methods in LLMs*

Click **Run Agent** or press Enter.

### Search settings

| Control | What it does |
|---------|----------------|
| **Results / query** | Max papers returned per individual search query |
| **Rounds** | How many search cycles the agent may run (see below) |
| **Follow-ups** | How many new queries the agent generates in each round after round 1 |
| **Deep search** | Uses paper **abstracts** when planning follow-up queries (slower, often better refinement) |
| **Sources** | Which databases to search: arXiv, Semantic Scholar, OpenAlex |

### What you see while streaming

The UI streams progress in real time:

1. Status messages (planning, follow-ups, synthesizing)
2. Planned queries (round 1)
3. Search log (each query and how many papers it found)
4. Follow-up queries (rounds 2+)
5. Paper cards as they are discovered
6. Synthesis text with a typewriter-style reveal

## Rounds and follow-ups

These control **how deeply** the agent explores, not how long the final summary is.

### Round 1 — initial planning

The LLM turns your question into several short academic search queries (default: 3 in the API, fixed in the current UI). Each query is run against the selected sources.

### Round 2+ — adaptive refinement

For each extra round:

1. The agent looks at papers found **so far** (all previous rounds combined).
2. It generates up to **Follow-ups** new search queries.
3. It runs those queries and adds more papers.

Example: `Rounds = 2`, `Follow-ups = 2`

- Round 1: up to 3 planned queries
- Round 2: up to 2 follow-up queries based on everything found in round 1

Example: `Rounds = 3`, `Follow-ups = 2`

- Round 1: planned queries
- Round 2: 2 follow-ups from all papers so far
- Round 3: 2 more follow-ups from all papers from rounds 1 and 2

### Deep search

| Deep search | Follow-up planning uses |
|-------------|-------------------------|
| Off | Paper **titles** only (fast) |
| On | **Titles + abstracts** (slower, more context-aware follow-ups) |

Deep search does **not** change the final synthesis step. Synthesis always uses title, authors, and abstract for selected papers (see [AGENTS.md](./AGENTS.md)).

## Final synthesis (the 3-paragraph report)

After all searches finish:

1. Papers are **deduplicated** by title across all rounds.
2. The LLM writes a **synthesis** — a short structured summary.
3. The prompt asks for three parts: main themes, key methods/findings, gaps/future directions.

**Which papers are used for synthesis?**

- All unique papers from the full run
- Only the **first 10** unique papers are sent to the LLM (title, authors, full abstract)
- Full PDFs are **not** read

If you found 30 papers, the synthesis may not reflect all of them — only the first 10 in the deduplicated list.

## Configuration (environment)

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_MODEL` | `gemma3:4b` | Ollama model for the agent |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server URL |
| `OPENAI_API_KEY` | — | Used if Ollama is disabled |
| `OPENAI_MODEL` | `gpt-4o-mini` | OpenAI model when using API key |

Set `OLLAMA_MODEL=""` to disable Ollama and use OpenAI (or FakeLLM in tests).

## API usage (without UI)

See [API.md](./API.md) for full endpoint documentation.

Streaming example:

```bash
curl -N -X POST http://localhost:8000/api/v1/agents/research/iterative/stream \
  -H "Content-Type: application/json" \
  -d '{
    "query": "retrieval augmented generation hallucination",
    "max_rounds": 2,
    "follow_up_queries": 2,
    "max_results_per_query": 5,
    "initial_queries": 3,
    "deep_search": true,
    "sources": ["arxiv", "openalex"]
  }'
```

## Troubleshooting

| Problem | Likely cause |
|---------|----------------|
| "No LLM — set OLLAMA_MODEL" | Ollama not running or model not pulled |
| "Backend offline" | API not running on port 8000 |
| Few or no papers | Narrow query, source API limits, or network errors |
| Weak follow-ups | Try Deep search or more rounds |
| Synthesis feels incomplete | Only 10 papers go into synthesis context |

## Next phase (coming)

After search, you will be able to **select papers**, extract metadata, run focused summary/synthesis, and **chat** about those papers (simple RAG). See [PHASE_2_PAPER_RAG.md](./PHASE_2_PAPER_RAG.md).
