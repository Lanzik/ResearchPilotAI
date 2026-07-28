# ResearchPilot Agentic Search

Agentic paper search: ask a research question, and a local Ollama agent plans academic queries, searches arXiv / Semantic Scholar / OpenAlex, refines with follow-ups, and synthesizes findings.

## Quick start

```bash
# 1. Start Ollama
ollama pull gemma3:4b
ollama serve

# 2. Backend
cd backend
uv sync
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# 3. Frontend (optional)
cd frontend
python3 -m http.server 3000
```

Open `http://localhost:3000` and ask a research question.

## API

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check |
| GET | `/api/v1/agents/status` | LLM status (Ollama model) |
| POST | `/api/v1/agents/research/iterative` | Agentic search |
| GET | `/api/v1/discovery/sources` | List paper sources |

### Example

```bash
curl -X POST http://localhost:8000/api/v1/agents/research/iterative \
  -H "Content-Type: application/json" \
  -d '{
    "query": "How do retrieval-augmented LLMs reduce hallucination?",
    "max_rounds": 2,
    "follow_up_queries": 2,
    "max_results_per_query": 5,
    "sources": ["arxiv", "openalex"]
  }'
```

## Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_MODEL` | `gemma3:4b` | Ollama model for the agent |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server URL |
| `OPENAI_API_KEY` | — | Fallback if Ollama is disabled |

Set `OLLAMA_MODEL=""` to disable Ollama and use OpenAI (or FakeLLM in tests).

## Tests

```bash
cd backend
OLLAMA_MODEL="" uv run pytest -v
```

## Branch / worktree

This folder is a git worktree on branch `feature/agentic-search`, focused only on agentic search. The full multi-feature prototype lives on `feature/paper-discovery`.
