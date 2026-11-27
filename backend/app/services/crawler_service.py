"""Crawler orchestration service connecting FastAPI endpoints with CrawlerWorkerManager."""

from __future__ import annotations

from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.exceptions import ResourceNotFoundError
from backend.app.crawler.base import CrawlConfig
from backend.app.crawler.scheduler.worker import CrawlerWorkerManager
from backend.app.repositories.job_repo import JobRepository


class CrawlerService:
    """High-level crawler service used by API routes."""

    def __init__(self, worker: CrawlerWorkerManager) -> None:
        self.worker = worker
        self.job_repo = JobRepository()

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
