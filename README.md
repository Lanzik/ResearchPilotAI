# ResearchPilot Paper Discovery

An AI-powered research assistant prototype for discovering, reading, and synthesizing academic papers. Built with FastAPI, LangChain, and Ollama support.

## Features

- **Agentic paper search**: ask a research question; the local Ollama agent plans academic queries, searches sources, refines with follow-ups, and synthesizes findings.
- **Multi-source discovery**: arXiv, Semantic Scholar, and OpenAlex behind the agent.
- **Full-text extraction**: fetch and extract PDF text from arXiv papers.
- **LLM-powered synthesis**: summarize and synthesize papers using local Ollama models (default `gemma3:4b`) or OpenAI.
- **Relevance ranking**: rank results by semantic similarity to the query (embeddings or keyword fallback).
- **Paper library database**: save papers to a local SQLite database, browse, search, and delete saved papers.
- **Vector chunk index**: chunk and index paper text with ChromaDB, then search passages semantically.
- **DocTags export**: export saved papers as structured JSON (DocTags) for downstream use.
- **Simple web UI**: agentic search is the primary Search tab; Agents tab exposes research / synthesize / iterative modes.
- **Modular agent infrastructure**: extensible base agents, runner, and LLM factory.

## Tech stack

| Layer | Technology |
|-------|------------|
| Backend | FastAPI, Python 3.13 |
| Discovery | arXiv API, Semantic Scholar API, OpenAlex API |
| Agents | LangChain + Ollama/OpenAI |
| PDF text | `pypdf` |
| Frontend | HTML, Tailwind CSS, vanilla JS |
| Package manager | `uv` |
| Tests | `pytest` |

## Quick start

### 1. Clone and enter the project

```bash
cd /home/farhad/ResearchPilotAI/ResearchPilot-paper-discovery
```

### 2. Start Ollama + backend

```bash
ollama pull gemma3:4b
ollama serve
```

In another terminal:

```bash
cd backend
uv sync
# Defaults to local Ollama model gemma3:4b for agentic search
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The API docs are available at `http://localhost:8000/docs`.

To override the model or disable Ollama:

```bash
OLLAMA_MODEL=gemma3:4b uv run uvicorn app.main:app --reload
OLLAMA_MODEL="" uv run uvicorn app.main:app --reload   # FakeLLM / OpenAI fallback
```

### 3. Start the frontend (optional)

```bash
cd frontend
python3 -m http.server 3000
```

Open `http://localhost:3000` in your browser.

### 4. Run tests

```bash
cd backend
uv run pytest -v
```

## Using local LLMs with Ollama

Agents default to **`gemma3:4b`** via Ollama when `OLLAMA_MODEL` is unset. Make sure the server is running and the model is pulled:

```bash
ollama pull gemma3:4b
ollama serve
```

Start the backend (Ollama is used by default):

```bash
cd backend
uv run uvicorn app.main:app --reload
```

To pin an explicit model or base URL:

```bash
OLLAMA_BASE_URL=http://localhost:11434 OLLAMA_MODEL=gemma3:4b uv run uvicorn app.main:app
```

To use OpenAI instead:

```bash
export OLLAMA_MODEL=""          # disable default Ollama
export OPENAI_API_KEY="your-key"
export OPENAI_MODEL="gpt-4o-mini"  # optional
uv run uvicorn app.main:app --reload
```

With `OLLAMA_MODEL=""` and no OpenAI key, agents fall back to a `FakeLLM` stub.

## Main API endpoints

### Discovery

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check |
| GET | `/api/v1/discovery/sources` | List configured sources |
| POST | `/api/v1/discovery/search` | Search papers across sources |
| GET | `/api/v1/discovery/arxiv/{arxiv_id}/content` | Fetch arXiv paper metadata + PDF text |
| POST | `/api/v1/discovery/rank` | Rank provided papers by query relevance |
| POST | `/api/v1/discovery/pdf/parse` | Download and parse any public PDF URL |
| POST | `/api/v1/discovery/doctags` | Convert papers to structured DocTags |

### Library

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/library/papers` | Save a paper to the local library |
| GET | `/api/v1/library/papers` | List saved papers |
| GET | `/api/v1/library/papers/search` | Search saved papers by title/abstract/source |
| GET | `/api/v1/library/papers/{id}` | Get a saved paper |
| DELETE | `/api/v1/library/papers/{id}` | Remove a saved paper |

### Vector (paper chunks)

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/vector/index` | Chunk and index a paper |
| POST | `/api/v1/vector/search` | Semantic search over indexed chunks |
| POST | `/api/v1/vector/delete` | Delete a paper's chunks |
| GET | `/api/v1/vector/stats` | Vector index stats |

### Agents

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/agents/status` | LLM status and available agents |
| POST | `/api/v1/agents/research` | Single-round research + summary |
| POST | `/api/v1/agents/synthesize` | Research + synthesis agents |
| POST | `/api/v1/agents/run` | Alias for `/synthesize` |
| POST | `/api/v1/agents/research/iterative` | Multi-round iterative research |

### Example: agentic search (recommended)

```bash
curl -X POST http://localhost:8000/api/v1/agents/research/iterative \
  -H "Content-Type: application/json" \
  -d '{
    "query": "How do retrieval-augmented LLMs reduce hallucination?",
    "max_rounds": 2,
    "follow_up_queries": 2,
    "max_results_per_query": 5,
    "initial_queries": 3,
    "sources": ["arxiv", "openalex"]
  }'
```

### Example: raw keyword discovery (no agent)

```bash
curl -X POST http://localhost:8000/api/v1/discovery/search \
  -H "Content-Type: application/json" \
  -d '{"query": "retrieval augmented generation", "max_results": 10}'
```

### Example: iterative research with Ollama

```bash
curl -X POST http://localhost:8000/api/v1/agents/research/iterative \
  -H "Content-Type: application/json" \
  -d '{
    "query": "machine learning",
    "max_rounds": 2,
    "follow_up_queries": 2,
    "max_results_per_query": 5
  }'
```

### Example: parse any PDF

```bash
curl -X POST http://localhost:8000/api/v1/discovery/pdf/parse \
  -H "Content-Type: application/json" \
  -d '{"url": "https://arxiv.org/pdf/1201.0490.pdf"  }'
```

### Example: save papers as DocTags

```bash
curl -X POST http://localhost:8000/api/v1/discovery/doctags \
  -H "Content-Type: application/json" \
  -d '{
    "papers": [
      {
        "title": "Scikit-learn: Machine Learning in Python",
        "source": "arxiv",
        "external_id": "1201.0490",
        "authors": ["Fabian Pedregosa"],
        "abstract": "...",
        "categories": ["cs.LG"]
      }
    ]
  }'
```

### Example: save and list papers in library

```bash
curl -X POST http://localhost:8000/api/v1/library/papers \
  -H "Content-Type: application/json" \
  -d '{
    "source": "arxiv",
    "external_id": "1201.0490",
    "title": "Scikit-learn: Machine Learning in Python",
    "authors": ["Fabian Pedregosa"]
  }'

curl http://localhost:8000/api/v1/library/papers
```

### Example: index and search paper chunks

```bash
curl -X POST http://localhost:8000/api/v1/vector/index \
  -H "Content-Type: application/json" \
  -d '{
    "paper": {
      "source": "arxiv",
      "external_id": "1201.0490",
      "title": "Scikit-learn: Machine Learning in Python",
      "abstract": "Scikit-learn is a Python module...",
      "text": "Optional full text of the paper."
    }
  }'

curl -X POST http://localhost:8000/api/v1/vector/search \
  -H "Content-Type: application/json" \
  -d '{"query": "Python machine learning", "top_k": 5}'
```

## Environment variables

| Variable | Description | Default |
|----------|-------------|---------|
| `OLLAMA_MODEL` | Ollama model name, e.g. `gemma3:4b` | — |
| `OLLAMA_BASE_URL` | Ollama server URL | `http://localhost:11434` |
| `OPENAI_API_KEY` | OpenAI API key | — |
| `OPENAI_MODEL` | OpenAI model name | `gpt-4o-mini` |
| `OPENAI_EMBEDDING_MODEL` | OpenAI embedding model | `text-embedding-3-small` |
| `RESEARCHPILOT_DB` | Path to SQLite library database | `researchpilot.db` |
| `RESEARCHPILOT_CHROMA_DIR` | Directory for ChromaDB vector data | `chroma_data` |
| `ELICIT_API_KEY` | Elicit API key (optional) | — |
| `CONSENSUS_API_KEY` | Consensus API key (optional) | — |

## Project structure

```text
.
├── backend/
│   ├── app/
│   │   ├── agents/          # Agent infrastructure and implementations
│   │   ├── api/v1/endpoints/  # FastAPI endpoints
│   │   ├── db/              # SQLAlchemy database models and session
│   │   ├── models/          # Domain models (Paper, PaperSource)
│   │   ├── schemas/         # Pydantic request/response schemas
│   │   ├── services/        # Paper source adapters, discovery orchestrator, library, chunking, vector index
│   │   └── main.py          # FastAPI app factory
│   ├── tests/               # pytest suite
│   └── pyproject.toml       # Dependencies
├── frontend/
│   ├── index.html           # Search UI
│   ├── css/styles.css
│   └── js/app.js
└── docs/
    └── DEVELOPER.md         # Architecture and developer guide
```

## Roadmap

Completed:

- [x] Multi-source paper discovery (arXiv, Semantic Scholar, OpenAlex)
- [x] FastAPI endpoints and frontend
- [x] arXiv PDF text extraction
- [x] Agent infrastructure (LangChain + Ollama/OpenAI)
- [x] Iterative/agentic search
- [x] Relevance ranking
- [x] PDF download and parsing
- [x] Paper metadata library (SQLite database)
- [x] Vector chunk index (ChromaDB)

Upcoming:

- [ ] Style mimicry agent (write like a specific professor)
- [ ] Idea novelty checker (semantic similarity)
- [ ] Plagiarism & AI-text detection
- [ ] STORM brainstorming agent

## License

Prototype — for research and development purposes.
