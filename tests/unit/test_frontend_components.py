"""Unit tests verifying Flet 1.1.4 screens, charts, and strict UI/backend separation."""

from __future__ import annotations

import ast
from pathlib import Path

from frontend.app.main import build_shell
from frontend.app.pages.crawler_config import CrawlerConfigPage
from frontend.app.pages.dashboard import DashboardPage
from frontend.app.pages.data_quality import DataQualityPage
from frontend.app.pages.dataset_export import DatasetExportPage
from frontend.app.pages.divar_account import DivarAccountPage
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
    assert len(pages) == 7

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
    assert export_params["include_contacts"] is False
    assert export_params["include_description"] is False
    assert export_page.include_description_cb.disabled is not True
    export_page.include_description_cb.value = True
    assert export_page._collect_params()["include_description"] is True
    export_page.include_description_cb.value = False

    account_page: DivarAccountPage = pages[6]
    account_page.apply_session(
        {
            "authenticated": True,
            "status": "authenticated",
            "auth_method": "token_import",
            "phone_masked": "0912***6789",
            "token_preview": "eyJhbGci...123456",
            "daily_quota_limit": 20,
            "daily_fetches_used": 4,
            "daily_quota_remaining": 16,
            "total_fetches": 12,
        }
    )
    assert account_page.state.divar_authenticated is True
    assert account_page.state.divar_quota_remaining == 16
    assert account_page.logout_btn.disabled is False
    account_page.quota_limit_field.value = "75"
    assert account_page._validate_quota_field() is None
    account_page.quota_limit_field.value = "20"
    assert account_page._validate_quota_field() == 20

    # Verify Contact Queue UI controls (both All Unfetched and Filtered modes)
    assert account_page.queue_filters_panel.visible is False
    assert account_page.validate_queue_form() is True
    q_all = account_page.build_queue_payload()
    assert q_all["mode"] == "all_unfetched"
    assert q_all["max_items"] == 10
    assert q_all["delay_sec"] == 15.0

    account_page.queue_mode_dd.value = "filtered"
    account_page._on_queue_mode_change()
    assert account_page.queue_filters_panel.visible is True
    account_page.queue_district_dd.value = "منطقه 1"
    account_page.queue_min_area_field.value = "100"
    q_filt = account_page.build_queue_payload()
    assert q_filt["mode"] == "filtered"
    assert q_filt["district"] == "منطقه 1"
    assert q_filt["min_area"] == 100.0

    account_page.queue_max_items_field.value = "99"
    assert account_page.validate_queue_form() is False
    account_page.queue_max_items_field.value = "10"
    account_page.queue_delay_field.value = "2.0"
    assert account_page.validate_queue_form() is False
    account_page.queue_delay_field.value = "15.0"
    assert account_page.validate_queue_form() is True

    account_page.apply_queue_status(
        {
            "is_running": True,
            "status": "running",
            "queued_total": 10,
            "processed": 4,
            "fetched": 3,
            "unavailable": 1,
            "errors": 0,
            "progress_percent": 40.0,
            "current_listing_id": "fixTok04",
            "delay_sec": 15.0,
            "daily_fetches_used": 7,
            "daily_quota_limit": 20,
            "daily_quota_remaining": 13,
            "recent_events": [
                {
                    "timestamp": "2026-12-10T14:00:00Z",
                    "level": "INFO",
                    "event": "contact_fetched",
                    "message": "Fetched phone 09120000001",
                }
            ],
        }
    )
    assert account_page.queue_start_btn.disabled is True
    assert account_page.queue_pause_btn.disabled is False
    assert account_page.queue_stop_btn.disabled is False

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


def test_ui_kit_components_and_confirm_dialog() -> None:
    import flet as ft
    from frontend.app.components.ui_kit import (
        build_callout_banner,
        build_empty_state,
        build_error_state,
        build_page_header,
        build_section_card,
        open_confirm_dialog,
        primary_button,
    )

    header = build_page_header("Title", "Subtitle", actions=[primary_button("Go")])
    assert header is not None
    card = build_section_card(ft.Text("Body"), title="Section", subtitle="Details")
    assert card is not None
    banner = build_callout_banner("Notice", title="Heads up", variant="warning")
    assert banner is not None
    empty = build_empty_state("Empty", "Nothing here")
    assert empty is not None
    err = build_error_state("Failed", "Timeout", on_retry=lambda _e: None)
    assert err is not None

    class _ConfirmDummyPage:
        def __init__(self) -> None:
            self.dialog = None
            self.popped = False

        def show_dialog(self, dlg) -> None:
            self.dialog = dlg

        def pop_dialog(self) -> None:
            self.popped = True

    confirmed = {"called": False}
    dp = _ConfirmDummyPage()
    open_confirm_dialog(
        dp,  # type: ignore[arg-type]
        title="Stop Job",
        message="Confirm stopping?",
        is_destructive=True,
        on_confirm=lambda: confirmed.__setitem__("called", True),
    )
    assert dp.dialog is not None
    assert len(dp.dialog.actions) == 2
    dp.dialog.actions[1].on_click(None)
    assert dp.popped is True
    assert confirmed["called"] is True


def test_sidebar_navigation_collapse_and_status() -> None:
    from frontend.app.components.sidebar import NavigationSidebar

    selected_tabs: list[int] = []
    sidebar = NavigationSidebar(
        on_select=lambda idx: selected_tabs.append(idx),
        backend_host="http://127.0.0.1:8000",
    )
    assert sidebar.root.width == sidebar.EXPANDED_WIDTH
    sidebar.set_active(3)
    assert sidebar.active_index == 3

    sidebar.set_collapsed(True)
    assert sidebar.collapsed is True
    assert sidebar.root.width == sidebar.COLLAPSED_WIDTH

    sidebar.set_backend_status(True)
    sidebar.set_worker_state("running")
    assert sidebar.backend_online is True
    assert sidebar.worker_state == "running"


def test_crawler_config_validation_and_district_selection() -> None:
    api = ApiClient(base_url="http://127.0.0.1:8000")
    cfg = CrawlerConfigPage(api, AppState())

    cfg._select_all_districts(True)
    assert all(cb.value for cb in cfg.district_checks.values())
    assert len(cfg.build_start_payload()["districts"]) == 22

    cfg._select_all_districts(False)
    assert cfg.build_start_payload()["districts"] == []

    cfg.limit_field.value = "999"
    assert cfg._validate_form() is False
    assert cfg.limit_field.error is not None

    cfg.limit_field.value = "50"
    cfg.max_pages_field.value = "0"
    assert cfg._validate_form() is False
    assert cfg.max_pages_field.error is not None

    cfg.max_pages_field.value = "4"
    assert cfg._validate_form() is True

    # Contact phone collection validation when toggled on
    cfg.collect_phones_switch.value = True
    cfg.max_contacts_field.value = "99"
    assert cfg._validate_form() is False
    assert cfg.max_contacts_field.error is not None
    cfg.max_contacts_field.value = "10"
    cfg.contact_delay_field.value = "1.5"
    assert cfg._validate_form() is False
    assert cfg.contact_delay_field.error is not None
    cfg.contact_delay_field.value = "5.0"
    assert cfg._validate_form() is True
    p_with_contacts = cfg.build_start_payload()
    assert p_with_contacts["collect_phone_numbers"] is True
    assert p_with_contacts["max_contact_fetches"] == 10
    assert p_with_contacts["contact_delay_sec"] == 5.0


def test_live_monitoring_log_filtering_and_jobs_table() -> None:
    api = ApiClient(base_url="http://127.0.0.1:8000")
    mon = LiveMonitoringPage(api, AppState())
    mon.apply_status(
        {
            "is_running": True,
            "worker_state": "running",
            "active_job": {"job_id": "job_abc", "progress_percent": 50.0, "records_discovered": 10, "records_processed": 5},
            "recent_logs": [
                {"timestamp": "2026-12-01T10:00:00", "level": "INFO", "event": "fetch", "message": "ok"},
                {"timestamp": "2026-12-01T10:00:02", "level": "WARNING", "event": "parse", "message": "warn"},
                {"timestamp": "2026-12-01T10:00:04", "level": "ERROR", "event": "http", "message": "err"},
            ],
        }
    )
    assert len(mon.log_list.controls) == 3

    mon._set_log_filter("WARNING")
    assert len(mon.log_list.controls) == 1

    mon._set_log_filter("ERROR")
    assert len(mon.log_list.controls) == 1

    mon.apply_jobs(
        [
            {
                "job_id": "job_abc",
                "adapter": "divar_fixture",
                "mode": "initial",
                "status": "completed",
                "pages_fetched": 2,
                "records_saved": 8,
                "records_rejected": 1,
                "start_time": "2026-12-01T10:00:00Z",
            }
        ]
    )
    assert len(mon.jobs_table.rows) == 1


def test_listings_explorer_pagination_empty_state_and_validation() -> None:
    api = ApiClient(base_url="http://127.0.0.1:8000")
    exp = ListingsExplorerPage(api, AppState())

    exp.apply_listings({"total": 0, "total_pages": 1, "items": []})
    assert len(exp.table.rows) == 0
    assert exp.table_host.content is exp.empty_state_holder
    assert exp.prev_btn.disabled is True
    assert exp.next_btn.disabled is True

    exp._on_toggle_advanced(None)  # type: ignore[arg-type]
    assert exp.advanced_filters_panel.visible is True

    exp.min_price_field.value = "5000"
    exp.max_price_field.value = "1000"
    assert exp._validate_filters() is False
    assert exp.max_price_field.error is not None

    exp.date_from_field.value = "bad-date"
    assert exp._validate_filters() is False
    assert exp.date_from_field.error is not None


def test_data_quality_card_click_filter_and_dataset_export_tiers() -> None:
    api = ApiClient(base_url="http://127.0.0.1:8000")
    qual = DataQualityPage(api, AppState())
    qual.apply_quality_data(
        {
            "live_summary": {"total_records": 10, "valid_records": 8, "rejected_records": 2, "missing_price_count": 2},
            "flagged_listings": [],
            "flagged_total": 0,
        }
    )
    assert qual.table_host.content is qual.empty_state_holder

    qual._on_issue_card_click("missing_price")
    assert qual.flag_dd.value == "missing_price"
    qual._on_issue_card_click("missing_price")
    assert qual.flag_dd.value == ""

    exp_page = DatasetExportPage(api, AppState())
    assert exp_page.include_raw_cb.disabled is True
    assert exp_page.include_contacts_cb.disabled is True
    exp_page._select_tier("cleaned")
    assert exp_page.tier_dd.value == "cleaned"
    assert exp_page.include_raw_cb.disabled is False
    assert exp_page.include_contacts_cb.disabled is False
    exp_page._select_tier("ml_ready")
    assert exp_page.include_raw_cb.disabled is True
    assert exp_page.include_contacts_cb.disabled is True

    exp_page.min_quality_field.value = "1.5"
    assert exp_page._validate_inputs() is False
    assert exp_page.min_quality_field.error is not None
    exp_page.min_quality_field.value = "0.8"
    assert exp_page._validate_inputs() is True

    exp_page.apply_preview(
        {
            "dataset_type": "ml_ready",
            "row_count": 42,
            "columns": ["listing_id", "area_sqm", "price_amount"],
        }
    )
    assert "42" in exp_page.result_summary.value
    assert len(exp_page.columns_chip_wrap.controls) == 3


def test_controls_avoid_expand_false_for_wrap_compatibility() -> None:
    """Flet 1.1.4 crashes inside Wrap if children specify expand=False instead of None."""
    import flet as ft
    from frontend.app.components.charts import (
        build_bar_chart_card,
        build_line_chart_card,
        build_quality_pie_card,
    )
    from frontend.app.components.ui_kit import (
        build_section_card,
        primary_button,
        secondary_button,
        styled_dropdown,
        styled_text_field,
    )
    from frontend.app.theme.tokens import card_container

    assert card_container(ft.Text("x")).expand is None
    assert build_section_card(ft.Text("x"), title="Sec").expand is None
    assert primary_button("Go").expand is None
    assert secondary_button("Cancel").expand is None
    assert styled_text_field("Name").expand is None
    assert styled_dropdown("Pick", "", []).expand is None
    assert build_bar_chart_card("Bar", ["A"], [1], col={"xs": 12}).expand is None
    assert build_line_chart_card("Line", [{"date": "2026-12-01", "count": 1}], col={"xs": 12}).expand is None
    assert build_quality_pie_card("Pie", [{"category": "Valid (Clean)", "count": 1}], col={"xs": 12}).expand is None


def test_crawler_config_and_live_monitor_scheduler_ui() -> None:
    from datetime import datetime, timedelta, timezone

    api = ApiClient(base_url="http://127.0.0.1:8000")
    state = AppState()
    cfg = CrawlerConfigPage(api, state)

    cfg.apply_schedule(
        {
            "enabled": True,
            "schedule_type": "daily_hours",
            "interval_minutes": 180,
            "daily_hours": ["08:00", "20:00"],
            "pause_on_restricted": True,
            "next_run_tehran": "2026-12-02T20:00:00+03:30",
            "last_run_tehran": "2026-12-02T08:00:00+03:30",
            "last_status": "completed",
            "crawl_config": {
                "adapter": "divar_fixture",
                "mode": "incremental",
                "districts": [1, 3],
                "limit": 40,
                "max_pages": 4,
                "request_delay_sec": 7.5,
            },
        },
        populate_crawl_form=True,
    )
    assert cfg.schedule_enabled_switch.value is True
    assert cfg.schedule_type_dd.value == "daily_hours"
    assert cfg.daily_hours_panel.visible is True
    assert cfg.interval_panel.visible is False
    assert cfg.district_checks[1].value is True
    assert cfg.district_checks[3].value is True

    sched_payload = cfg.build_schedule_payload()
    assert sched_payload["enabled"] is True
    assert sched_payload["schedule_type"] == "daily_hours"
    assert sched_payload["daily_hours"] == ["08:00", "20:00"]
    assert sched_payload["crawl_config"]["districts"] == [1, 3]
    assert sched_payload["crawl_config"]["request_delay_sec"] == 7.5

    cfg.daily_hours_field.value = "99:99"
    assert cfg._validate_schedule_form() is False
    assert cfg.daily_hours_field.error is not None

    cfg.schedule_type_dd.value = "interval"
    cfg._sync_schedule_mode_panels()
    cfg.interval_minutes_field.value = "5"
    assert cfg._validate_schedule_form() is False
    assert cfg.interval_minutes_field.error is not None
    cfg._apply_interval_preset(120)
    assert cfg._validate_schedule_form() is True

    mon = LiveMonitoringPage(api, state)
    future_utc = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
    mon.apply_schedule(
        {
            "enabled": True,
            "schedule_type": "interval",
            "interval_minutes": 120,
            "next_run_at": future_utc,
            "next_run_tehran": "2026-12-02T22:00:00+03:30",
            "last_run_tehran": "2026-12-02T20:00:00+03:30",
            "last_status": "completed",
            "crawl_config": {"mode": "incremental", "limit": 50, "request_delay_sec": 6.0},
        }
    )
    assert mon.schedule_card_host.content is not None


def test_client_config_persistence_and_windows_build_helpers(tmp_path: Path, monkeypatch) -> None:
    """Verify frozen/user .env persistence, live ApiClient reconfiguration, and EXE build helpers."""
    import importlib.util

    from frontend.app.components.sidebar import NavigationSidebar
    from frontend.app.services.client_config import (
        get_runtime_env_candidates,
        save_frontend_settings,
    )

    monkeypatch.delenv("API_BASE_URL", raising=False)
    monkeypatch.delenv("API_KEY", raising=False)
    monkeypatch.delenv("EXPORT_DIR", raising=False)

    env_file = tmp_path / ".env"
    env_file.write_text("# comment\nCUSTOM_FLAG=keep_me\n", encoding="utf-8")

    saved = save_frontend_settings(
        api_base_url="https://crawler.example.com/",
        api_key="my-secret-key",
        export_dir=str(tmp_path / "out dir"),
        target_path=env_file,
    )
    assert saved == env_file
    content = env_file.read_text(encoding="utf-8")
    assert "CUSTOM_FLAG=keep_me" in content
    assert "API_BASE_URL=https://crawler.example.com" in content
    assert "API_KEY=my-secret-key" in content

    client = ApiClient()
    assert client.base_url == "https://crawler.example.com"
    assert client.api_key == "my-secret-key"
    client.configure(base_url="http://127.0.0.1:9000/", api_key="new-key")
    assert client.base_url == "http://127.0.0.1:9000"
    assert client.api_key == "new-key"

    candidates = get_runtime_env_candidates(source_root=tmp_path)
    assert candidates[0] == tmp_path.resolve() / ".env"

    opened = {"count": 0}
    sidebar = NavigationSidebar(
        on_select=lambda _idx: None,
        on_open_settings=lambda: opened.__setitem__("count", opened["count"] + 1),
        backend_host="http://127.0.0.1:8000",
    )
    sidebar.set_backend_host("https://crawler.example.com/")
    assert sidebar.backend_host == "crawler.example.com"

    # Load scripts/build_windows_exe.py helpers (zero backend deps)
    build_script = Path(__file__).resolve().parents[2] / "scripts" / "build_windows_exe.py"
    spec = importlib.util.spec_from_file_location("build_windows_exe", build_script)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    assert mod.normalize_win_file_version("v1.2.3", 42) == "1.2.3.42"
    assert mod.normalize_win_file_version("0.1.0", 7) == "0.1.0.7"
    assert mod.read_pyproject_version()

    fake_exe = tmp_path / "HomeScopeAI-windows-x64.exe"
    fake_exe.write_bytes(b"MZ" + b"\x00" * (6 * 1024 * 1024))
    mod.verify_windows_pe_binary(fake_exe)
    digest = mod.compute_sha256(fake_exe)
    sha_file = tmp_path / "HomeScopeAI-windows-x64.exe.sha256"
    sha_file.write_text(f"{digest}  {fake_exe.name}\n", encoding="utf-8")

    notes = mod.write_release_notes(
        dist_dir=tmp_path,
        canonical_exe=fake_exe,
        sha_path=sha_file,
        release_tag="v0.2.0",
        product_version="0.2.0",
        build_number=15,
        commit_sha="abcdef1234",
    )
    notes_text = notes.read_text(encoding="utf-8")
    assert "HomeScopeAI-windows-x64.exe" in notes_text
    assert digest in notes_text
    assert "v0.2.0" in notes_text
