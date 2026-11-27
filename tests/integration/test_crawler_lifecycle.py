"""Integration tests for background collection job lifecycle (start, pause, resume, stop)."""

import asyncio
from pathlib import Path

import pytest

from backend.app.crawler.base import CrawlConfig
from backend.app.crawler.scheduler.worker import CrawlerWorkerManager
from backend.app.repositories.job_repo import JobRepository
from backend.app.repositories.quality_repo import QualityRepository

V1_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "divar_ssr"


@pytest.mark.asyncio
async def test_crawler_job_complete_lifecycle_and_quality_report(test_db_factory) -> None:
    worker = CrawlerWorkerManager(test_db_factory)
    job_repo = JobRepository()
    qual_repo = QualityRepository()

    cfg = CrawlConfig(
        adapter="divar_fixture",
        limit=50,
        max_pages=5,
        request_delay_sec=2.5,
        mode="initial",
        fixture_dir=str(V1_DIR),
    )
    job_id = await worker.start_job(cfg)
    await worker.wait_for_current(timeout=15.0)

    async with test_db_factory() as session:
        job = await job_repo.get_job(session, job_id)
        assert job is not None
        assert job.status == "completed"
        assert job.records_discovered == 12
        assert job.records_processed == 12
        assert job.records_saved + job.records_rejected == 12
        assert job.pages_fetched == 3  # page 1 (8), page 2 (4), page 3 (empty SSR shell stop)

        report = await qual_repo.get_latest(session)
        assert report is not None
        assert report.job_id == job_id
        assert report.total_records == 12
        assert report.duplicate_listing_count >= 1
        assert report.missing_price_count >= 1
        assert report.ambiguous_currency_count >= 1


@pytest.mark.asyncio
async def test_crawler_pause_resume_stop_controls(test_db_factory) -> None:
    worker = CrawlerWorkerManager(test_db_factory)
    job_repo = JobRepository()

    cfg = CrawlConfig(
        adapter="divar_fixture",
        limit=12,
        max_pages=5,
        request_delay_sec=2.5,
        mode="initial",
        fixture_dir=str(V1_DIR),
    )
    job_id = await worker.start_job(cfg)
    await asyncio.sleep(0.15)
    await worker.pause_job()
    assert worker.active_state_label() == "paused"

    await asyncio.sleep(0.1)
    await worker.resume_job()
    assert worker.active_state_label() == "running"

    await asyncio.sleep(0.1)
    await worker.stop_job()
    await worker.wait_for_current(timeout=10.0)

    async with test_db_factory() as session:
        job = await job_repo.get_job(session, job_id)
        assert job is not None
        assert job.status in {"stopped", "completed"}
