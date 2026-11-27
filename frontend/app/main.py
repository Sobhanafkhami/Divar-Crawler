"""Flet desktop application entrypoint for Divar Real Estate Data Collector."""

from __future__ import annotations

import flet as ft

from frontend.app.pages.crawler_config import CrawlerConfigPage
from frontend.app.pages.dashboard import DashboardPage
from frontend.app.pages.data_quality import DataQualityPage
from frontend.app.pages.dataset_export import DatasetExportPage
from frontend.app.pages.listings_explorer import ListingsExplorerPage
from frontend.app.pages.live_monitoring import LiveMonitoringPage
from frontend.app.services.api_client import ApiClient, ApiClientError
from frontend.app.state.app_state import AppState
from frontend.app.theme.tokens import (
    ACCENT_PRIMARY,
    BG_PRIMARY,
    BG_SURFACE,
    BORDER_SUBTLE,
    COLOR_ERROR,
    COLOR_SUCCESS,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
)


def build_shell(page: ft.Page, api: ApiClient | None = None) -> tuple[ft.Row, list]:
    """Build the full 6-screen navigation shell (also testable without a live window)."""
    client = api or ApiClient()
    state = AppState()

    pages = [
        DashboardPage(client, state),
        CrawlerConfigPage(client, state),
        LiveMonitoringPage(client, state),
        ListingsExplorerPage(client, state),
        DataQualityPage(client, state),
        DatasetExportPage(client, state),
    ]
    for p in pages:
        p.page = page

    content_host = ft.Container(
        content=pages[0].root,
        expand=True,
        padding=ft.Padding.all(20),
    )

    backend_badge = ft.Row(
        spacing=6,
        controls=[
            ft.Icon(ft.Icons.CIRCLE, size=10, color=COLOR_ERROR),
            ft.Text("API: Checking...", size=11, color=TEXT_SECONDARY),
        ],
    )

    def switch_tab(idx: int) -> None:
        state.active_tab_index = idx
        rail.selected_index = idx
        content_host.content = pages[idx].root

        # Manage live polling strictly while Screen 3 is open
        monitor_page: LiveMonitoringPage = pages[2]  # type: ignore[assignment]
        if idx == 2:
            monitor_page.start_polling()
        else:
            monitor_page.stop_polling()

        if page is not None:
            page.run_task(pages[idx].refresh)
            page.update()

    state.on_navigate = switch_tab

    rail = ft.NavigationRail(
        selected_index=0,
        label_type=ft.NavigationRailLabelType.ALL,
        min_width=92,
        bgcolor=BG_SURFACE,
        indicator_color=ACCENT_PRIMARY,
        leading=ft.Container(
            padding=ft.Padding.symmetric(vertical=14, horizontal=8),
            content=ft.Column(
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=4,
                controls=[
                    ft.Icon(ft.Icons.APARTMENT, size=28, color=ACCENT_PRIMARY),
                    ft.Text("HomeScope", size=12, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                ],
            ),
        ),
        trailing=ft.Container(
            padding=ft.Padding.all(10),
            content=backend_badge,
        ),
        destinations=[
            ft.NavigationRailDestination(
                icon=ft.Icons.DASHBOARD_OUTLINED,
                selected_icon=ft.Icons.DASHBOARD,
                label="Dashboard",
            ),
            ft.NavigationRailDestination(
                icon=ft.Icons.TUNE_OUTLINED,
                selected_icon=ft.Icons.TUNE,
                label="Config",
            ),
            ft.NavigationRailDestination(
                icon=ft.Icons.MONITOR_HEART_OUTLINED,
                selected_icon=ft.Icons.MONITOR_HEART,
                label="Monitor",
            ),
            ft.NavigationRailDestination(
                icon=ft.Icons.TABLE_CHART_OUTLINED,
                selected_icon=ft.Icons.TABLE_CHART,
                label="Explorer",
            ),
            ft.NavigationRailDestination(
                icon=ft.Icons.FACT_CHECK_OUTLINED,
                selected_icon=ft.Icons.FACT_CHECK,
                label="Quality",
            ),
            ft.NavigationRailDestination(
                icon=ft.Icons.DOWNLOAD_OUTLINED,
                selected_icon=ft.Icons.DOWNLOAD,
                label="Export",
            ),
        ],
        on_change=lambda e: switch_tab(int(e.control.selected_index or 0)),
    )

    layout = ft.Row(
        expand=True,
        spacing=0,
        controls=[
            ft.Container(
                content=rail,
                border=ft.Border.only(right=ft.BorderSide(1, BORDER_SUBTLE)),
            ),
            content_host,
        ],
    )

    async def bootstrap() -> None:
        try:
            await client.health()
            state.backend_online = True
            backend_badge.controls = [
                ft.Icon(ft.Icons.CIRCLE, size=10, color=COLOR_SUCCESS),
                ft.Text("API: Online", size=11, color=TEXT_PRIMARY),
            ]
        except ApiClientError:
            state.backend_online = False
            backend_badge.controls = [
                ft.Icon(ft.Icons.CIRCLE, size=10, color=COLOR_ERROR),
                ft.Text("API: Offline", size=11, color=COLOR_ERROR),
            ]
        await pages[0].refresh()
        if page is not None:
            page.update()

    if page is not None:
        page.run_task(bootstrap)

    return layout, pages


async def main(page: ft.Page) -> None:
    """Flet desktop entrypoint."""
    page.title = "Divar Real Estate Data Collector — Tehran ML Dataset Studio"
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = BG_PRIMARY
    page.padding = 0
    page.window.width = 1360
    page.window.height = 860
    page.window.min_width = 1040
    page.window.min_height = 700

    layout, _pages = build_shell(page)
    page.add(layout)


def run_desktop() -> None:
    """Launch Flet desktop application."""
    ft.run(main)


if __name__ == "__main__":
    run_desktop()
