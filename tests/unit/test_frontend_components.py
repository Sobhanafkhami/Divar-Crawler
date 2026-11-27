"""Unit tests verifying Flet 1.1.4 screens, charts, and strict UI/backend separation."""

from __future__ import annotations

import ast
from pathlib import Path

from frontend.app.main import build_shell
from frontend.app.pages.crawler_config import CrawlerConfigPage
from frontend.app.pages.dashboard import DashboardPage
from frontend.app.pages.data_quality import DataQualityPage
from frontend.app.pages.dataset_export import DatasetExportPage
from frontend.app.pages.listings_explorer import ListingsExplorerPage
from frontend.app.pages.live_monitoring import LiveMonitoringPage
from frontend.app.services.api_client import ApiClient
from frontend.app.state.app_state import AppState

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"


def test_frontend_has_zero_backend_imports() -> None:
    """Enforce strict architectural boundary: frontend must never import backend or crawler."""
    for py_file in FRONTEND_DIR.rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("backend"), f"Illegal import in {py_file}: {alias.name}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith("backend"), f"Illegal import in {py_file}: {node.module}"


def test_all_six_screens_instantiate_and_render_mock_data() -> None:
    api = ApiClient(base_url="http://127.0.0.1:8000")
    state = AppState()

    layout, pages = build_shell(page=None, api=api)  # type: ignore[arg-type]
    assert layout is not None
    assert len(pages) == 6

    dash: DashboardPage = pages[0]
    dash.apply_statistics(
        {
            "total_listings": 12,
            "valid_listings": 6,
            "rejected_listings": 6,
            "collection_jobs_count": 2,
            "active_status": "completed",
            "latest_collection_time": "2026-11-27T12:00:00Z",
            "average_price_per_sqm": 165_000_000,
            "covered_neighborhoods_count": 9,
            "listings_over_time": [{"date": "2026-11-27", "count": 12}],
            "price_distribution": [{"bucket": "10B - 20B", "count": 4}],
            "listings_by_district": [{"district": "منطقه 1", "count": 3}],
            "data_quality_distribution": [
                {"category": "Valid (Clean)", "count": 6},
                {"category": "Valid (Warnings)", "count": 0},
                {"category": "Rejected / Flagged", "count": 6},
            ],
        }
    )

    cfg_page: CrawlerConfigPage = pages[1]
    cfg_page.district_checks[1].value = True
    payload = cfg_page.build_start_payload()
    assert payload["districts"] == [1]
    assert payload["request_delay_sec"] >= 2.5

    mon: LiveMonitoringPage = pages[2]
    mon.apply_status(
        {
            "is_running": False,
            "worker_state": "completed",
            "active_job": {
                "job_id": "job_123",
                "adapter": "divar_fixture",
                "mode": "initial",
                "pages_fetched": 2,
                "progress_percent": 100.0,
                "records_discovered": 12,
                "records_processed": 12,
                "records_saved": 6,
                "records_updated": 0,
                "records_rejected": 6,
                "error_count": 0,
            },
            "recent_logs": [
                {
                    "timestamp": "2026-11-27T12:00:00",
                    "level": "INFO",
                    "event": "job_finished",
                    "message": "Done",
                }
            ],
        }
    )

    exp: ListingsExplorerPage = pages[3]
    exp.apply_listings(
        {
            "total": 1,
            "total_pages": 1,
            "items": [
                {
                    "listing_id": "fixTok01",
                    "title": "۱۴۵ متر نیاوران",
                    "district": "منطقه 1",
                    "neighborhood": "نیاوران",
                    "area_sqm": 145.0,
                    "bedrooms": 3,
                    "construction_year": 1402,
                    "price_amount": 29_000_000_000,
                    "is_valid": True,
                }
            ],
        }
    )
    assert len(exp.table.rows) == 1
    assert exp.table.rows[0].cells[9].content.url == "https://divar.ir/v/fixTok01"

    qual: DataQualityPage = pages[4]
    qual.apply_quality_data(
        {
            "live_summary": {
                "missing_price_count": 1,
                "invalid_price_count": 0,
                "ambiguous_currency_count": 1,
                "duplicate_listing_count": 1,
                "suspicious_price_count": 2,
                "invalid_area_count": 1,
                "incomplete_location_count": 1,
                "incomplete_characteristics_count": 1,
                "average_quality_score": 0.78,
            },
            "flagged_listings": [
                {
                    "listing_id": "fixTok05",
                    "source_url": "https://divar.ir/v/fixTok05",
                    "neighborhood": "نارمک",
                    "area_sqm": 75.0,
                    "price_raw": "۸,۵۰۰,۰۰۰,۰۰۰",
                    "quality_score": 0.65,
                    "quality_flags": ["ambiguous_currency"],
                }
            ],
        }
    )
    assert len(qual.table.rows) == 1
    assert qual.table.rows[0].cells[6].content.url == "https://divar.ir/v/fixTok05"

    export_page: DatasetExportPage = pages[5]
    export_params = export_page._collect_params()
    assert export_params["dataset_type"] == "ml_ready"
    assert export_params["format"] == "parquet"

    # Also test listing inspection modal builder with dummy page
    from frontend.app.components.listing_detail_dialog import open_listing_detail_dialog

    class _DummyPage:
        def __init__(self) -> None:
            self.shown = None

        def show_dialog(self, dlg) -> None:
            self.shown = dlg

        def pop_dialog(self) -> None:
            self.shown = None

    dummy_page = _DummyPage()
    open_listing_detail_dialog(
        dummy_page,  # type: ignore[arg-type]
        {
            "listing": {
                "listing_id": "fixTok01",
                "title": "۱۴۵ متر نیاوران",
                "price_amount": 29_000_000_000,
                "quality_flags": ["incomplete_location"],
                "quality_score": 0.85,
                "is_valid": True,
            },
            "snapshots": [
                {
                    "observed_at": "2026-11-27T12:00:00",
                    "price_amount": 29_000_000_000,
                    "price_delta": 1_000_000_000,
                    "changed_fields": ["price_amount"],
                }
            ],
        },
    )
    assert dummy_page.shown is not None
