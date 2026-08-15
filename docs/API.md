# API Reference

Base URL: `http://localhost:8004` (Phase 4 complete and Phase 6; perspectives uses `8003`, Phase 3 `8002`, Phase 2 `8001`, Phase 1 `8000`). Phase 6 UI is typically served on port `3006` and does not add endpoints.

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

## Authors (Phase 3)

### `GET /api/v1/authors/search`

Search authors by name (OpenAlex + optional Semantic Scholar).

| Query param | Type | Default | Description |
|-------------|------|---------|-------------|
| `q` | string | required | Author name |
| `max_results` | int | 10 | Max author matches |

**Response**

```json
{
  "query": "Yann LeCun",
  "authors": [
    {
      "author_id": "openalex:A123",
      "display_name": "Yann LeCun",
      "institution": "...",
      "paper_count": 120,
      "source": "openalex"
    }
  ]
}
```

### `GET /api/v1/authors/{author_id}/papers`

Fetch papers for a canonical author id (`openalex:…` or `s2:…`).

| Query param | Type | Default | Description |
|-------------|------|---------|-------------|
| `max_results` | int | 30 | Max papers |

**Response:** `{ "author_id", "papers": [ { paper_id, title, abstract, authors, year, url, … } ] }`

## Blueprints (Phase 3)

### `POST /api/v1/blueprints/style`

Create a **style** blueprint from an author’s papers (tone/structure only — not the citation pool).

**Request**

```json
{
  "author_id": "openalex:A123",
  "author_name": "Jane Researcher",
  "papers": [
    {
      "paper_id": "openalex:W1",
      "title": "...",
      "abstract": "...",
      "authors": ["Jane Researcher"],
      "year": 2020,
      "url": "https://..."
    }
  ]
}
```

**Response (201):** `blueprint_id`, `section_patterns`, `tone`, `contribution_framing`, `citation_style_notes`, `sample_phrases`, `keywords`, plus analyzed `reference_papers` (style corpus audit trail).

### `GET /api/v1/blueprints/style/{blueprint_id}`

Retrieve a stored style blueprint.

### `POST /api/v1/blueprints/paper`

Create a **paper** outline. Pass citation papers explicitly in `reference_papers` (do not rely on the style corpus).

**Request**

| Field | Type | Description |
|-------|------|-------------|
| `topic` | string | Required research topic |
| `claims` | string[] | Key contributions |
| `target_venue` | string | Optional venue |
| `author_name` | string | Style author attribution |
| `style_blueprint_id` | string | Optional stored style id |
| `style_blueprint` | object | Inline style fields (tone, patterns, …) |
| `reference_papers` | object[] | Allowed citation pool for drafting |

**Response (201):** `blueprint_id`, `sections` (`name`, `brief`, `word_target`), `reference_papers`, `metadata`.

### `GET /api/v1/blueprints/paper/{blueprint_id}`

Retrieve a stored paper blueprint.

## Writing (Phase 3)

### `POST /api/v1/writing/draft/stream`

Stream a section draft (SSE). Ranks the citation corpus for the section and asks the model to use only that numbered list.

**Request**

| Field | Type | Description |
|-------|------|-------------|
| `paper_blueprint_id` | string | Required |
| `section_name` | string | Required section from the outline |
| `existing_text` | string | Optional continuation seed |
| `reference_papers` | object[] | Optional citation pool override (used when the blueprint has none or the UI has a fresher set) |

**SSE events**

| `type` | Fields |
|--------|--------|
| `chunk` | `chunk` — text fragment |
| `result` | `draft` — full `DraftResponse` |

**Draft metadata (important fields)**

| Field | Meaning |
|-------|---------|
| `allowed_references` | Numbered pool defining `[1]`, `[2]`, … for this section |
| `selected_reference_ids` | Same pool as ids |
| `unresolved_citations` | Marker numbers in the text with no matching allowed ref |
| `selected_reference_count` / `total_reference_count` | Section subset vs full corpus size |

**Example**

```bash
curl -N -X POST http://localhost:8003/api/v1/writing/draft/stream \
  -H "Content-Type: application/json" \
  -d '{
    "paper_blueprint_id": "<uuid>",
    "section_name": "Introduction",
    "reference_papers": [
      {"paper_id": "openalex:W1", "title": "Attention Is All You Need", "authors": ["Vaswani"], "year": 2017}
    ]
  }'
```

### `POST /api/v1/writing/revise`

Revise a section (JSON). Same reference override behavior as draft.

**Request:** `paper_blueprint_id`, `section_name`, `draft_text`, `feedback`, optional `reference_papers`.

**Response:** `DraftResponse` (`draft_id`, `content`, `version`, `citations`, `references`, `metadata`).

## Agents

### `GET /api/v1/agents/status`

Whether a real LLM is configured.

**Response**

```json
{
  "llm_enabled": true,
  "llm_provider": "ollama",
  "llm_model": "gemma3n:e4b"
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
curl -N -X POST http://localhost:8003/api/v1/agents/research/iterative/stream \
  -H "Content-Type: application/json" \
  -d '{"query": "transformer attention", "skip_synthesis": true, "deep_search": true}'
```

## Collections

Collections hold a user-selected set of papers for metadata, synthesis, and chat.

### `POST /api/v1/collections`

Create a collection from paper payloads (as returned by search).

### `GET /api/v1/collections/{collection_id}`

Returns collection detail including full paper payloads.

### `GET /api/v1/collections/{collection_id}/metadata`

Returns normalized bibliographic records.

### `POST /api/v1/collections/{collection_id}/synthesize`

Synthesize selected papers (non-streaming).

**Request**

```json
{
  "focus": "methods and limitations",
  "stream": false
}
```

### `POST /api/v1/collections/{collection_id}/synthesize/stream`

Streaming synthesis. SSE events: `chunk`, `done`.

### `POST /api/v1/collections/{collection_id}/chat`

RAG chat over collection papers (non-streaming).

### `POST /api/v1/collections/{collection_id}/chat/stream`

Streaming chat. SSE events: `chunk`, `done` (with full `reply`).

## Orchestrator (CrewAI)

### `POST /api/v1/orchestrator/run`

Run a CrewAI-managed workflow across ResearchPilot agents.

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

| `workflow` | What it does |
|------------|--------------|
| `search` | Paper Search Specialist finds papers |
| `analyze` | Metadata Analyst extracts records, Synthesis Writer summarizes selected papers |
| `full` | Hierarchical crew: search → metadata → synthesis |

When `message` is provided on `analyze` or `full`, `chat_reply` contains the RAG answer.

## STORM (Phase 4)

Stanford STORM-style research planning: clarify the goal, discover perspectives, run grounded expert interviews, analyze gaps, and produce a roadmap — without answering the research question as a final claim.

### `POST /api/v1/storm/perspectives`

Discover research perspectives for a topic (creates or updates a session).

**Request**

```json
{
  "topic": "retrieval-augmented generation for long documents",
  "max_perspectives": 7,
  "session_id": null
}
```

**Response:** `{ "session_id", "research_goal", "perspectives": [ { id, label, description, why_it_matters, priority, expert_persona } ] }`

### `POST /api/v1/storm/conversations`

Run one perspective-guided writer↔expert interview (JSON). Expert answers cite retrieved papers only; otherwise list missing evidence.

### `POST /api/v1/storm/conversations/stream`

Same as above with SSE events: `status`, `papers`, `turn`, `result`, `error`.

### `POST /api/v1/storm/outline`

Draft (and optionally refine) a hierarchical outline from the session dossier.

```json
{ "session_id": "...", "refine": true }
```

### `POST /api/v1/storm/run`

Full 6-phase STORM pipeline: goal → perspectives → interviews → gaps → roadmap → mind map / report / outline.

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `topic` | string | required | Research topic |
| `max_perspectives` | int | 7 | 5–10 perspectives |
| `max_turns` | int | 4 | 3–5 questions per perspective |
| `max_papers_per_perspective` | int | 6 | Papers retrieved for grounding |
| `retrieve_papers` | bool | true | Ground experts in discovery results |
| `build_outline` | bool | true | Also synthesize outline |

**Response includes:** `research_goal`, `perspectives`, `expert_discussions`, `knowledge_gaps`, `research_roadmap`, `mind_map`, `mind_map_graph`, `suggested_next_papers`, `report_markdown`, `outline`, `papers_retrieved`.

`mind_map_graph` is a node/edge graph for interactive UI (`nodes[{id,label,group,title}]`, `edges[{id,source,target,label}]`).

Report Markdown sections: Research Goal, Perspectives, Expert Discussions, Knowledge Gaps, Research Roadmap, Mind Map, Suggested Next Papers.

### `POST /api/v1/storm/run/stream`

Streaming full pipeline. SSE events: `phase`, `status`, `research_goal`, `perspectives`, `turn`, `papers`, `knowledge_gaps`, `research_roadmap`, `mind_map`, `outline`, `result`, `error`.

### `POST /api/v1/storm/mindmap`

Rebuild an interactive mind-map graph from an existing session dossier (perspectives, interviews, gaps).

```json
{ "session_id": "..." }
```

**Response:** `{ "session_id", "mind_map", "mind_map_graph" }`

### `GET /api/v1/storm/sessions/{session_id}`

Retrieve the in-memory session dossier (lost on server restart).

## Error handling

| Code | When |
|------|------|
| 400 | Invalid request (e.g. `stream: true` on non-stream endpoint) |
| 404 | Collection, blueprint, STORM session, or section not found |
| 422 | Pydantic validation failure |

Search source failures are logged; individual failed searches return 0 papers for that query. LLM failures in planning/follow-ups/drafting fall back to simpler behavior (see [AGENTS.md](./AGENTS.md)).
