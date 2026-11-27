"""Screen 3: Live Monitoring of active and recent crawler jobs."""

from __future__ import annotations

import asyncio
from typing import Any

import flet as ft

from frontend.app.components.kpi_card import build_kpi_card
from frontend.app.components.status_badge import build_status_badge
from frontend.app.services.api_client import ApiClient, ApiClientError
from frontend.app.state.app_state import AppState
from frontend.app.theme.tokens import (
    ACCENT_CYAN,
    ACCENT_PRIMARY,
    BG_ELEVATED,
    COLOR_ERROR,
    COLOR_INFO,
    COLOR_SUCCESS,
    COLOR_WARNING,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    card_container,
    format_int,
    show_toast,
)


class LiveMonitoringPage:
    """Screen 3: Real-time job status, progress, counters, controls, and structured logs."""

    def __init__(self, api: ApiClient, state: AppState) -> None:
        self.api = api
        self.state = state
        self.page: ft.Page | None = None
        self._polling_active = False

        self.status_badge_row = ft.Row(spacing=10)
        self.job_subtitle = ft.Text("No active or prior job selected.", size=12, color=TEXT_SECONDARY)
        self.progress_bar = ft.ProgressBar(value=0.0, color=ACCENT_CYAN, bgcolor=BG_ELEVATED)
        self.progress_label = ft.Text("0.0%", size=12, color=TEXT_PRIMARY)

        self.counters_row = ft.Row(spacing=10)
        self.error_banner = ft.Container(visible=False)
        self.log_list = ft.ListView(spacing=6, height=300, auto_scroll=False)

        self.pause_btn = ft.OutlinedButton(content="Pause", icon=ft.Icons.PAUSE, on_click=self._on_pause)
        self.resume_btn = ft.OutlinedButton(content="Resume", icon=ft.Icons.PLAY_ARROW, on_click=self._on_resume)
        self.stop_btn = ft.OutlinedButton(content="Stop", icon=ft.Icons.STOP, on_click=self._on_stop)
        self.refresh_btn = ft.FilledButton(content="Refresh", icon=ft.Icons.REFRESH, on_click=self._on_manual_refresh)

        self.root = self._build()

    def _build(self) -> ft.Control:
        controls_card = card_container(
            ft.Column(
                spacing=10,
                controls=[
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.Column(spacing=4, controls=[self.status_badge_row, self.job_subtitle]),
                            ft.Row(spacing=8, controls=[self.pause_btn, self.resume_btn, self.stop_btn, self.refresh_btn]),
                        ],
                    ),
                    ft.Row(
                        spacing=10,
                        controls=[
                            ft.Container(content=self.progress_bar, expand=True),
                            self.progress_label,
                        ],
                    ),
                ],
            )
        )

        logs_card = card_container(
            ft.Column(
                spacing=8,
                controls=[
                    ft.Text("Recent Structured Logs", size=15, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                    self.log_list,
                ],
            )
        )

        self.apply_status({})
        return ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            spacing=14,
            controls=[
                ft.Text("Live Collection Monitor", size=22, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                controls_card,
                self.error_banner,
                self.counters_row,
                logs_card,
            ],
        )

    def apply_status(self, payload: dict[str, Any]) -> None:
        is_running = bool(payload.get("is_running", False))
        worker_state = payload.get("worker_state", "idle")
        job = payload.get("active_job") or {}
        logs = payload.get("recent_logs") or []

        self.status_badge_row.controls = [
            ft.Text(f"Job: {job.get('job_id') or 'None'}", size=16, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
            build_status_badge(worker_state),
        ]
        self.job_subtitle.value = (
            f"Adapter: {job.get('adapter', '—')} | Mode: {job.get('mode', '—')} | "
            f"Pages Fetched: {job.get('pages_fetched', 0)}"
        )

        pct = float(job.get("progress_percent", 0.0))
        self.progress_bar.value = min(1.0, max(0.0, pct / 100.0))
        self.progress_label.value = f"{pct:.1f}%"

        self.pause_btn.disabled = not (is_running and worker_state == "running")
        self.resume_btn.disabled = not (is_running and worker_state == "paused")
        self.stop_btn.disabled = not is_running

        stop_reason = job.get("stop_reason")
        if stop_reason and worker_state in {"stopped_restricted", "failed", "stopped"}:
            self.error_banner.visible = True
            self.error_banner.bgcolor = BG_ELEVATED
            self.error_banner.border = ft.Border.all(1, COLOR_ERROR if worker_state != "stopped" else COLOR_WARNING)
            self.error_banner.border_radius = ft.BorderRadius.all(10)
            self.error_banner.padding = ft.Padding.all(10)
            self.error_banner.content = ft.Text(f"Stop Reason: {stop_reason}", color=TEXT_PRIMARY, size=12)
        else:
            self.error_banner.visible = False

        self.counters_row.controls = [
            build_kpi_card("Discovered", format_int(job.get("records_discovered", 0)), "", ft.Icons.SEARCH, COLOR_INFO),
            build_kpi_card("Processed", format_int(job.get("records_processed", 0)), "", ft.Icons.SETTINGS, ACCENT_PRIMARY),
            build_kpi_card("Saved (Valid)", format_int(job.get("records_saved", 0)), "", ft.Icons.SAVE, COLOR_SUCCESS),
            build_kpi_card("Updated", format_int(job.get("records_updated", 0)), "", ft.Icons.UPDATE, ACCENT_CYAN),
            build_kpi_card("Rejected / Flagged", format_int(job.get("records_rejected", 0)), "", ft.Icons.FLAG, COLOR_WARNING),
            build_kpi_card("Errors", format_int(job.get("error_count", 0)), "", ft.Icons.ERROR_OUTLINE, COLOR_ERROR),
        ]

        log_controls: list[ft.Control] = []
        for entry in logs[:40]:
            lvl = str(entry.get("level", "INFO")).upper()
            lvl_color = COLOR_ERROR if lvl == "ERROR" else (COLOR_WARNING if lvl == "WARNING" else COLOR_SUCCESS)
            ts = str(entry.get("timestamp", ""))[:19].replace("T", " ")
            log_controls.append(
                ft.Container(
                    bgcolor=BG_ELEVATED,
                    border_radius=ft.BorderRadius.all(6),
                    padding=ft.Padding.symmetric(horizontal=10, vertical=6),
                    content=ft.Row(
                        spacing=10,
                        controls=[
                            ft.Text(ts, size=11, color=TEXT_SECONDARY),
                            ft.Text(lvl, size=11, weight=ft.FontWeight.BOLD, color=lvl_color),
                            ft.Text(str(entry.get("event", "")), size=11, color=ACCENT_CYAN),
                            ft.Text(str(entry.get("message", "")), size=12, color=TEXT_PRIMARY, expand=True),
                        ],
                    ),
                )
            )
        if not log_controls:
            log_controls = [ft.Text("No logs recorded yet.", size=12, color=TEXT_SECONDARY)]
        self.log_list.controls = log_controls

    async def refresh(self) -> None:
        try:
            payload = await self.api.get_crawler_status()
            self.apply_status(payload)
            if self.page:
                self.page.update()
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)

    def start_polling(self) -> None:
        if self._polling_active or self.page is None:
            return
        self._polling_active = True
        self.page.run_task(self._poll_loop)

    def stop_polling(self) -> None:
        self._polling_active = False

    async def _poll_loop(self) -> None:
        while self._polling_active:
            try:
                payload = await self.api.get_crawler_status()
                self.apply_status(payload)
                if self.page:
                    self.page.update()
            except ApiClientError:
                pass
            await asyncio.sleep(2.0)

    async def _on_pause(self, _e: ft.ControlEvent) -> None:
        try:
            res = await self.api.pause_crawler()
            show_toast(self.page, res.get("message", "Paused"))
            await self.refresh()
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)

    async def _on_resume(self, _e: ft.ControlEvent) -> None:
        try:
            res = await self.api.resume_crawler()
            show_toast(self.page, res.get("message", "Resumed"))
            await self.refresh()
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)

    async def _on_stop(self, _e: ft.ControlEvent) -> None:
        try:
            res = await self.api.stop_crawler()
            show_toast(self.page, res.get("message", "Stopping..."))
            await self.refresh()
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)

    async def _on_manual_refresh(self, _e: ft.ControlEvent) -> None:
        await self.refresh()
