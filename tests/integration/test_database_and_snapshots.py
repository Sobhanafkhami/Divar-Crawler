"""Integration tests for PostgreSQL/SQLite persistence, deduplication, and historical snapshots."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from backend.app.crawler.adapters.divar_fixture import DivarFixtureAdapter
from backend.app.crawler.base import CrawlConfig
from backend.app.crawler.pipelines.location import LocationResolver
from backend.app.crawler.pipelines.processor import ListingProcessor
from backend.app.repositories.listing_repo import ListingRepository
from backend.app.repositories.neighborhood_repo import NeighborhoodRepository
from backend.app.repositories.snapshot_repo import SnapshotRepository

V1_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "divar_ssr"
V2_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "divar_ssr_v2"


@pytest.mark.asyncio
async def test_snapshot_history_preserves_price_and_attribute_changes(test_db_factory) -> None:
    listing_repo = ListingRepository()
    snap_repo = SnapshotRepository()
    nb_repo = NeighborhoodRepository()

    async with test_db_factory() as session:
        nbs = await nb_repo.list_all(session)
        processor = ListingProcessor(location_resolver=LocationResolver(nbs))

        adapter_v1 = DivarFixtureAdapter(V1_DIR)
        cfg = CrawlConfig(adapter="divar_fixture", request_delay_sec=2.5)
        page1 = await adapter_v1.discover_page(cfg, 1)
        raw_v1 = await adapter_v1.fetch_detail(page1.refs[0], cfg)
        t1 = datetime(2026, 11, 25, 10, 0, tzinfo=timezone.utc)
        proc_v1 = processor.process(raw_v1, observed_at=t1)
        saved, outcome1 = await listing_repo.upsert_with_snapshot(session, proc_v1, job_id=None)
        assert outcome1 == "saved"
        assert saved.collected_at.replace(tzinfo=None) == t1.replace(tzinfo=None)

        # Observe same listing later in v2 fixture with updated price & bedroom count
        adapter_v2 = DivarFixtureAdapter(V2_DIR)
        page1_v2 = await adapter_v2.discover_page(cfg, 1)
        raw_v2 = await adapter_v2.fetch_detail(page1_v2.refs[0], cfg)
        t2 = t1 + timedelta(days=2)
        proc_v2 = processor.process(raw_v2, observed_at=t2)
        updated, outcome2 = await listing_repo.upsert_with_snapshot(session, proc_v2, job_id=None)
        assert outcome2 == "updated"
        assert updated.observation_count == 2
        assert updated.collected_at.replace(tzinfo=None) == t1.replace(tzinfo=None)
        assert updated.last_seen_at.replace(tzinfo=None) == t2.replace(tzinfo=None)
        assert updated.price_amount == 30_450_000_000

        snaps = await snap_repo.list_for_listing(session, "fixTok01")
        assert len(snaps) == 2
        latest_snap = snaps[0]
        initial_snap = snaps[1]
        assert initial_snap.price_amount == 29_000_000_000
        assert latest_snap.price_amount == 30_450_000_000
        assert latest_snap.price_changed is True
        assert latest_snap.price_delta == 1_450_000_000
        assert latest_snap.attributes_changed is True
        assert "bedrooms" in latest_snap.changed_fields
        assert "price_amount" in latest_snap.changed_fields


@pytest.mark.asyncio
async def test_duplicate_listing_flagged_in_database(test_db_factory) -> None:
    listing_repo = ListingRepository()
    nb_repo = NeighborhoodRepository()

    async with test_db_factory() as session:
        nbs = await nb_repo.list_all(session)
        processor = ListingProcessor(location_resolver=LocationResolver(nbs))
        adapter = DivarFixtureAdapter(V1_DIR)
        cfg = CrawlConfig(adapter="divar_fixture", request_delay_sec=2.5)

        p1 = await adapter.discover_page(cfg, 1)
        p2 = await adapter.discover_page(cfg, 2)
        raw_orig = await adapter.fetch_detail(p1.refs[0], cfg)  # fixTok01
        raw_dup = await adapter.fetch_detail(p2.refs[0], cfg)   # fixTok09

        await listing_repo.upsert_with_snapshot(session, processor.process(raw_orig), job_id=None)
        dup_row, outcome = await listing_repo.upsert_with_snapshot(
            session, processor.process(raw_dup), job_id=None
        )
        assert outcome == "rejected"
        assert dup_row.is_duplicate is True
        assert dup_row.duplicate_of_listing_id == "fixTok01"
        assert "duplicate_listing" in dup_row.quality_flags
