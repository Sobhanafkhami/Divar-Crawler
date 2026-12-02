"""Crawler orchestration service connecting FastAPI endpoints with CrawlerWorkerManager."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.exceptions import ResourceNotFoundError
from backend.app.crawler.base import CrawlConfig
from backend.app.crawler.scheduler.auto_scheduler import (
    compute_next_run_at,
    ensure_utc,
    format_in_timezone,
    sync_schedule_last_job_status,
)
from backend.app.crawler.scheduler.worker import CrawlerWorkerManager
from backend.app.models.crawler_schedule import CrawlerSchedule
from backend.app.repositories.job_repo import JobRepository
from backend.app.repositories.schedule_repo import ScheduleRepository
from backend.app.schemas.crawler import CrawlerScheduleUpdateRequest


class CrawlerService:
    """High-level crawler service used by API routes."""

    def __init__(self, worker: CrawlerWorkerManager) -> None:
        self.worker = worker
        self.job_repo = JobRepository()
        self.schedule_repo = ScheduleRepository()

    async def start(self, session: AsyncSession, config: CrawlConfig) -> dict:
        job_id = await self.worker.start_job(config)
        job = await self.job_repo.get_job(session, job_id)
        return {"job": job, "message": f"Started collection job {job_id}."}

    async def pause(self) -> dict:
        job_id = await self.worker.pause_job()
        return {"job_id": job_id, "status": "paused", "message": f"Paused job {job_id}."}

    async def resume(self) -> dict:
        job_id = await self.worker.resume_job()
        return {"job_id": job_id, "status": "running", "message": f"Resumed job {job_id}."}

    async def stop(self) -> dict:
        job_id = await self.worker.stop_job()
        return {"job_id": job_id, "status": "stopping", "message": f"Stopping job {job_id}."}

    async def get_status(self, session: AsyncSession) -> dict:
        active_id = self.worker.active_job_id
        job = (
            await self.job_repo.get_job(session, active_id)
            if active_id
            else await self.job_repo.get_latest_job(session)
        )
        logs = (
            await self.job_repo.list_logs(session, job.job_id, limit=50)
            if job
            else []
        )
        return {
            "is_running": self.worker.is_running,
            "worker_state": self.worker.active_state_label()
            or (job.status if job else "idle"),
            "active_job": job,
            "recent_logs": logs,
        }

    async def list_jobs(
        self, session: AsyncSession, limit: int = 50, offset: int = 0
    ) -> dict:
        jobs, total = await self.job_repo.list_jobs(session, limit=limit, offset=offset)
        return {"items": jobs, "total": total}

    async def get_job_detail(self, session: AsyncSession, job_id: str) -> dict:
        job = await self.job_repo.get_job(session, job_id)
        if job is None:
            raise ResourceNotFoundError(f"Collection job '{job_id}' not found.")
        logs = await self.job_repo.list_logs(session, job_id, limit=200)
        return {"job": job, "logs": logs}

    @staticmethod
    def _serialize_schedule(
        schedule: CrawlerSchedule, message: Optional[str] = None
    ) -> dict:
        now_utc = datetime.now(timezone.utc)
        tz_name = schedule.timezone or "Asia/Tehran"
        return {
            "name": schedule.name,
            "enabled": schedule.enabled,
            "schedule_type": schedule.schedule_type,
            "interval_minutes": schedule.interval_minutes,
            "daily_hours": list(schedule.daily_hours or []),
            "timezone": tz_name,
            "crawl_config": dict(schedule.crawl_config_json or {}),
            "pause_on_restricted": schedule.pause_on_restricted,
            "last_run_at": ensure_utc(schedule.last_run_at),
            "next_run_at": ensure_utc(schedule.next_run_at),
            "last_run_tehran": format_in_timezone(schedule.last_run_at, tz_name),
            "next_run_tehran": format_in_timezone(schedule.next_run_at, tz_name),
            "last_job_id": schedule.last_job_id,
            "last_status": schedule.last_status,
            "last_error": schedule.last_error,
            "updated_at": ensure_utc(schedule.updated_at) or now_utc,
            "server_time_utc": now_utc,
            "server_time_tehran": format_in_timezone(now_utc, tz_name) or now_utc.isoformat(),
            "message": message,
        }

    async def get_schedule(self, session: AsyncSession) -> dict:
        schedule = await self.schedule_repo.get_or_create_default(session)
        schedule = await sync_schedule_last_job_status(
            session,
            schedule,
            job_repo=self.job_repo,
            schedule_repo=self.schedule_repo,
        )
        return self._serialize_schedule(schedule)

    async def update_schedule(
        self, session: AsyncSession, payload: CrawlerScheduleUpdateRequest
    ) -> dict:
        schedule = await self.schedule_repo.get_or_create_default(session)
        now_utc = datetime.now(timezone.utc)
        next_run_at = compute_next_run_at(
            enabled=payload.enabled,
            schedule_type=payload.schedule_type,
            interval_minutes=payload.interval_minutes,
            daily_hours=payload.daily_hours,
            tz_name=payload.timezone,
            now_utc=now_utc,
        )
        updated = await self.schedule_repo.save_settings(
            session,
            schedule,
            enabled=payload.enabled,
            schedule_type=payload.schedule_type,
            interval_minutes=payload.interval_minutes,
            daily_hours=payload.daily_hours,
            timezone_name=payload.timezone,
            pause_on_restricted=payload.pause_on_restricted,
            crawl_config_json=payload.crawl_config.model_dump(),
            next_run_at=next_run_at,
        )
        msg = (
            f"Auto-scheduler enabled. Next run: {format_in_timezone(next_run_at, payload.timezone)} ({payload.timezone})."
            if payload.enabled
            else "Auto-scheduler saved and disabled."
        )
        return self._serialize_schedule(updated, message=msg)
