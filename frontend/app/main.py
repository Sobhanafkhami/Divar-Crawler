"""Flet desktop application entrypoint for Divar Real Estate Data Collector."""

from __future__ import annotations

import flet as ft

from frontend.app.components.sidebar import NavigationSidebar
from frontend.app.components.ui_kit import build_callout_banner, secondary_button
from frontend.app.pages.crawler_config import CrawlerConfigPage
from frontend.app.pages.dashboard import DashboardPage
from frontend.app.pages.data_quality import DataQualityPage
from frontend.app.pages.dataset_export import DatasetExportPage
from frontend.app.pages.divar_account import DivarAccountPage
from frontend.app.pages.listings_explorer import ListingsExplorerPage
from frontend.app.pages.live_monitoring import LiveMonitoringPage
from frontend.app.services.api_client import ApiClient, ApiClientError
from frontend.app.state.app_state import AppState
from frontend.app.theme.tokens import (
    BG_PRIMARY,
    build_app_theme,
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
        DivarAccountPage(client, state),
    ]
    for p in pages:
        p.page = page

    content_host = ft.Container(
        content=pages[0].root,
        expand=True,
        padding=ft.Padding.symmetric(horizontal=28, vertical=24),
    )

    offline_banner_host = ft.Container(
        visible=False,
        padding=ft.Padding.only(left=28, right=28, top=18),
    )

    manual_collapse = {"pinned": False}

    def _on_sidebar_toggle(collapsed: bool) -> None:
        manual_collapse["pinned"] = True
        state.sidebar_collapsed = collapsed
        if page is not None:
            page.update()

    async def _sync_divar_auth_quiet() -> None:
        try:
            auth_data = await client.get_divar_auth_status()
            pages[6].apply_session(auth_data)
        except ApiClientError:
            pass

    async def check_health_and_sync() -> None:
        try:
            await client.health()
            state.backend_online = True
        except ApiClientError:
            state.backend_online = False
        if state.backend_online:
            await _sync_divar_auth_quiet()
        _sync_shell_status()
        await pages[state.active_tab_index].refresh()
        if page is not None:
            page.update()

    def _trigger_health_retry(_e: ft.ControlEvent | None = None) -> None:
        if page is not None:
            page.run_task(check_health_and_sync)

    sidebar = NavigationSidebar(
        on_select=lambda idx: switch_tab(idx),
        on_retry_health=_trigger_health_retry,
        on_toggle_collapse=_on_sidebar_toggle,
        backend_host=client.base_url,
    )

    def _sync_shell_status() -> None:
        sidebar.set_backend_status(state.backend_online)
        sidebar.set_worker_state(state.active_worker_state)
        sidebar.set_divar_auth_status(state.divar_authenticated)

        if state.backend_online is False:
            offline_banner_host.visible = True
            offline_banner_host.content = build_callout_banner(
                title="FastAPI Backend Unreachable",
                message=(
                    f"Cannot reach API at {client.base_url}. Ensure the backend service is running "
                    "and retry the connection."
                ),
                variant="error",
                icon=ft.Icons.CLOUD_OFF_ROUNDED,
                action=secondary_button(
                    "Retry Connection",
                    icon=ft.Icons.REFRESH_ROUNDED,
                    on_click=_trigger_health_retry,
                ),
            )
        else:
            offline_banner_host.visible = False

    state.on_status_change = _sync_shell_status

    def switch_tab(idx: int) -> None:
        state.active_tab_index = idx
        sidebar.set_active(idx)
        content_host.content = pages[idx].root

        # Manage live polling strictly while Screen 3 (Live Monitor) is open
        monitor_page: LiveMonitoringPage = pages[2]  # type: ignore[assignment]
        if idx == 2:
            monitor_page.start_polling()
        else:
            monitor_page.stop_polling()

        if page is not None:
            page.run_task(pages[idx].refresh)
            page.update()

    state.on_navigate = switch_tab

    workspace_column = ft.Column(
        expand=True,
        spacing=0,
        controls=[
            offline_banner_host,
            content_host,
        ],
    )

    layout = ft.Row(
        expand=True,
        spacing=0,
        controls=[
            sidebar.root,
            workspace_column,
        ],
    )

    async def bootstrap() -> None:
        try:
            await client.health()
            state.backend_online = True
        except ApiClientError:
            state.backend_online = False
        if state.backend_online:
            await _sync_divar_auth_quiet()
        _sync_shell_status()
        await pages[0].refresh()
        _sync_shell_status()
        if page is not None:
            page.update()

    def _handle_resize(_e: ft.ControlEvent) -> None:
        if page is None or page.width is None or manual_collapse["pinned"]:
            return
        should_collapse = page.width < 1120
        if sidebar.collapsed != should_collapse:
            sidebar.set_collapsed(should_collapse)
            state.sidebar_collapsed = should_collapse
            page.update()

    if page is not None:
        page.on_resize = _handle_resize
        page.run_task(bootstrap)

    return layout, pages


async def main(page: ft.Page) -> None:
    """Flet desktop entrypoint."""
    page.title = "HomeScope AI — Tehran Real Estate Dataset Studio"
    page.theme = build_app_theme()
    page.dark_theme = build_app_theme()
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = BG_PRIMARY
    page.padding = 0
    page.window.width = 1380
    page.window.height = 880
    page.window.min_width = 1020
    page.window.min_height = 680

    layout, _pages = build_shell(page)
    page.add(layout)


def run_desktop() -> None:
    """Launch Flet desktop application."""
    ft.run(main)


if __name__ == "__main__":
    run_desktop()
