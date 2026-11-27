"""Tehran neighborhoods and coverage REST endpoints."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.security import verify_api_key
from backend.app.database.session import get_db
from backend.app.repositories.neighborhood_repo import NeighborhoodRepository
from backend.app.schemas.neighborhood import NeighborhoodListResponse

router = APIRouter(
    prefix="/neighborhoods",
    tags=["Neighborhoods"],
    dependencies=[Depends(verify_api_key)],
)


@router.get("", response_model=NeighborhoodListResponse)
async def list_neighborhoods(
    district: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    only_with_listings: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
) -> NeighborhoodListResponse:
    items = await NeighborhoodRepository().query_with_stats(
        db,
        district=district,
        search=search,
        only_with_listings=only_with_listings,
    )
    return NeighborhoodListResponse(items=items, total=len(items))
