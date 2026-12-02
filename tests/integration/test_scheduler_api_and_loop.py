"""Integration tests for /api/v1/crawler/schedule and CrawlerAutoScheduler execution loop."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import update

from backend.app.crawler.base import CrawlConfig
from backend.app.crawler.scheduler.auto_scheduler import (
    CrawlerAutoScheduler,
    ensure_utc,
)
from backend.app.crawler.scheduler.worker import CrawlerWorkerManager
from backend.app.models.crawler_schedule import CrawlerSchedule
from backend.app.repositories.job_repo import JobRepository
from backend.app.repositories.schedule_repo import ScheduleRepository

V1_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "divar_ssr"


@pytest.mark.asyncio
async def test_schedule_rest_endpoints_persistence_and_auth(api_client, monkeypatch) -> None:
    from backend.app.core.config import get_settings

    client, _worker = api_client

    # Default schedule auto-created & disabled
    r_get = await client.get("/api/v1/crawler/schedule")
    assert r_get.status_code == 200
    data = r_get.json()
    assert data["enabled"] is False
    assert data["schedule_type"] == "interval"
    assert data["interval_minutes"] == 120
    assert data["timezone"] == "Asia/Tehran"
    assert "+03:30" in data["server_time_tehran"]

    # Reject interval below 10 min floor
    r_bad_interval = await client.put(
        "/api/v1/crawler/schedule",
        json={"enabled": True, "schedule_type": "interval", "interval_minutes": 5},
    )
    assert r_bad_interval.status_code == 422

    # Reject compliance delay floor violation
    r_bad_delay = await client.put(
        "/api/v1/crawler/schedule",
        json={
            "enabled": True,
            "schedule_type": "interval",
            "interval_minutes": 60,
            "crawl_config": {"request_delay_sec": 1.0},
        },
    )
    assert r_bad_delay.status_code == 422

    # Reject invalid daily hours
    r_bad_hours = await client.put(
        "/api/v1/crawler/schedule",
        json={
            "enabled": True,
            "schedule_type": "daily_hours",
            "daily_hours": ["99:00"],
        },
    )
    assert r_bad_hours.status_code == 422

    # Valid PUT updates schedule and calculates next_run_at
    r_put = await client.put(
        "/api/v1/crawler/schedule",
        json={
            "enabled": True,
            "schedule_type": "daily_hours",
            "interval_minutes": 90,
            "daily_hours": ["20:00", "8:00"],
            "timezone": "Asia/Tehran",
            "pause_on_restricted": True,
            "crawl_config": {
                "adapter": "divar_fixture",
                "districts": [1, 2],
                "limit": 12,
                "max_pages": 3,
                "request_delay_sec": 2.5,
                "mode": "incremental",
                "fixture_dir": str(V1_DIR),
            },
        },
    )
    assert r_put.status_code == 200
    updated = r_put.json()
    assert updated["enabled"] is True
    assert updated["schedule_type"] == "daily_hours"
    assert updated["daily_hours"] == ["08:00", "20:00"]
    assert updated["next_run_at"] is not None
    assert updated["next_run_tehran"] is not None
    assert updated["crawl_config"]["districts"] == [1, 2]

    # Re-GET verifies DB persistence
    r_get2 = await client.get("/api/v1/crawler/schedule")
    assert r_get2.status_code == 200
    assert r_get2.json()["enabled"] is True
    assert r_get2.json()["daily_hours"] == ["08:00", "20:00"]

    # Auth protection with X-API-Key
    monkeypatch.setenv("API_KEY", "sched-secret-key")
    get_settings.cache_clear()
    try:
        assert (await client.get("/api/v1/crawler/schedule")).status_code == 401
        assert (
            await client.get(
                "/api/v1/crawler/schedule", headers={"X-API-Key": "sched-secret-key"}
            )
        ).status_code == 200
    finally:
        monkeypatch.delenv("API_KEY", raising=False)
        get_settings.cache_clear()


@pytest.mark.asyncio
async def test_auto_scheduler_tick_execution_and_no_overlap(test_db_factory) -> None:
    worker = CrawlerWorkerManager(test_db_factory)
    scheduler = CrawlerAutoScheduler(test_db_factory, worker, tick_interval_sec=0.1)
    sched_repo = ScheduleRepository()
    job_repo = JobRepository()

    # 1. Disabled schedule skips
    assert await scheduler.tick() == "disabled"

    # 2. Enable schedule with next_run in future -> not_due
    now = datetime.now(timezone.utc)
    async with test_db_factory() as session:
        sched = await sched_repo.get_or_create_default(session)
        await sched_repo.save_settings(
            session,
            sched,
            enabled=True,
            schedule_type="interval",
            interval_minutes=60,
            daily_hours=["08:00"],
            timezone_name="Asia/Tehran",
            pause_on_restricted=True,
            crawl_config_json={
                "adapter": "divar_fixture",
                "limit": 12,
                "max_pages": 5,
                "request_delay_sec": 2.5,
                "mode": "initial",
                "fixture_dir": str(V1_DIR),
            },
            next_run_at=now + timedelta(minutes=30),
        )

    assert await scheduler.tick(now_utc=now) == "not_due"

    # 3. Simulate worker already running while schedule becomes due -> skipped_busy (no overlap!)
    manual_cfg = CrawlConfig(
        adapter="divar_fixture",
        limit=12,
        max_pages=5,
        request_delay_sec=2.5,
        mode="initial",
        fixture_dir=str(V1_DIR),
    )
    manual_job_id = await worker.start_job(manual_cfg)
    assert worker.is_running is True

    due_time = now + timedelta(minutes=31)
    assert await scheduler.tick(now_utc=due_time) == "skipped_busy"
    assert worker.active_job_id == manual_job_id

    await worker.wait_for_current(timeout=15.0)

    # 4. Now worker is idle and next_run_at is still in past -> scheduler launches job cleanly
    assert await scheduler.tick(now_utc=due_time + timedelta(seconds=5)) == "started"
    scheduled_job_id = worker.active_job_id
    assert scheduled_job_id is not None
    assert scheduled_job_id != manual_job_id

    await worker.wait_for_current(timeout=15.0)

    # 5. Next tick syncs completed status & persists next_run_at in the future
    assert await scheduler.tick(now_utc=due_time + timedelta(seconds=20)) == "not_due"

    async with test_db_factory() as session:
        sched = await sched_repo.get_or_create_default(session)
        assert sched.last_job_id == scheduled_job_id
        assert sched.last_status == "completed"
        assert sched.last_run_at is not None
        assert ensure_utc(sched.next_run_at) > due_time

        job = await job_repo.get_job(session, scheduled_job_id)
        assert job is not None
        assert job.status == "completed"

    # 6. Auto-disable safety check when last scheduled job finishes stopped_restricted
    async with test_db_factory() as session:
        await job_repo.set_status(
            session, scheduled_job_id, "stopped_restricted", "HTTP 429 rate limited"
        )
        await session.execute(
            update(CrawlerSchedule)
            .where(CrawlerSchedule.name == "default")
            .values(last_status="running")
        )
        await session.commit()

    assert await scheduler.tick() == "disabled"
    async with test_db_factory() as session:
        sched = await sched_repo.get_or_create_default(session)
        assert sched.enabled is False
        assert sched.last_status == "stopped_restricted"
        assert sched.next_run_at is None
        assert "429" in (sched.last_error or "")

    await worker.shutdown()
