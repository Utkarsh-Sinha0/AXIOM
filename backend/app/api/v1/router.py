"""
Compatibility API v1 router for legacy import paths.
"""

from fastapi import APIRouter

from app.api.v1.endpoints import results

api_router = APIRouter()

api_router.include_router(
    results.router,
    prefix="/results",
    tags=["results"],
)
