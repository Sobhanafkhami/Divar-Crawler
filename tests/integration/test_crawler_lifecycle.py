"""Integration tests for background collection job lifecycle (start, pause, resume, stop)."""

import asyncio
from pathlib import Path

import pytest

from backend.app.crawler.base import CrawlConfig, DiscoveredListingRef, EmptySSRShellError, PageFetchResult, SourceAdapter
from backend.app.crawler.engine import CrawlerEngine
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


@pytest.mark.asyncio
async def test_engine_stops_cleanly_on_detail_empty_ssr_shell_without_ghost_records() -> None:
    class _ThrottleAdapter(SourceAdapter):
        adapter_name = "throttle_test"
        source_code = "divar"

        async def discover_page(self, config: CrawlConfig, page_number: int) -> PageFetchResult:
            return PageFetchResult(
                page_number=1,
                page_url="https://divar.ir/s/tehran/buy-apartment",
                refs=[
                    DiscoveredListingRef("tokA", "https://divar.ir/v/tokA"),
                    DiscoveredListingRef("tokB", "https://divar.ir/v/tokB"),
                ],
                has_next_page=True,
            )

        async def fetch_detail(self, ref: DiscoveredListingRef, config: CrawlConfig):
            raise EmptySSRShellError(f"Empty SPA shell for {ref.listing_id}")

    saved_calls = 0

    async def on_record(_rec) -> str:
        nonlocal saved_calls
        saved_calls += 1
        return "saved"

    engine = CrawlerEngine(
        adapter=_ThrottleAdapter(),
        config=CrawlConfig(adapter="divar_public_ssr", limit=10, max_pages=3, request_delay_sec=2.5),
        on_record=on_record,
    )
    stats = await engine.run()
    assert saved_calls == 0
    assert stats.records_processed == 0
    assert stats.status == "stopped_restricted"
    assert "SPA shell" in (stats.stop_reason or "")


@pytest.mark.asyncio
async def test_select_all_22_districts_includes_unmapped_neighborhoods(test_db_factory) -> None:
    worker = CrawlerWorkerManager(test_db_factory)
    job_repo = JobRepository()
    cfg = CrawlConfig(
        adapter="divar_fixture",
        districts=list(range(1, 23)),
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
        assert job.records_processed == 12  # Includes fixTok12 ('محله نمونه ناشناخته')
