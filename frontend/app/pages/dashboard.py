"""Screen 1: Operations Dashboard displaying backend KPIs and 4 charts."""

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
from frontend.app.services.api_client import ApiClient, ApiClientError
from frontend.app.state.app_state import AppState
from frontend.app.theme.tokens import (
    ACCENT_CYAN,
    ACCENT_PRIMARY,
    COLOR_ERROR,
    COLOR_INFO,
    COLOR_SUCCESS,
    COLOR_WARNING,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    format_int,
    format_toman,
    show_toast,
)


class DashboardPage:
    """Screen 1: KPI summary cards and 4 analytical charts from GET /api/v1/statistics."""

    def __init__(self, api: ApiClient, state: AppState) -> None:
        self.api = api
        self.state = state
        self.page: ft.Page | None = None
        self.kpi_row_1 = ft.Row(spacing=12)
        self.kpi_row_2 = ft.Row(spacing=12)
        self.charts_row_1 = ft.Row(spacing=12)
        self.charts_row_2 = ft.Row(spacing=12)
        self.status_holder = ft.Row(spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER)
        self.root = self._build()

    def _build(self) -> ft.Control:
        header = ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            controls=[
                ft.Column(
                    spacing=2,
                    controls=[
                        ft.Text(
                            "Tehran Housing Data Operations Dashboard",
                            size=22,
                            weight=ft.FontWeight.BOLD,
                            color=TEXT_PRIMARY,
                        ),
                        ft.Text(
                            "Live statistics computed by FastAPI from PostgreSQL",
                            size=12,
                            color=TEXT_SECONDARY,
                        ),
                    ],
                ),
                ft.Row(
                    spacing=12,
                    controls=[
                        self.status_holder,
                        ft.FilledButton(
                            content="Refresh",
                            icon=ft.Icons.REFRESH,
                            on_click=self._on_refresh_click,
                        ),
                    ],
                ),
            ],
        )

        self.apply_statistics({})

        return ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            spacing=14,
            controls=[
                header,
                self.kpi_row_1,
                self.kpi_row_2,
                self.charts_row_1,
                self.charts_row_2,
            ],
        )

    def apply_statistics(self, stats: dict[str, Any]) -> None:
        """Render KPIs and charts from backend statistics dictionary."""
        total = stats.get("total_listings", 0)
        valid = stats.get("valid_listings", 0)
        rejected = stats.get("rejected_listings", 0)
        jobs = stats.get("collection_jobs_count", 0)
        active_status = stats.get("active_status", "idle")
        latest_time = stats.get("latest_collection_time") or "Never"
        if isinstance(latest_time, str) and len(latest_time) > 19:
            latest_time = latest_time[:19].replace("T", " ")
        avg_ppsqm = format_toman(stats.get("average_price_per_sqm"))
        neighborhoods = stats.get("covered_neighborhoods_count", 0)

        self.status_holder.controls = [
            ft.Text("Active Status:", size=12, color=TEXT_SECONDARY),
            build_status_badge(active_status),
        ]

        self.kpi_row_1.controls = [
            build_kpi_card("Total Collected Listings", format_int(total), "All unique source records", ft.Icons.STORAGE, ACCENT_PRIMARY),
            build_kpi_card("Valid Listings", format_int(valid), "Passed quality validation", ft.Icons.CHECK_CIRCLE, COLOR_SUCCESS),
            build_kpi_card("Rejected / Flagged", format_int(rejected), "Preserved with quality flags", ft.Icons.WARNING_AMBER, COLOR_ERROR),
            build_kpi_card("Collection Jobs", format_int(jobs), f"Status: {active_status}", ft.Icons.WORK_HISTORY, ACCENT_CYAN),
        ]

        self.kpi_row_2.controls = [
            build_kpi_card("Avg Price / sqm", avg_ppsqm, "Valid Tehran sale listings", ft.Icons.PAYMENTS, COLOR_INFO),
            build_kpi_card("Covered Neighborhoods", format_int(neighborhoods), "Distinct Tehran neighborhoods", ft.Icons.LOCATION_ON, ACCENT_PRIMARY),
            build_kpi_card("Active Job State", str(active_status).upper(), "Real-time crawler worker", ft.Icons.MONITOR_HEART, COLOR_WARNING),
            build_kpi_card("Latest Collection", str(latest_time), "UTC observation timestamp", ft.Icons.SCHEDULE, COLOR_SUCCESS),
        ]

        over_time = stats.get("listings_over_time") or []
        price_dist = stats.get("price_distribution") or []
        by_district = stats.get("listings_by_district") or []
        qual_dist = stats.get("data_quality_distribution") or []

        self.charts_row_1.controls = [
            build_line_chart_card("Listings Collected Over Time", over_time),
            build_bar_chart_card(
                "Price Distribution (Toman)",
                [str(x["bucket"]) for x in price_dist],
                [int(x["count"]) for x in price_dist],
                bar_color=ACCENT_CYAN,
            ),
        ]
        self.charts_row_2.controls = [
            build_bar_chart_card(
                "Listings by Tehran District",
                [str(x["district"]) for x in by_district[:8]],
                [int(x["count"]) for x in by_district[:8]],
                bar_color=ACCENT_PRIMARY,
            ),
            build_quality_pie_card("Data Quality Distribution", qual_dist),
        ]

    async def refresh(self) -> None:
        try:
            stats = await self.api.get_statistics()
            self.state.backend_online = True
            self.apply_statistics(stats)
            if self.page:
                self.page.update()
        except ApiClientError as exc:
            self.state.backend_online = False
            show_toast(self.page, str(exc), is_error=True)

    async def _on_refresh_click(self, _e: ft.ControlEvent) -> None:
        await self.refresh()
