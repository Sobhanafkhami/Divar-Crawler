"""Screen 1: Operations Dashboard displaying backend KPIs and 4 analytical charts."""

from __future__ import annotations

from typing import Any

import flet as ft

from frontend.app.components.charts import (
    build_bar_chart_card,
    build_line_chart_card,
    build_quality_pie_card,
)
from frontend.app.components.kpi_card import build_kpi_card
from frontend.app.components.status_badge import build_status_badge
from frontend.app.components.ui_kit import (
    build_error_state,
    build_loading_indicator,
    build_page_header,
    secondary_button,
    set_button_loading,
)
from frontend.app.services.api_client import ApiClient, ApiClientError
from frontend.app.state.app_state import AppState
from frontend.app.theme.tokens import (
    ACCENT_CYAN,
    ACCENT_PRIMARY,
    ACCENT_PRIMARY_LIGHT,
    COLOR_ERROR,
    COLOR_INFO,
    COLOR_SUCCESS,
    format_int,
    format_timestamp,
    format_toman,
    show_toast,
)


class DashboardPage:
    """Screen 1: KPI summary cards and 4 analytical charts from GET /api/v1/statistics."""

    def __init__(self, api: ApiClient, state: AppState) -> None:
        self.api = api
        self.state = state
        self.page: ft.Page | None = None

        self.kpi_grid = ft.ResponsiveRow(spacing=14, run_spacing=14)
        self.charts_grid = ft.ResponsiveRow(spacing=16, run_spacing=16)
        self.status_holder = ft.Row(spacing=6, tight=True, vertical_alignment=ft.CrossAxisAlignment.CENTER)
        self.error_slot = ft.Container(visible=False)
        self.loading_indicator = build_loading_indicator("Syncing metrics...", visible=False)
        self.refresh_btn = secondary_button(
            "Refresh",
            icon=ft.Icons.REFRESH_ROUNDED,
            on_click=self._on_refresh_click,
        )
        self.root = self._build()

    def _build(self) -> ft.Control:
        header = build_page_header(
            title="Operations Dashboard",
            subtitle="Live Tehran residential apartment dataset telemetry and market analytics",
            badge=self.status_holder,
            actions=[self.loading_indicator, self.refresh_btn],
        )

        self.apply_statistics({})

        return ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            spacing=18,
            controls=[
                header,
                self.error_slot,
                self.kpi_grid,
                self.charts_grid,
            ],
        )

    def apply_statistics(self, stats: dict[str, Any]) -> None:
        """Render KPIs and charts from backend statistics dictionary."""
        total = int(stats.get("total_listings", 0) or 0)
        valid = int(stats.get("valid_listings", 0) or 0)
        rejected = int(stats.get("rejected_listings", 0) or 0)
        jobs = int(stats.get("collection_jobs_count", 0) or 0)
        active_status = str(stats.get("active_status", "idle") or "idle")
        latest_display = format_timestamp(stats.get("latest_collection_time"), fallback="Never")
        avg_ppsqm = format_toman(stats.get("average_price_per_sqm"))
        avg_price = format_toman(stats.get("average_price_amount"))
        neighborhoods = int(stats.get("covered_neighborhoods_count", 0) or 0)

        pass_rate = (valid / total * 100.0) if total > 0 else 0.0
        reject_rate = (rejected / total * 100.0) if total > 0 else 0.0

        self.state.active_worker_state = active_status
        self.status_holder.controls = [build_status_badge(active_status)]

        kpi_col = {"xs": 12, "sm": 6, "lg": 3}
        self.kpi_grid.controls = [
            build_kpi_card(
                "Total Collected",
                format_int(total),
                "Unique source records",
                ft.Icons.STORAGE_ROUNDED,
                ACCENT_PRIMARY,
                col=kpi_col,
            ),
            build_kpi_card(
                "Valid Listings",
                format_int(valid),
                f"{pass_rate:.1f}% pass validation" if total else "Passed quality checks",
                ft.Icons.CHECK_CIRCLE_ROUNDED,
                COLOR_SUCCESS,
                col=kpi_col,
            ),
            build_kpi_card(
                "Rejected / Flagged",
                format_int(rejected),
                f"{reject_rate:.1f}% flagged with issues" if total else "Preserved with flags",
                ft.Icons.WARNING_AMBER_ROUNDED,
                COLOR_ERROR,
                col=kpi_col,
            ),
            build_kpi_card(
                "Collection Jobs",
                format_int(jobs),
                f"Worker: {active_status.replace('_', ' ').title()}",
                ft.Icons.WORK_HISTORY_OUTLINED,
                ACCENT_CYAN,
                col=kpi_col,
            ),
            build_kpi_card(
                "Avg Price / sqm",
                avg_ppsqm,
                "Valid Tehran sale listings",
                ft.Icons.PAYMENTS_OUTLINED,
                COLOR_INFO,
                col=kpi_col,
            ),
            build_kpi_card(
                "Avg Listing Price",
                avg_price,
                "Mean total asking price",
                ft.Icons.SELL_OUTLINED,
                ACCENT_PRIMARY_LIGHT,
                col=kpi_col,
            ),
            build_kpi_card(
                "Neighborhoods",
                format_int(neighborhoods),
                "Covered Tehran areas",
                ft.Icons.LOCATION_ON_OUTLINED,
                ACCENT_CYAN,
                col=kpi_col,
            ),
            build_kpi_card(
                "Latest Collection",
                latest_display,
                "UTC observation timestamp",
                ft.Icons.SCHEDULE_ROUNDED,
                COLOR_SUCCESS,
                col=kpi_col,
            ),
        ]

        over_time = stats.get("listings_over_time") or []
        price_dist = stats.get("price_distribution") or []
        by_district = (stats.get("listings_by_district") or [])[:8]
        qual_dist = stats.get("data_quality_distribution") or []

        district_extras = [
            f"Avg: {format_toman(x['avg_price_per_sqm'])}/m²"
            if x.get("avg_price_per_sqm")
            else ""
            for x in by_district
        ]

        chart_col = {"xs": 12, "lg": 6}
        self.charts_grid.controls = [
            build_line_chart_card(
                "Listings Collected Over Time",
                over_time,
                subtitle="Daily unique listing observations",
                col=chart_col,
            ),
            build_bar_chart_card(
                "Price Distribution (Toman)",
                [str(x["bucket"]) for x in price_dist],
                [int(x["count"]) for x in price_dist],
                bar_color=ACCENT_CYAN,
                subtitle="Listing volume across price brackets",
                col=chart_col,
            ),
            build_bar_chart_card(
                "Top Tehran Districts",
                [str(x["district"]) for x in by_district],
                [int(x["count"]) for x in by_district],
                bar_color=ACCENT_PRIMARY,
                subtitle="Highest-volume municipal districts",
                tooltip_extras=district_extras,
                col=chart_col,
            ),
            build_quality_pie_card(
                "Data Quality Distribution",
                qual_dist,
                subtitle="Validation breakdown across collected records",
                col=chart_col,
            ),
        ]

    async def refresh(self) -> None:
        self.loading_indicator.visible = True
        set_button_loading(self.refresh_btn, True, "Refresh", "Syncing...")
        if self.page is not None:
            self.page.update()

        try:
            stats = await self.api.get_statistics()
            self.state.backend_online = True
            self.error_slot.visible = False
            self.apply_statistics(stats)
            if self.state.on_status_change:
                self.state.on_status_change()
        except ApiClientError as exc:
            self.state.backend_online = False
            self.error_slot.visible = True
            self.error_slot.content = build_error_state(
                title="Failed to load dashboard statistics",
                message=str(exc),
                on_retry=self._on_refresh_click,
            )
            if self.state.on_status_change:
                self.state.on_status_change()
            show_toast(self.page, str(exc), is_error=True)
        finally:
            self.loading_indicator.visible = False
            set_button_loading(self.refresh_btn, False, "Refresh")
            if self.page is not None:
                self.page.update()

    async def _on_refresh_click(self, _e: ft.ControlEvent) -> None:
        await self.refresh()
