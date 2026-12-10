"""Crawler job lifecycle REST endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.deps import get_worker_manager
from backend.app.core.security import verify_api_key
from backend.app.crawler.base import CrawlConfig
from backend.app.crawler.scheduler.worker import CrawlerWorkerManager
from backend.app.database.session import get_db
from backend.app.schemas.crawler import (
    CrawlerActionResponse,
    CrawlerJobDetailResponse,
    CrawlerJobListResponse,
    CrawlerScheduleResponse,
    CrawlerScheduleUpdateRequest,
    CrawlerStartRequest,
    CrawlerStartResponse,
    CrawlerStatusResponse,
)
from backend.app.services.crawler_service import CrawlerService

router = APIRouter(
    prefix="/crawler",
    tags=["Crawler"],
    dependencies=[Depends(verify_api_key)],
)


@router.post(
    "/start",
    response_model=CrawlerStartResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def start_crawler(
    payload: CrawlerStartRequest,
    db: AsyncSession = Depends(get_db),
    worker: CrawlerWorkerManager = Depends(get_worker_manager),
) -> CrawlerStartResponse:
    service = CrawlerService(worker)
    cfg = CrawlConfig(
        adapter=payload.adapter,
        category=payload.category,
        city=payload.city,
        districts=payload.districts,
        neighborhoods=payload.neighborhoods,
        limit=payload.limit,
        max_pages=payload.max_pages,
        request_delay_sec=payload.request_delay_sec,
        mode=payload.mode,
        stop_on_seen_threshold=payload.stop_on_seen_threshold,
        fixture_dir=payload.fixture_dir,
        collect_phone_numbers=payload.collect_phone_numbers,
        max_contact_fetches=payload.max_contact_fetches,
        contact_delay_sec=payload.contact_delay_sec,
    )
    res = await service.start(db, cfg)
    return CrawlerStartResponse(**res)


@router.post("/pause", response_model=CrawlerActionResponse)
async def pause_crawler(
    worker: CrawlerWorkerManager = Depends(get_worker_manager),
) -> CrawlerActionResponse:
    res = await CrawlerService(worker).pause()
    return CrawlerActionResponse(**res)


@router.post("/resume", response_model=CrawlerActionResponse)
async def resume_crawler(
    worker: CrawlerWorkerManager = Depends(get_worker_manager),
) -> CrawlerActionResponse:
    res = await CrawlerService(worker).resume()
    return CrawlerActionResponse(**res)


@router.post("/stop", response_model=CrawlerActionResponse)
async def stop_crawler(
    worker: CrawlerWorkerManager = Depends(get_worker_manager),
) -> CrawlerActionResponse:
    res = await CrawlerService(worker).stop()
    return CrawlerActionResponse(**res)


@router.get("/status", response_model=CrawlerStatusResponse)
async def crawler_status(
    db: AsyncSession = Depends(get_db),
    worker: CrawlerWorkerManager = Depends(get_worker_manager),
) -> CrawlerStatusResponse:
    res = await CrawlerService(worker).get_status(db)
    return CrawlerStatusResponse(**res)


@router.get("/jobs", response_model=CrawlerJobListResponse)
async def list_jobs(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    worker: CrawlerWorkerManager = Depends(get_worker_manager),
) -> CrawlerJobListResponse:
    res = await CrawlerService(worker).list_jobs(db, limit=limit, offset=offset)
    return CrawlerJobListResponse(**res)


@router.get("/jobs/{job_id}", response_model=CrawlerJobDetailResponse)
async def get_job_detail(
    job_id: str,
    db: AsyncSession = Depends(get_db),
    worker: CrawlerWorkerManager = Depends(get_worker_manager),
) -> CrawlerJobDetailResponse:
    res = await CrawlerService(worker).get_job_detail(db, job_id)
    return CrawlerJobDetailResponse(**res)


@router.get("/schedule", response_model=CrawlerScheduleResponse)
async def get_crawler_schedule(
    db: AsyncSession = Depends(get_db),
    worker: CrawlerWorkerManager = Depends(get_worker_manager),
) -> CrawlerScheduleResponse:
    res = await CrawlerService(worker).get_schedule(db)
    return CrawlerScheduleResponse(**res)


@router.put("/schedule", response_model=CrawlerScheduleResponse)
async def update_crawler_schedule(
    payload: CrawlerScheduleUpdateRequest,
    db: AsyncSession = Depends(get_db),
    worker: CrawlerWorkerManager = Depends(get_worker_manager),
) -> CrawlerScheduleResponse:
    res = await CrawlerService(worker).update_schedule(db, payload)
    return CrawlerScheduleResponse(**res)
