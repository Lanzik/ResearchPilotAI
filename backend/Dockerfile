# syntax=docker/dockerfile:1

# ---- builder: resolve dependencies into a venv with uv ----
FROM python:3.13-slim AS builder

# uv provides fast, reproducible installs from uv.lock
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv

WORKDIR /app

# Dependency layer — cached unless pyproject/lock change.
# --no-install-project: we run the app from source (no build backend needed).
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# ---- runtime: slim image with only the venv + app source ----
FROM python:3.13-slim AS runtime

# Non-root user with a writable home (some deps, e.g. CrewAI/chromadb, write
# storage under $HOME at import time).
RUN groupadd -r app && useradd -r -g app -m -d /home/app app

WORKDIR /app

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HOME=/home/app \
    CREWAI_STORAGE_DIR=/home/app/.crewai

COPY --from=builder --chown=app:app /app/.venv /app/.venv
COPY --chown=app:app app ./app

RUN mkdir -p /home/app/.crewai && chown -R app:app /home/app

USER app

EXPOSE 8004

# NOTE: single worker only. In-memory stores are process-local, so scaling
# past one worker/replica is deliberately deferred (see docs/DEPLOYMENT.md).
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8004/health', timeout=2).status==200 else 1)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8004", "--workers", "1"]
