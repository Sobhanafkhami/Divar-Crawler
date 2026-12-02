"""Repository for persisting and updating crawler schedule state."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models.crawler_schedule import CrawlerSchedule


class ScheduleRepository:
    """Manages singleton persisted auto-schedule configuration in PostgreSQL/SQLite."""

    DEFAULT_NAME = "default"

    async def get_or_create_default(self, session: AsyncSession) -> CrawlerSchedule:
        stmt = select(CrawlerSchedule).where(CrawlerSchedule.name == self.DEFAULT_NAME)
        existing = (await session.execute(stmt)).scalar_one_or_none()
        if existing is not None:
            return existing

        schedule = CrawlerSchedule(name=self.DEFAULT_NAME)
        session.add(schedule)
        try:
            await session.commit()
            await session.refresh(schedule)
            return schedule
        except IntegrityError:
            await session.rollback()
            existing = (await session.execute(stmt)).scalar_one()
            return existing

    async def save_settings(
        self,
        session: AsyncSession,
        schedule: CrawlerSchedule,
        *,
        enabled: bool,
        schedule_type: str,
        interval_minutes: int,
        daily_hours: list[str],
        timezone_name: str,
        pause_on_restricted: bool,
        crawl_config_json: dict[str, Any],
        next_run_at: Optional[datetime],
    ) -> CrawlerSchedule:
        schedule.enabled = enabled
        schedule.schedule_type = schedule_type
        schedule.interval_minutes = interval_minutes
        schedule.daily_hours = list(daily_hours)
        schedule.timezone = timezone_name
        schedule.pause_on_restricted = pause_on_restricted
        schedule.crawl_config_json = dict(crawl_config_json)
        schedule.next_run_at = next_run_at
        if enabled:
            schedule.last_error = None
        schedule.updated_at = datetime.now(timezone.utc)
        await session.commit()
        await session.refresh(schedule)
        return schedule

    async def record_run_started(
        self,
        session: AsyncSession,
        schedule: CrawlerSchedule,
        *,
        job_id: str,
        run_at: datetime,
        next_run_at: Optional[datetime],
    ) -> CrawlerSchedule:
        schedule.last_run_at = run_at
        schedule.last_job_id = job_id
        schedule.last_status = "running"
        schedule.last_error = None
        schedule.next_run_at = next_run_at
        schedule.updated_at = datetime.now(timezone.utc)
        await session.commit()
        await session.refresh(schedule)
        return schedule

    async def record_status(
        self,
        session: AsyncSession,
        schedule: CrawlerSchedule,
        *,
        last_status: str,
        last_error: Optional[str] = None,
        disable_schedule: bool = False,
    ) -> CrawlerSchedule:
        schedule.last_status = last_status
        schedule.last_error = last_error
        if disable_schedule:
            schedule.enabled = False
            schedule.next_run_at = None
        schedule.updated_at = datetime.now(timezone.utc)
        await session.commit()
        await session.refresh(schedule)
        return schedule
