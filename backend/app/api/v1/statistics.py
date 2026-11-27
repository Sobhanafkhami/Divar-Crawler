"""Dashboard statistics REST endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.deps import get_worker_manager
from backend.app.core.security import verify_api_key
from backend.app.crawler.scheduler.worker import CrawlerWorkerManager
from backend.app.database.session import get_db
from backend.app.schemas.statistics import StatisticsResponse
from backend.app.services.statistics_service import StatisticsService

router = APIRouter(
    prefix="/statistics",
    tags=["Statistics"],
    dependencies=[Depends(verify_api_key)],
)


@router.get("", response_model=StatisticsResponse)
async def get_statistics(
    db: AsyncSession = Depends(get_db),
    worker: CrawlerWorkerManager = Depends(get_worker_manager),
) -> StatisticsResponse:
    res = await StatisticsService().get_dashboard_statistics(
        db, active_worker_status=worker.active_state_label()
    )
    return StatisticsResponse(**res)
