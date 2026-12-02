"""Screen 3: Live Monitoring of active and recent crawler jobs."""

from __future__ import annotations

import asyncio
from typing import Any

import flet as ft

from frontend.app.components.kpi_card import build_kpi_card
from frontend.app.components.status_badge import build_status_badge
from frontend.app.components.ui_kit import (
    build_callout_banner,
    build_data_table,
    build_empty_state,
    build_loading_indicator,
    build_page_header,
    build_section_card,
    build_tag_chip,
    danger_button,
    open_confirm_dialog,
    primary_button,
    secondary_button,
    set_button_loading,
)
from frontend.app.services.api_client import ApiClient, ApiClientError
from frontend.app.state.app_state import AppState
from frontend.app.theme.tokens import (
    ACCENT_CYAN,
    ACCENT_PRIMARY,
    BG_ELEVATED,
    BG_HOVER,
    BG_INPUT,
    BORDER_SUBTLE,
    COLOR_ERROR,
    COLOR_INFO,
    COLOR_SUCCESS,
    COLOR_WARNING,
    FONT_MONO,
    RADIUS_MD,
    RADIUS_PILL,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    format_int,
    format_timestamp,
    show_toast,
)


class LiveMonitoringPage:
    """Screen 3: Real-time job status, progress, counters, structured logs, and recent jobs."""

    def __init__(self, api: ApiClient, state: AppState) -> None:
        self.api = api
        self.state = state
        self.page: ft.Page | None = None
        self._polling_active = False
        self._log_level_filter = "ALL"
        self._last_logs: list[dict[str, Any]] = []

        self.status_badge_row = ft.Row(spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER)
        self.job_subtitle = ft.Text("No active or prior job selected.", size=12, color=TEXT_SECONDARY)
        self.polling_badge = ft.Container()
        self.loading_indicator = build_loading_indicator("Polling...", visible=False)

        self.progress_bar = ft.ProgressBar(
            value=0.0,
            bar_height=8,
            border_radius=ft.BorderRadius.all(4),
            color=ACCENT_CYAN,
            bgcolor=BG_INPUT,
        )
        self.progress_label = ft.Text("0.0%", size=13, weight=ft.FontWeight.BOLD, font_family=FONT_MONO, color=TEXT_PRIMARY)
        self.progress_detail = ft.Text("Waiting for job telemetry", size=11, color=TEXT_MUTED)

        self.counters_row = ft.ResponsiveRow(spacing=12, run_spacing=12)
        self.error_banner = ft.Container(visible=False)
        self.log_filter_row = ft.Row(spacing=6, wrap=True)
        self.log_list = ft.ListView(spacing=6, height=280, auto_scroll=False)
        self.log_empty_state = build_empty_state(
            title="No log entries",
            description="Structured crawler events will appear here when a job runs.",
            icon=ft.Icons.TERMINAL_ROUNDED,
            height=280,
        )
        self.log_console_host = ft.Container()

        self.jobs_table = build_data_table(
            column_spacing=18,
            columns=[
                ft.DataColumn(label=ft.Text("Job ID")),
                ft.DataColumn(label=ft.Text("Adapter")),
                ft.DataColumn(label=ft.Text("Mode")),
                ft.DataColumn(label=ft.Text("Status")),
                ft.DataColumn(label=ft.Text("Pages"), numeric=True),
                ft.DataColumn(label=ft.Text("Saved"), numeric=True),
                ft.DataColumn(label=ft.Text("Rejected"), numeric=True),
                ft.DataColumn(label=ft.Text("Started")),
            ],
        )
        self.jobs_host = ft.Container()

        self.pause_btn = secondary_button("Pause", icon=ft.Icons.PAUSE_ROUNDED, on_click=self._on_pause)
        self.resume_btn = primary_button("Resume", icon=ft.Icons.PLAY_ARROW_ROUNDED, on_click=self._on_resume)
        self.stop_btn = danger_button("Stop", icon=ft.Icons.STOP_ROUNDED, on_click=self._on_stop)
        self.refresh_btn = secondary_button("Refresh", icon=ft.Icons.REFRESH_ROUNDED, on_click=self._on_manual_refresh)

        self.root = self._build()

    def _update_polling_badge(self) -> None:
        if self._polling_active:
            self.polling_badge.content = build_tag_chip("Live · 2s", color=ACCENT_CYAN)
        else:
            self.polling_badge.content = build_tag_chip("Standby", color=TEXT_MUTED)

    def _build(self) -> ft.Control:
        self._update_polling_badge()
        header = build_page_header(
            title="Live Collection Monitor",
            subtitle="Real-time crawler worker controls, throughput counters, and structured event stream",
            badge=self.polling_badge,
            actions=[self.loading_indicator, self.refresh_btn],
        )

        controls_card = build_section_card(
            content=ft.Column(
                spacing=14,
                controls=[
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        wrap=True,
                        spacing=12,
                        run_spacing=10,
                        controls=[
                            ft.Column(spacing=4, controls=[self.status_badge_row, self.job_subtitle]),
                            ft.Row(
                                spacing=8,
                                wrap=True,
                                controls=[self.pause_btn, self.resume_btn, self.stop_btn],
                            ),
                        ],
                    ),
                    ft.Column(
                        spacing=6,
                        controls=[
                            ft.Row(
                                spacing=12,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                controls=[
                                    ft.Container(content=self.progress_bar, expand=True),
                                    self.progress_label,
                                ],
                            ),
                            self.progress_detail,
                        ],
                    ),
                ],
            )
        )

        logs_card = build_section_card(
            title="Structured Activity Logs",
            subtitle="Live worker events, policy checks, and parser diagnostics",
            header_right=self.log_filter_row,
            content=ft.Container(
                bgcolor=BG_INPUT,
                border=ft.Border.all(1, BORDER_SUBTLE),
                border_radius=ft.BorderRadius.all(RADIUS_MD),
                padding=ft.Padding.all(10),
                content=self.log_console_host,
            ),
        )

        jobs_card = build_section_card(
            title="Recent Collection Jobs",
            subtitle="Latest historical runs persisted in PostgreSQL",
            content=self.jobs_host,
        )

        self.apply_status({})
        self.apply_jobs([])
        return ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            spacing=16,
            controls=[
                header,
                controls_card,
                self.error_banner,
                self.counters_row,
                logs_card,
                jobs_card,
            ],
        )

    def _rebuild_log_filter_chips(self) -> None:
        levels = ("ALL", "INFO", "WARNING", "ERROR")
        chips: list[ft.Control] = []
        for lvl in levels:
            active = self._log_level_filter == lvl
            color = (
                COLOR_ERROR
                if lvl == "ERROR"
                else (COLOR_WARNING if lvl == "WARNING" else (COLOR_SUCCESS if lvl == "INFO" else ACCENT_PRIMARY))
            )
            chip = ft.Container(
                bgcolor=ft.Colors.with_opacity(0.16, color) if active else BG_INPUT,
                border=ft.Border.all(
                    1,
                    ft.Colors.with_opacity(0.45, color) if active else BORDER_SUBTLE,
                ),
                border_radius=ft.BorderRadius.all(RADIUS_PILL),
                padding=ft.Padding.symmetric(horizontal=10, vertical=4),
                ink=True,
                on_click=lambda _e, target=lvl: self._set_log_filter(target),
                content=ft.Text(
                    lvl,
                    size=11,
                    weight=ft.FontWeight.W_600 if active else ft.FontWeight.W_500,
                    color=color if active else TEXT_SECONDARY,
                ),
            )
            chips.append(chip)
        self.log_filter_row.controls = chips

    def _set_log_filter(self, level: str) -> None:
        self._log_level_filter = level
        self._rebuild_log_filter_chips()
        self._render_logs()
        if self.page is not None:
            self.page.update()

    def _render_logs(self) -> None:
        filtered = [
            entry
            for entry in self._last_logs
            if self._log_level_filter == "ALL"
            or str(entry.get("level", "INFO")).upper() == self._log_level_filter
        ]

        log_controls: list[ft.Control] = []
        for entry in filtered[:50]:
            lvl = str(entry.get("level", "INFO")).upper()
            lvl_color = COLOR_ERROR if lvl == "ERROR" else (COLOR_WARNING if lvl == "WARNING" else COLOR_SUCCESS)
            ts = format_timestamp(entry.get("timestamp"), fallback="—")
            log_controls.append(
                ft.Container(
                    bgcolor=BG_ELEVATED,
                    border=ft.Border.all(1, BORDER_SUBTLE),
                    border_radius=ft.BorderRadius.all(6),
                    padding=ft.Padding.symmetric(horizontal=10, vertical=7),
                    content=ft.Row(
                        spacing=10,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Text(ts, size=11, font_family=FONT_MONO, color=TEXT_MUTED),
                            build_tag_chip(lvl, color=lvl_color, mono=True),
                            ft.Text(
                                str(entry.get("event", "")),
                                size=11,
                                font_family=FONT_MONO,
                                color=ACCENT_CYAN,
                                weight=ft.FontWeight.W_600,
                            ),
                            ft.Text(str(entry.get("message", "")), size=12, color=TEXT_PRIMARY, expand=True),
                        ],
                    ),
                )
            )

        if log_controls:
            self.log_list.controls = log_controls
            self.log_console_host.content = self.log_list
        else:
            self.log_list.controls = []
            msg = (
                f"No {self._log_level_filter} events in recent logs."
                if self._log_level_filter != "ALL" and self._last_logs
                else "Structured crawler events will appear here when a job runs."
            )
            self.log_empty_state = build_empty_state(
                title="No matching logs",
                description=msg,
                icon=ft.Icons.TERMINAL_ROUNDED,
                height=280,
            )
            self.log_console_host.content = self.log_empty_state

    def apply_status(self, payload: dict[str, Any]) -> None:
        is_running = bool(payload.get("is_running", False))
        worker_state = str(payload.get("worker_state", "idle") or "idle")
        job = payload.get("active_job") or {}
        self._last_logs = list(payload.get("recent_logs") or [])

        self.state.active_worker_state = worker_state
        if self.state.on_status_change:
            self.state.on_status_change()

        job_id = job.get("job_id")
        self.status_badge_row.controls = [
            ft.Text(
                f"Job {job_id}" if job_id else "No Active Job",
                size=16,
                weight=ft.FontWeight.BOLD,
                font_family=FONT_MONO if job_id else None,
                color=TEXT_PRIMARY,
            ),
            build_status_badge(worker_state),
        ]
        self.job_subtitle.value = (
            f"Adapter: {job.get('adapter', '—')}  ·  Mode: {job.get('mode', '—')}  ·  "
            f"Pages Fetched: {job.get('pages_fetched', 0)}"
        )

        pct = float(job.get("progress_percent", 0.0) or 0.0)
        self.progress_bar.value = min(1.0, max(0.0, pct / 100.0))
        self.progress_label.value = f"{pct:.1f}%"

        discovered = int(job.get("records_discovered", 0) or 0)
        processed = int(job.get("records_processed", 0) or 0)
        self.progress_detail.value = (
            f"Processed {processed:,} of {discovered:,} discovered listings"
            if job_id
            else "Start a collection job from Crawler Config to monitor real-time progress."
        )

        self.pause_btn.disabled = not (is_running and worker_state == "running")
        self.resume_btn.disabled = not (is_running and worker_state == "paused")
        self.stop_btn.disabled = not is_running

        stop_reason = job.get("stop_reason")
        if stop_reason and worker_state in {"stopped_restricted", "failed", "stopped"}:
            self.error_banner.visible = True
            self.error_banner.content = build_callout_banner(
                title="Job Halted",
                message=f"Stop Reason: {stop_reason}",
                variant="error" if worker_state != "stopped" else "warning",
            )
        else:
            self.error_banner.visible = False

        cnt_col = {"xs": 6, "sm": 4, "lg": 2}
        self.counters_row.controls = [
            build_kpi_card("Discovered", format_int(discovered), "", ft.Icons.SEARCH_ROUNDED, COLOR_INFO, compact=True, col=cnt_col),
            build_kpi_card("Processed", format_int(processed), "", ft.Icons.SETTINGS_OUTLINED, ACCENT_PRIMARY, compact=True, col=cnt_col),
            build_kpi_card("Saved (Valid)", format_int(job.get("records_saved", 0)), "", ft.Icons.SAVE_OUTLINED, COLOR_SUCCESS, compact=True, col=cnt_col),
            build_kpi_card("Updated", format_int(job.get("records_updated", 0)), "", ft.Icons.UPDATE_ROUNDED, ACCENT_CYAN, compact=True, col=cnt_col),
            build_kpi_card("Rejected", format_int(job.get("records_rejected", 0)), "", ft.Icons.FLAG_OUTLINED, COLOR_WARNING, compact=True, col=cnt_col),
            build_kpi_card("Errors", format_int(job.get("error_count", 0)), "", ft.Icons.ERROR_OUTLINE_ROUNDED, COLOR_ERROR, compact=True, col=cnt_col),
        ]

        self._rebuild_log_filter_chips()
        self._render_logs()

    def apply_jobs(self, items: list[dict[str, Any]]) -> None:
        if not items:
            self.jobs_table.rows = []
            self.jobs_host.content = build_empty_state(
                title="No historical jobs yet",
                description="Completed and stopped collection runs will appear here.",
                icon=ft.Icons.HISTORY_ROUNDED,
                height=160,
            )
            return

        rows: list[ft.DataRow] = []
        for j in items[:8]:
            jid = str(j.get("job_id") or "")
            short_id = jid[:14] + ("…" if len(jid) > 14 else "")
            rows.append(
                ft.DataRow(
                    cells=[
                        ft.DataCell(ft.Text(short_id, size=12, font_family=FONT_MONO, color=TEXT_PRIMARY, tooltip=jid)),
                        ft.DataCell(ft.Text(str(j.get("adapter") or "—"), size=12, color=TEXT_SECONDARY)),
                        ft.DataCell(ft.Text(str(j.get("mode") or "—"), size=12, color=TEXT_SECONDARY)),
                        ft.DataCell(build_status_badge(str(j.get("status") or "idle"))),
                        ft.DataCell(ft.Text(str(j.get("pages_fetched", 0)), size=12, font_family=FONT_MONO, color=TEXT_PRIMARY)),
                        ft.DataCell(ft.Text(format_int(j.get("records_saved", 0)), size=12, font_family=FONT_MONO, color=COLOR_SUCCESS)),
                        ft.DataCell(ft.Text(format_int(j.get("records_rejected", 0)), size=12, font_family=FONT_MONO, color=COLOR_WARNING)),
                        ft.DataCell(ft.Text(format_timestamp(j.get("start_time")), size=11, font_family=FONT_MONO, color=TEXT_MUTED)),
                    ]
                )
            )
        self.jobs_table.rows = rows
        self.jobs_host.content = ft.Row(scroll=ft.ScrollMode.AUTO, controls=[self.jobs_table])

    async def refresh(self) -> None:
        set_button_loading(self.refresh_btn, True, "Refresh", "Syncing...")
        if self.page is not None:
            self.page.update()
        try:
            payload = await self.api.get_crawler_status()
            self.state.backend_online = True
            self.apply_status(payload)
            try:
                jobs_resp = await self.api.list_jobs(limit=8)
                self.apply_jobs(jobs_resp.get("items") or [])
            except ApiClientError:
                pass
        except ApiClientError as exc:
            self.state.backend_online = False
            if self.state.on_status_change:
                self.state.on_status_change()
            show_toast(self.page, str(exc), is_error=True)
        finally:
            set_button_loading(self.refresh_btn, False, "Refresh")
            if self.page is not None:
                self.page.update()

    def start_polling(self) -> None:
        if self._polling_active:
            return
        self._polling_active = True
        self._update_polling_badge()
        if self.page is not None:
            self.page.run_task(self._poll_loop)

    def stop_polling(self) -> None:
        self._polling_active = False
        self._update_polling_badge()

    async def _poll_loop(self) -> None:
        while self._polling_active:
            try:
                payload = await self.api.get_crawler_status()
                self.state.backend_online = True
                self.apply_status(payload)
                if self.page is not None:
                    self.page.update()
            except ApiClientError:
                pass
            await asyncio.sleep(2.0)

    async def _on_pause(self, _e: ft.ControlEvent) -> None:
        try:
            res = await self.api.pause_crawler()
            show_toast(self.page, res.get("message", "Crawler paused."), variant="warning")
            await self.refresh()
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)

    async def _on_resume(self, _e: ft.ControlEvent) -> None:
        try:
            res = await self.api.resume_crawler()
            show_toast(self.page, res.get("message", "Crawler resumed."))
            await self.refresh()
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)

    async def _confirm_stop(self) -> None:
        try:
            res = await self.api.stop_crawler()
            show_toast(self.page, res.get("message", "Stopping crawler..."), variant="warning")
            await self.refresh()
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)

    async def _on_stop(self, _e: ft.ControlEvent) -> None:
        open_confirm_dialog(
            self.page,
            title="Stop Active Collection Job?",
            message=(
                "Gracefully stopping halts the crawler after the current request finishes. "
                "Listings already saved remain safely preserved."
            ),
            confirm_label="Stop Job",
            is_destructive=True,
            on_confirm=self._confirm_stop,
        )

    async def _on_manual_refresh(self, _e: ft.ControlEvent) -> None:
        await self.refresh()
