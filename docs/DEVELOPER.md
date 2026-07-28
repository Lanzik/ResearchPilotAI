# Developer Guide

This document explains the architecture, key design decisions, and how to extend the ResearchPilot backend.

## Architecture overview

The backend follows a layered architecture:

```text
┌─────────────────────────────────────┐
│  API Layer (FastAPI endpoints)      │
│  discovery.py, agents.py            │
├─────────────────────────────────────┤
│  Schema Layer (Pydantic)              │
│  app/schemas/discovery.py, agents.py  │
├─────────────────────────────────────┤
│  Agent Layer                          │
│  BaseAgent, ResearchAgent,            │
│  IterativeResearchAgent, SynthesisAgent│
├─────────────────────────────────────┤
│  Service Layer                        │
│  PaperDiscoveryService, source adapters│
│  DatabaseService, PdfService          │
├─────────────────────────────────────┤
│  Persistence Layer                    │
│  SQLite (SQLAlchemy)                  │
├─────────────────────────────────────┤
│  External APIs                        │
│  arXiv, Semantic Scholar, OpenAlex    │
└─────────────────────────────────────┘
```

## Domain model

The `Paper` model in `app/models/paper.py` is source-agnostic. Each source adapter maps its own API response to this common shape:

```python
@dataclass
class Paper:
    source: PaperSource
    external_id: str
    title: str
    abstract: str
    authors: list[str]
    categories: list[str]
    published: datetime | None
    updated: datetime | None
    pdf_url: str | None
    url: str | None
    metadata: dict
```

The `id` property is a composite: `{source}:{external_id}`.

## Source adapters

All source adapters implement `BasePaperSource`:

```python
class BasePaperSource(ABC):
    @property
    @abstractmethod
    def name(self) -> str: ...

    @abstractmethod
    def search(self, query: str, max_results: int = 10) -> list[Paper]: ...
```

Current adapters:

- `ArxivSource` — uses the `arxiv` Python library.
- `SemanticScholarSource` — uses `httpx` + Semantic Scholar public API.
- `OpenAlexSource` — uses `httpx` + OpenAlex free API. Reconstructs inverted-index abstracts.
- `ElicitSource` / `ConsensusSource` — require API keys; fall back to demo data when unconfigured.

### Adding a new source

1. Create `app/services/sources/my_source.py`.
2. Subclass `BasePaperSource`.
3. Implement `name` and `search`.
4. Add to `PaperSource` enum if needed.
5. Register in `app/services/sources/__init__.py`.
6. Add to `PaperDiscoveryService.default_sources` if it should be active by default.
7. Add a test in `backend/tests/`.

## PDF parsing

`PdfService` (in `app/services/pdf.py`) downloads and parses PDFs from any public URL. It validates the URL scheme, streams the response with a size limit, and extracts text using `pypdf`. It also returns page count and PDF metadata. The endpoint is `POST /api/v1/discovery/pdf/parse`.

## DocTags

`POST /api/v1/discovery/doctags` converts a list of papers into a structured document-tag format suitable for saving, exporting, or importing into reference managers. It normalizes categories and source names into lowercase tags and preserves all metadata.

Example DocTags paper:

```json
{
  "doctags_version": "1.0",
  "document_type": "research_paper",
  "title": "...",
  "authors": ["..."],
  "abstract": "...",
  "source": "arxiv",
  "external_id": "1201.0490",
  "url": "...",
  "pdf_url": "...",
  "categories": ["cs.LG"],
  "tags": ["cs.lg", "arxiv"],
  "metadata": {},
  "notes": ""
}
```

`ArxivSource.fetch_pdf_text` uses `PdfService` internally, so the arXiv content endpoint also benefits from the same parsing logic.

## Discovery orchestrator

`PaperDiscoveryService` (in `app/services/paper_discovery.py`) runs searches in parallel across configured sources using a `ThreadPoolExecutor`, then deduplicates by normalized title. If a `RelevanceRanker` is provided, results are re-ranked by semantic similarity to the query; otherwise it falls back to a simple heuristic (citation count, author count, abstract length).

## Relevance ranking

`RelevanceRanker` (in `app/services/ranking.py`) supports:

- **Ollama embeddings** — when `OLLAMA_MODEL` is set (Ollama server must be started with `--embeddings`).
- **OpenAI embeddings** — when `OPENAI_API_KEY` is set.
- **Keyword fallback** — token overlap scoring when no provider is available.

It computes cosine similarity between the query embedding and each paper’s title + abstract + categories embedding, then sorts results and adds `relevance_score` to paper metadata.

The dedicated endpoint is `POST /api/v1/discovery/rank`.

Default sources are free and keyless:

- arXiv
- Semantic Scholar
- OpenAlex

## Agent infrastructure

### Base abstractions

- `BaseAgent` — defines `name`, `role`, `goal`, `backstory`, and `run(context)`.
- `AgentContext` — shared state passed between agents in a run.
- `AgentResult` — output of a single agent step.
- `AgentRunner` — sequential orchestrator that runs agents and collects results.

### LLM factory

`app/agents/llm.py` provides `get_llm()` with this priority:

1. **Ollama** — defaults to `gemma3:4b` when `OLLAMA_MODEL` is unset. Set `OLLAMA_MODEL=""` to disable.
2. **OpenAI** — if `OPENAI_API_KEY` is set.
3. **FakeLLM** — stub for tests / offline mode.

When adding a new LLM provider, add it to `get_llm()` and return a LangChain-compatible chat model.

### Agentic search flow

`IterativeResearchAgent` does **not** dump the user's natural-language question as a keyword title search. It:

1. Asks the LLM to plan concise academic search queries.
2. Searches paper sources with those planned queries.
3. Generates follow-up queries from intermediate results.
4. Deduplicates papers and synthesizes findings with the LLM.

The frontend Search tab calls `POST /api/v1/agents/research/iterative`. Raw keyword discovery remains at `POST /api/v1/discovery/search`.

### Existing agents

- `ResearchAgent` — plans queries, searches papers, and returns a summary.
- `SynthesisAgent` — synthesizes a list of papers into a structured report.
- `IterativeResearchAgent` — multi-round agentic search with planned queries, follow-ups, and synthesis.

### Adding a new agent

1. Create `app/agents/my_agent.py` and subclass `BaseAgent`.
2. Implement `run(self, context: AgentContext) -> AgentResult`.
3. Export it in `app/agents/__init__.py`.
4. Add an endpoint in `app/api/v1/endpoints/agents.py` if needed.
5. Add tests in `backend/tests/`.

## Library database

The backend uses SQLAlchemy with SQLite for persistent paper storage:

- `app/db/base.py` — engine, session factory, and `get_db` dependency.
- `app/db/models.py` — `PaperRecord` table with JSON-encoded `authors`, `categories`, and `metadata`.
- `app/services/database.py` — `DatabaseService` with save (upsert), list, search, get, and delete operations.
- `app/api/v1/endpoints/library.py` — REST endpoints for the library.
- `app/main.py` creates tables on startup with `Base.metadata.create_all(bind=engine)`.

The database path is controlled by the `RESEARCHPILOT_DB` environment variable (default `researchpilot.db`).

## Vector index

`VectorIndexService` (in `app/services/vector_index.py`) uses ChromaDB to store and search paper chunks:

- `ChunkingService` splits paper text into overlapping chunks (default 512 tokens, 64 overlap).
- `get_embedding_function()` (in `app/services/embeddings.py`) returns an embedding model using Ollama, OpenAI, or a deterministic `FakeEmbeddings` stub for testing.
- ChromaDB stores chunks with paper metadata.
- The service supports index, query, delete, and stats.

The vector store directory is controlled by `RESEARCHPILOT_CHROMA_DIR` (default `chroma_data`).

## Endpoints

Endpoints are grouped by domain:

- `app/api/v1/endpoints/discovery.py` — paper discovery, arXiv content, ranking, PDF parsing, and DocTags
- `app/api/v1/endpoints/agents.py` — agent runs
- `app/api/v1/endpoints/library.py` — saved paper library
- `app/api/v1/endpoints/vector.py` — chunk indexing and vector search

The router is assembled in `app/api/v1/router.py` and included in `app/main.py`.

## Testing strategy

- External API calls are mocked in unit tests.
- `PaperDiscoveryService` tests use fake source adapters.
- Agent tests inject mock discovery services or mock LLMs.
- API tests override FastAPI dependencies.

Run the suite with:

```bash
cd backend
uv run pytest -v
```

## Configuration conventions

- No API keys are required for the MVP.
- Set `OLLAMA_MODEL` to enable local LLM summaries.
- Set `OPENAI_API_KEY` to enable OpenAI summaries.
- Elicit and Consensus are opt-in via API keys.

## Frontend

The frontend is intentionally lightweight: a single HTML page using Tailwind CSS via CDN and vanilla JavaScript. It calls the backend API at `http://localhost:8000`. CORS is enabled in `app/main.py` for development.

To extend the frontend, edit `frontend/index.html`, `frontend/css/styles.css`, and `frontend/js/app.js`.

## Common tasks

### Add a new discovery endpoint

1. Add request/response schemas in `app/schemas/discovery.py`.
2. Implement the endpoint in `app/api/v1/endpoints/discovery.py`.
3. Add a test in `backend/tests/test_api.py` or create a new test file.

### Add a new agent endpoint

1. Add the agent implementation in `app/agents/`.
2. Add schemas in `app/schemas/agents.py` if needed.
3. Add the endpoint in `app/api/v1/endpoints/agents.py`.
4. Add tests in `backend/tests/test_agents.py` and `backend/tests/test_api.py`.

### Update dependencies

```bash
cd backend
uv add <package>
uv sync
```

## Performance notes

- Semantic Scholar can rate-limit requests; failures are logged but do not crash the search.
- Ollama calls are slow compared to OpenAI; iterative search multiplies this latency.
- For production, consider adding:
  - Async source calls with `httpx.AsyncClient`
  - Caching (Redis or in-memory)
  - Request timeouts
  - Background task queues for long agent runs
