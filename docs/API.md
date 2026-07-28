# API Reference

Base URL: `http://localhost:8000`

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
  "synthesis": "Three-paragraph style summary..."
}
```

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
| `synthesis_chunk` | `chunk` |
| `result` | `output` (same shape as non-stream response), `metadata` |

**Example**

```bash
curl -N -X POST http://localhost:8000/api/v1/agents/research/iterative/stream \
  -H "Content-Type: application/json" \
  -d '{"query": "transformer attention", "deep_search": true}'
```

## Error handling

- Invalid request bodies return HTTP 422 (Pydantic validation).
- Search source failures are logged; individual failed searches return 0 papers for that query.
- LLM failures in planning/follow-ups fall back to simpler behavior (see [AGENTS.md](./AGENTS.md)).
