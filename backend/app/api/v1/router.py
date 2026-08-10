from fastapi import APIRouter

from app.api.v1.endpoints import (
    agents,
    authors,
    blueprints,
    collections,
    discovery,
    orchestrator,
    paper_sections,
    storm,
    writing,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(discovery.router)
api_router.include_router(agents.router)
api_router.include_router(authors.router)
api_router.include_router(blueprints.router)
api_router.include_router(writing.router)
api_router.include_router(collections.router)
api_router.include_router(orchestrator.router)
api_router.include_router(storm.router)
api_router.include_router(paper_sections.router)
