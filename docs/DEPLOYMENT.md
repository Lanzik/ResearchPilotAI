# Deployment (Docker) — Goal 2

Package-only containerization: a single-worker FastAPI backend plus an
nginx-served static frontend, wired with `docker compose` for local, dev-first
use. Images are production-shaped (multi-stage, non-root, healthchecks) so a
cloud deploy later is straightforward.

## ⚠️ Status: intentionally unfinished

This packages the app **as-is**. Backend state (collections, STORM sessions,
blueprints, drafts) still lives in **process memory**, so:

- The backend runs **one worker / one replica only**. Running more would split
  state across processes and lose data between requests.
- A container restart **loses all in-flight work**.

Making this genuinely horizontally scalable requires externalizing state
(Redis/Postgres) and adding identity/tenancy — deferred to the auth + projects
work in later goals. Treat "Goal 2" as **done for packaging, open for scale-out.**

## Run it

```bash
docker compose up --build
```

- Frontend: <http://localhost:3006>
- Backend API: <http://localhost:8004> (docs at `/docs`, health at `/health`)

Stop with `Ctrl+C`; remove containers with `docker compose down`.

## Configuration

**Stack wiring** (optional) — copy `.env.docker.example` to `.env` in the repo
root to override:

| Var | Default | Purpose |
|-----|---------|---------|
| `API_BASE_URL` | `http://localhost:8004` | URL the browser uses to reach the API. Injected into the frontend at container start via `env.js`. |
| `ALLOWED_ORIGINS` | `http://localhost:3006,http://127.0.0.1:3006` | Comma-separated CORS origins allowed to call the API. |
| `OLLAMA_BASE_URL` | `http://host.docker.internal:11434` | Optional local Ollama on the host. |

**LLM provider keys** live in `backend/.env` (gitignored, never baked into the
image — injected at runtime). Copy `backend/.env.example` and fill in your
GLM / DeepSeek / OpenRouter / OpenAI settings. Compose loads it automatically if
present.

## How config injection works

- The frontend is static. `API_BASE_URL` is turned into `frontend/env.js` at
  container start (`40-rp-env.sh` runs `envsubst` on `env.template.js`), and
  `index.html` loads `env.js` before `app.js`. Outside Docker, a committed
  `env.js` provides the `localhost:8004` default.
- The backend reads config from environment variables (`ALLOWED_ORIGINS`,
  `OLLAMA_BASE_URL`, LLM keys). No secrets are copied into images.

## Using a host Ollama (optional)

Cloud APIs (GLM/DeepSeek) are the recommended runtime. If you also want the
local Ollama fallback, run `ollama serve` on the host; the backend reaches it at
`host.docker.internal:11434` (configured by default in compose).

## Cloud later

The images are stateless-per-process and non-root with healthchecks. For a
platform like Cloud Run: build the backend image, honor its `PORT` (currently
fixed at 8004 — parameterize when needed), set `ALLOWED_ORIGINS` and LLM keys as
service env vars, and front the static assets from the frontend image or a CDN.
Real multi-instance scaling still requires the state externalization noted above.
