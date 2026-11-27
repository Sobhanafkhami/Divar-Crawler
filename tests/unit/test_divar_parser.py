"""Unit tests for DivarParser and offline DivarFixtureAdapter."""

from pathlib import Path

import pytest

from backend.app.crawler.adapters.divar_fixture import DivarFixtureAdapter
from backend.app.crawler.base import CrawlConfig
from backend.app.crawler.parsers.divar_parser import DivarParser

FIXTURE_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "divar_ssr"


def test_parse_browse_page_and_empty_shell() -> None:
    parser = DivarParser()
    html_p1 = (FIXTURE_DIR / "browse_page_1.html").read_text(encoding="utf-8")
    res1 = parser.parse_browse_page(html_p1, page_number=1, page_url="https://divar.ir/s/tehran/buy-apartment")
    assert len(res1.refs) == 8
    assert res1.refs[0].listing_id == "fixTok01"
    assert res1.has_next_page is True
    assert res1.is_empty_ssr_shell is False

    html_p3 = (FIXTURE_DIR / "browse_page_3.html").read_text(encoding="utf-8")
    res3 = parser.parse_browse_page(html_p3, page_number=3, page_url="https://divar.ir/s/tehran/buy-apartment?page=2")
    assert res3.refs == []
    assert res3.is_empty_ssr_shell is True
    assert res3.has_next_page is False


def test_parse_detail_page_extracts_modal_features_and_map() -> None:
    parser = DivarParser()
    html = (FIXTURE_DIR / "details" / "fixTok01.html").read_text(encoding="utf-8")
    rec = parser.parse_detail_page(html, source_url="https://divar.ir/v/fixTok01")
    assert rec.listing_id == "fixTok01"
    assert rec.neighborhood_raw == "نیاوران"
    assert rec.neighborhood_slug == "niavaran"
    assert rec.area_raw == "۱۴۵"
    assert rec.bedrooms_raw == "۳"
    assert rec.construction_year_raw == "۱۴۰۲"
    assert rec.floor_raw == "۴ از ۶"
    assert rec.elevator is True
    assert rec.parking is True
    assert rec.storage is True
    assert rec.balcony is True
    assert rec.geo_precision == "fuzzy"
    assert rec.geo_radius_m == 500
    assert rec.published_at is not None


@pytest.mark.asyncio
async def test_fixture_adapter_discover_and_fetch_detail() -> None:
    adapter = DivarFixtureAdapter(fixture_dir=FIXTURE_DIR)
    cfg = CrawlConfig(adapter="divar_fixture", request_delay_sec=2.5)
    page1 = await adapter.discover_page(cfg, 1)
    assert len(page1.refs) == 8
    detail = await adapter.fetch_detail(page1.refs[1], cfg)
    assert detail.listing_id == "fixTok02"
    assert detail.neighborhood_raw == "سعادت‌آباد"
    assert detail.balcony is False
