# API Reference

Base URL: `http://localhost:8001` (Phase 2 worktree; Phase 1 uses port 8000)

Interactive docs: `/docs` (OpenAPI)

## Health

### `GET /health`

```json
{ "status": "ok" }
```

## Discovery

### `GET /api/v1/discovery/sources`

List configured paper sources.

**Response**

```json
{
  "sources": [
    { "name": "arxiv", "enabled": true },
    { "name": "semantic_scholar", "enabled": true },
    { "name": "openalex", "enabled": true }
  ]
}
```

## Agents

### `GET /api/v1/agents/status`

Whether a real LLM is configured.

**Response**

```json
{
  "llm_enabled": true,
  "llm_provider": "ollama",
  "llm_model": "gemma3:4b"
}
```

### `POST /api/v1/agents/research/iterative`

Run agentic search; returns complete JSON when finished.

**Request body**

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `query` | string | required | Research question |
| `max_rounds` | int | 2 | Search rounds (1–4) |
| `follow_up_queries` | int | 2 | Follow-up queries per round 2+ (0–5) |
| `max_results_per_query` | int | 5 | Papers per search (1–20) |
| `initial_queries` | int | 3 | LLM-planned queries in round 1 (1–5) |
| `sources` | string[] | `[]` | Filter: `arxiv`, `semantic_scholar`, `openalex` |
| `deep_search` | bool | `false` | Use abstracts when planning follow-ups |
| `skip_synthesis` | bool | `true` | Skip post-search synthesis (Phase 2 default) |

**Response**

```json
{
  "query": "machine learning",
  "planned_queries": ["ml methods", "ml survey"],
  "total_papers": 12,
  "search_log": [
    {
      "round": 1,
      "query": "ml methods",
      "papers_found": 5,
      "planned": true
    }
  ],
  "follow_up_queries": ["ml benchmarks"],
  "papers": [
    {
      "id": "arxiv:2301.12345",
      "source": "arxiv",
      "external_id": "2301.12345",
      "title": "...",
      "authors": ["..."],
      "abstract": "...",
      "categories": [],
      "published": "2023-01-15T00:00:00",
      "url": "...",
      "pdf_url": "...",
      "metadata": { "citation_count": 42 }
    }
  ],
  "synthesis": ""
}
```

When `skip_synthesis` is `true` (default), `synthesis` is an empty string.

### `POST /api/v1/agents/research/iterative/stream`

Same request body as above. Response is **Server-Sent Events** (`text/event-stream`).

Each event line:

```text
data: {"type": "status", "message": "Planning search queries…"}

```

**Event types**

| `type` | Fields |
|--------|--------|
| `status` | `message` |
| `planned_queries` | `queries` |
| `search_start` | `round`, `query`, `planned` |
| `search` | `round`, `query`, `papers_found`, `planned` |
| `paper` | `paper` |
| `follow_up_queries` | `queries`, `round` |
| `synthesis_chunk` | `chunk` (only when `skip_synthesis: false`) |
| `result` | `output` (same shape as non-stream response), `metadata` |

**Example**

```bash
curl -N -X POST http://localhost:8001/api/v1/agents/research/iterative/stream \
  -H "Content-Type: application/json" \
  -d '{"query": "transformer attention", "skip_synthesis": true, "deep_search": true}'
```

## Collections

Collections hold a user-selected set of papers for metadata, synthesis, and chat.

### `POST /api/v1/collections`

Create a collection from paper payloads (as returned by search).

**Request**

```json
{
  "papers": [
    {
      "id": "arxiv:2301.12345",
      "source": "arxiv",
      "external_id": "2301.12345",
      "title": "Sample Paper",
      "authors": ["Alice Author"],
      "abstract": "An abstract...",
      "published": "2023-01-15T00:00:00",
      "url": "https://example.com",
      "pdf_url": "https://example.com/paper.pdf",
      "metadata": { "citation_count": 10 }
    }
  ]
}
```

**Response**

```json
{
  "collection_id": "col_abc123",
  "paper_count": 1,
  "created_at": "2026-07-28T12:00:00"
}
```

### `GET /api/v1/collections/{collection_id}`

Returns collection detail including full paper payloads.

### `GET /api/v1/collections/{collection_id}/metadata`

Returns normalized bibliographic records.

**Response**

```json
{
  "collection_id": "col_abc123",
  "records": [
    {
      "id": "arxiv:2301.12345",
      "source": "arxiv",
      "title": "Sample Paper",
      "authors": ["Alice Author"],
      "year": "2023",
      "citation_count": 10,
      "abstract": "...",
      "url": "...",
      "pdf_url": "..."
    }
  ]
}
```

### `POST /api/v1/collections/{collection_id}/synthesize`

Synthesize selected papers (non-streaming). Set `stream: true` in body returns HTTP 400 — use the `/stream` endpoint instead.

**Request**

```json
{
  "focus": "methods and limitations",
  "stream": false
}
```

**Response**

```json
{
  "collection_id": "col_abc123",
  "synthesis": "Three-paragraph synthesis of selected papers..."
}
```

### `POST /api/v1/collections/{collection_id}/synthesize/stream`

Streaming synthesis. SSE events:

| `type` | Fields |
|--------|--------|
| `chunk` | `chunk` (text fragment) |
| `done` | — |

### `POST /api/v1/collections/{collection_id}/chat`

RAG chat over collection papers (non-streaming).

**Request**

```json
{
  "message": "Which papers use retrieval augmentation?",
  "history": [
    { "role": "user", "content": "Previous question" },
    { "role": "assistant", "content": "Previous answer" }
  ],
  "stream": false
}
```

**Response**

```json
{
  "collection_id": "col_abc123",
  "reply": "Based on the selected papers..."
}
```

### `POST /api/v1/collections/{collection_id}/chat/stream`

Streaming chat. SSE events:

| `type` | Fields |
|--------|--------|
| `chunk` | `chunk` |
| `done` | `reply` (full text) |

## Orchestrator (CrewAI)

### `POST /api/v1/orchestrator/run`

Run a CrewAI-managed workflow across ResearchPilot agents.

**Request**

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `workflow` | string | required | `search`, `analyze`, or `full` |
| `query` | string | required | Research question or analysis topic |
| `papers` | object[] | `[]` | Selected papers (required for `analyze`; optional for `full`) |
| `focus` | string | `""` | Optional synthesis focus |
| `message` | string | `""` | Optional chat message (`analyze`/`full`) |
| `max_rounds` | int | 2 | Search rounds (search/full workflows) |
| `follow_up_queries` | int | 2 | Follow-ups per round |
| `max_results_per_query` | int | 5 | Papers per search query |
| `initial_queries` | int | 3 | Round-1 planned queries |
| `sources` | string[] | `[]` | Source filter |
| `deep_search` | bool | `false` | Use abstracts in follow-up planning |

**Workflows**

| `workflow` | What it does |
|------------|--------------|
| `search` | Paper Search Specialist finds papers |
| `analyze` | Metadata Analyst extracts records, Synthesis Writer summarizes selected papers |
| `full` | Hierarchical crew: search → metadata → synthesis |

**Example — analyze selected papers**

```bash
curl -X POST http://localhost:8001/api/v1/orchestrator/run \
  -H "Content-Type: application/json" \
  -d '{
    "workflow": "analyze",
    "query": "Compare methods across these papers",
    "papers": [{ "title": "...", "abstract": "...", "authors": ["..."], "source": "arxiv" }],
    "focus": "methods"
  }'
```

**Response**

```json
{
  "workflow": "analyze",
  "crew_output": "Crew narrative output...",
  "query": "Compare methods across these papers",
  "total_papers": 3,
  "papers": [ "...full paper dicts..." ],
  "metadata": [ "...normalized records..." ],
  "synthesis": "Synthesis text...",
  "search_log": [],
  "planned_queries": [],
  "follow_up_queries": [],
  "focus": "methods",
  "chat_reply": null
}
```

When `message` is provided on `analyze` or `full`, `chat_reply` contains the RAG answer.

## Error handling

| Code | When |
|------|------|
| 400 | Invalid request (e.g. `stream: true` on non-stream endpoint) |
| 404 | Collection not found |
| 422 | Pydantic validation failure |

Search source failures are logged; individual failed searches return 0 papers for that query. LLM failures in planning/follow-ups fall back to simpler behavior (see [AGENTS.md](./AGENTS.md)).
