"""Data quality metrics, reports, and flagged listings REST endpoints."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.security import verify_api_key
from backend.app.database.session import get_db
from backend.app.repositories.listing_repo import ListingRepository
from backend.app.repositories.quality_repo import QualityRepository
from backend.app.schemas.quality import DataQualityResponse, DataQualitySummary
from backend.app.services.quality_service import QualityService

router = APIRouter(
    prefix="/data-quality",
    tags=["Data Quality"],
    dependencies=[Depends(verify_api_key)],
)


@router.get("", response_model=DataQualityResponse)
async def get_data_quality(
    quality_flag: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> DataQualityResponse:
    q_service = QualityService()
    q_repo = QualityRepository()
    l_repo = ListingRepository()

    live = await q_service.compute_live_summary(db)
    latest_report = await q_repo.get_latest(db)

    if quality_flag:
        flagged, total = await l_repo.query_listings(
            db, quality_flag=quality_flag, page=page, page_size=page_size
        )
    else:
        all_rows, _ = await l_repo.query_listings(db, page=1, page_size=500)
        flagged_all = [r for r in all_rows if r.quality_flags]
        total = len(flagged_all)
        start = (page - 1) * page_size
        flagged = flagged_all[start : start + page_size]

    return DataQualityResponse(
        live_summary=DataQualitySummary(**live),
        latest_report=latest_report,
        flagged_listings=flagged,
        flagged_total=total,
    )
