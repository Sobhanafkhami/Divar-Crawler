"""API v1 router aggregation."""

from fastapi import APIRouter

from backend.app.api.v1 import (
    crawler,
    divar_auth,
    export,
    listings,
    neighborhoods,
    quality,
    statistics,
)

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(crawler.router)
api_v1_router.include_router(divar_auth.router)
api_v1_router.include_router(listings.router)
api_v1_router.include_router(statistics.router)
api_v1_router.include_router(quality.router)
api_v1_router.include_router(neighborhoods.router)
api_v1_router.include_router(export.router)
