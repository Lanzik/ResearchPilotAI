from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router

# Sensible defaults for local dev (frontend dev server + API self-origin).
_DEFAULT_ALLOWED_ORIGINS = (
    "http://localhost:3006",
    "http://127.0.0.1:3006",
    "http://localhost:8004",
)


def _load_env_file() -> None:
    """Load backend/.env into os.environ without overriding existing vars."""
    env_path = Path(__file__).resolve().parents[1] / ".env"
    if not env_path.is_file():
        return
    try:
        for raw in env_path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value
    except OSError:
        return


_load_env_file()


def _allowed_origins() -> list[str]:
    """CORS origins from ALLOWED_ORIGINS (comma-separated), else dev defaults."""
    raw = os.getenv("ALLOWED_ORIGINS", "").strip()
    if raw:
        return [origin.strip() for origin in raw.split(",") if origin.strip()]
    return list(_DEFAULT_ALLOWED_ORIGINS)


def create_app() -> FastAPI:
    app = FastAPI(
        title="ResearchPilot STORM Perspectives",
        description=(
            "Stanford STORM-style multi-perspective research planning with "
            "grounded expert interviews and academic paper discovery."
        ),
        version="0.4.0",
    )

    # No cookie/credential auth yet, so credentials stay off. This also avoids
    # the invalid wildcard-origin + credentials combination browsers reject.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_allowed_origins(),
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
