"""Collection job and log repository."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.crawler.base import CrawlRunStats
from backend.app.models.collection_job import CollectionJob
from backend.app.models.collection_log import CollectionLog


class JobRepository:
    """Persists collection jobs, status updates, and structured logs."""

    async def create_job(
        self,
        session: AsyncSession,
        *,
        job_id: str,
        source: str,
        adapter: str,
        mode: str,
        category: str,
        config_json: dict[str, Any],
    ) -> CollectionJob:
        job = CollectionJob(
            job_id=job_id,
            source=source,
            adapter=adapter,
            mode=mode,
            category=category,
            config_json=config_json,
            status="running",
            start_time=datetime.now(timezone.utc),
        )
        session.add(job)
        await session.commit()
        await session.refresh(job)
        return job

    async def get_job(self, session: AsyncSession, job_id: str) -> Optional[CollectionJob]:
        stmt = select(CollectionJob).where(CollectionJob.job_id == job_id)
        return (await session.execute(stmt)).scalar_one_or_none()

    async def get_latest_job(self, session: AsyncSession) -> Optional[CollectionJob]:
        stmt = select(CollectionJob).order_by(CollectionJob.start_time.desc(), CollectionJob.id.desc()).limit(1)
        return (await session.execute(stmt)).scalar_one_or_none()

    async def list_jobs(
        self, session: AsyncSession, limit: int = 50, offset: int = 0
    ) -> tuple[list[CollectionJob], int]:
        total = int((await session.execute(select(func.count()).select_from(CollectionJob))).scalar_one() or 0)
        stmt = (
            select(CollectionJob)
            .order_by(CollectionJob.start_time.desc(), CollectionJob.id.desc())
            .offset(offset)
            .limit(limit)
        )
        rows = list((await session.execute(stmt)).scalars().all())
        return rows, total

    async def update_progress(
        self,
        session: AsyncSession,
        job_id: str,
        stats: CrawlRunStats,
        limit_target: int,
        *,
        finished: bool = False,
    ) -> None:
        job = await self.get_job(session, job_id)
        if job is None:
            return
        job.status = stats.status
        job.stop_reason = stats.stop_reason
        job.pages_fetched = stats.pages_fetched
        job.records_discovered = stats.records_discovered
        job.records_processed = stats.records_processed
        job.records_saved = stats.records_saved
        job.records_updated = stats.records_updated
        job.records_rejected = stats.records_rejected
        job.error_count = stats.error_count
        if limit_target > 0:
            pct = min(100.0, round((stats.records_processed / limit_target) * 100.0, 1))
        else:
            pct = 0.0
        if finished and stats.status == "completed":
            pct = 100.0
        job.progress_percent = pct
        if finished:
            job.end_time = datetime.now(timezone.utc)
        await session.commit()

    async def set_status(
        self, session: AsyncSession, job_id: str, status: str, stop_reason: Optional[str] = None
    ) -> None:
        job = await self.get_job(session, job_id)
        if job is None:
            return
        job.status = status
        if stop_reason is not None:
            job.stop_reason = stop_reason
        if status in {"completed", "stopped", "stopped_restricted", "failed"}:
            job.end_time = datetime.now(timezone.utc)
        await session.commit()

    async def add_log(
        self,
        session: AsyncSession,
        *,
        job_id: str,
        level: str,
        event: str,
        message: str,
        details: Optional[dict[str, Any]] = None,
    ) -> CollectionLog:
        entry = CollectionLog(
            job_id=job_id,
            level=level,
            event=event,
            message=message,
            details_json=details,
        )
        session.add(entry)
        await session.commit()
        return entry

    async def list_logs(
        self, session: AsyncSession, job_id: str, limit: int = 100
    ) -> list[CollectionLog]:
        stmt = (
            select(CollectionLog)
            .where(CollectionLog.job_id == job_id)
            .order_by(CollectionLog.timestamp.desc(), CollectionLog.id.desc())
            .limit(limit)
        )
        return list((await session.execute(stmt)).scalars().all())
