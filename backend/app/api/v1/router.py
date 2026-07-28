from fastapi import APIRouter

from app.api.v1.endpoints import agents, discovery, library, vector

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(discovery.router)
api_router.include_router(agents.router)
api_router.include_router(library.router)
api_router.include_router(vector.router)
