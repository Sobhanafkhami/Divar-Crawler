"""Screen 5: Data Quality inspection, flag filtering, and flagged subset export."""

from __future__ import annotations

from math import ceil
from pathlib import Path
from typing import Any

import flet as ft

from frontend.app.components.kpi_card import build_kpi_card
from frontend.app.components.listing_detail_dialog import open_listing_detail_dialog
from frontend.app.components.status_badge import build_flag_pill
from frontend.app.components.ui_kit import (
    build_data_table,
    build_empty_state,
    build_error_state,
    build_loading_indicator,
    build_page_header,
    build_section_card,
    build_tag_chip,
    ghost_button,
    secondary_button,
    set_button_loading,
    styled_dropdown,
)
from frontend.app.services.api_client import ApiClient, ApiClientError
from frontend.app.state.app_state import AppState
from frontend.app.theme.tokens import (
    ACCENT_PRIMARY,
    BG_INPUT,
    COLOR_ERROR,
    COLOR_INFO,
    COLOR_SUCCESS,
    COLOR_WARNING,
    FONT_MONO,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    format_int,
    format_toman,
    show_toast,
)


class DataQualityPage:
    """Screen 5: Displays quality issue counts, clickable flag filters, and flagged records."""

    PAGE_SIZE = 50

    def __init__(self, api: ApiClient, state: AppState) -> None:
        self.api = api
        self.state = state
        self.page: ft.Page | None = None
        self.current_page = 1
        self.total_pages = 1
        self._last_payload: dict[str, Any] = {}

        self.health_bar_host = ft.Container()
        self.issues_grid = ft.ResponsiveRow(spacing=12, run_spacing=12)
        self.loading_indicator = build_loading_indicator("Auditing quality...", visible=False)
        self.error_slot = ft.Container(visible=False)

        self.export_btn = secondary_button(
            "Export Flagged CSV",
            icon=ft.Icons.DOWNLOAD_ROUNDED,
            on_click=self._on_export_flagged,
        )
        self.refresh_btn = secondary_button(
            "Refresh",
            icon=ft.Icons.REFRESH_ROUNDED,
            on_click=self._on_refresh_click,
        )

        self.flag_dd = styled_dropdown(
            label="Filter by Quality Flag",
            value="",
            options=[
                ft.dropdown.Option(key="", text="All Flagged Records"),
                ft.dropdown.Option(key="missing_price", text="missing_price"),
                ft.dropdown.Option(key="invalid_price", text="invalid_price"),
                ft.dropdown.Option(key="ambiguous_currency", text="ambiguous_currency"),
                ft.dropdown.Option(key="invalid_area", text="invalid_area"),
                ft.dropdown.Option(key="duplicate_listing", text="duplicate_listing"),
                ft.dropdown.Option(key="suspicious_price", text="suspicious_price"),
                ft.dropdown.Option(key="incomplete_location", text="incomplete_location"),
                ft.dropdown.Option(key="incomplete_characteristics", text="incomplete_characteristics"),
                ft.dropdown.Option(key="price_per_sqm_mismatch", text="price_per_sqm_mismatch"),
            ],
            width=260,
            on_select=self._on_flag_select,
        )

        self.pagination_label = ft.Text("0 flagged records", size=12, color=TEXT_SECONDARY)
        self.prev_btn = secondary_button(
            "Previous",
            icon=ft.Icons.CHEVRON_LEFT_ROUNDED,
            on_click=self._on_prev_page,
            disabled=True,
        )
        self.next_btn = secondary_button(
            "Next",
            icon=ft.Icons.CHEVRON_RIGHT_ROUNDED,
            on_click=self._on_next_page,
            disabled=True,
        )

        self.table = build_data_table(
            column_spacing=16,
            columns=[
                ft.DataColumn(label=ft.Text("Listing ID")),
                ft.DataColumn(label=ft.Text("Neighborhood")),
                ft.DataColumn(label=ft.Text("Area"), numeric=True),
                ft.DataColumn(label=ft.Text("Price (Raw)")),
                ft.DataColumn(label=ft.Text("Score"), numeric=True),
                ft.DataColumn(label=ft.Text("Flags")),
                ft.DataColumn(label=ft.Text("Link")),
                ft.DataColumn(label=ft.Text("Inspect")),
            ],
        )
        self.table_scroll_row = ft.Row(scroll=ft.ScrollMode.AUTO, controls=[self.table])
        self.empty_state_holder = build_empty_state(
            title="No flagged listings in this filter",
            description="Select another quality flag or click a metric card above to inspect records.",
            icon=ft.Icons.FACT_CHECK_OUTLINED,
            height=220,
        )
        self.table_host = ft.Container(content=self.empty_state_holder)
        self.root = self._build()

    def _build(self) -> ft.Control:
        header = build_page_header(
            title="Data Quality & Anomaly Audit",
            subtitle="Inspect validation flags, dataset health score, and preserved anomalous records",
            actions=[self.loading_indicator, self.export_btn, self.refresh_btn],
        )

        self.apply_quality_data({})

        flagged_header_right = ft.Row(
            spacing=10,
            tight=True,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                self.flag_dd,
                self.prev_btn,
                self.next_btn,
            ],
        )

        flagged_card = build_section_card(
            title="Flagged Listings",
            subtitle="Preserved with audit flags — never silently deleted",
            header_right=flagged_header_right,
            content=ft.Column(
                spacing=10,
                controls=[
                    self.pagination_label,
                    self.table_host,
                ],
            ),
        )

        return ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            spacing=16,
            controls=[
                header,
                self.error_slot,
                self.health_bar_host,
                self.issues_grid,
                flagged_card,
            ],
        )

    def _on_issue_card_click(self, flag_key: str) -> None:
        current = (self.flag_dd.value or "").strip()
        self.flag_dd.value = "" if current == flag_key else flag_key
        self.current_page = 1
        if self.page is not None:
            self.page.run_task(self.refresh)
        else:
            self.apply_quality_data(self._last_payload)

    def apply_quality_data(self, payload: dict[str, Any]) -> None:
        self._last_payload = payload
        s = payload.get("live_summary") or {}
        active_flag = (self.flag_dd.value or "").strip()

        total_records = int(s.get("total_records", 0) or 0)
        valid_records = int(s.get("valid_records", 0) or 0)
        rejected_records = int(s.get("rejected_records", 0) or 0)
        avg_score = float(s.get("average_quality_score", 0.0) or 0.0)
        valid_ratio = (valid_records / total_records) if total_records > 0 else 0.0
        health_color = COLOR_SUCCESS if valid_ratio >= 0.85 else (COLOR_WARNING if valid_ratio >= 0.6 else COLOR_ERROR)

        self.health_bar_host.content = build_section_card(
            padding=16,
            content=ft.Column(
                spacing=10,
                controls=[
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=12,
                        controls=[
                            ft.Row(
                                spacing=10,
                                tight=True,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                controls=[
                                    ft.Text("Dataset Health Overview", size=14, weight=ft.FontWeight.W_600, color=TEXT_PRIMARY),
                                    build_tag_chip(f"Avg Score {avg_score:.2f}", color=ACCENT_PRIMARY, mono=True),
                                ],
                            ),
                            ft.Row(
                                spacing=16,
                                tight=True,
                                controls=[
                                    ft.Text(f"Total: {format_int(total_records)}", size=12, color=TEXT_SECONDARY),
                                    ft.Text(f"Valid: {format_int(valid_records)} ({valid_ratio * 100:.1f}%)", size=12, color=COLOR_SUCCESS),
                                    ft.Text(f"Rejected: {format_int(rejected_records)}", size=12, color=COLOR_ERROR),
                                ],
                            ),
                        ],
                    ),
                    ft.ProgressBar(
                        value=valid_ratio,
                        bar_height=8,
                        border_radius=ft.BorderRadius.all(4),
                        color=health_color,
                        bgcolor=BG_INPUT,
                    ),
                ],
            ),
        )

        issue_specs = [
            ("missing_price", "Missing Price", s.get("missing_price_count", 0), "Negotiable / absent · Click to filter", ft.Icons.MONEY_OFF_ROUNDED, COLOR_WARNING),
            ("invalid_price", "Invalid Prices", s.get("invalid_price_count", 0), "Zero or negative · Click to filter", ft.Icons.ERROR_OUTLINE_ROUNDED, COLOR_ERROR),
            ("ambiguous_currency", "Ambiguous Currency", s.get("ambiguous_currency_count", 0), "Missing Toman/Rial · Click to filter", ft.Icons.HELP_OUTLINE_ROUNDED, COLOR_WARNING),
            ("duplicate_listing", "Duplicate Listings", s.get("duplicate_listing_count", 0), "Fingerprint match · Click to filter", ft.Icons.CONTENT_COPY_ROUNDED, COLOR_ERROR),
            ("suspicious_price", "Suspicious / Outliers", s.get("suspicious_price_count", 0), "Domain / IQR bounds · Click to filter", ft.Icons.REPORT_PROBLEM_OUTLINED, COLOR_ERROR),
            ("invalid_area", "Invalid Area", s.get("invalid_area_count", 0), "Outside 15–2000 m² · Click to filter", ft.Icons.SQUARE_FOOT_ROUNDED, COLOR_ERROR),
            ("incomplete_location", "Incomplete Location", s.get("incomplete_location_count", 0), "Unmapped district · Click to filter", ft.Icons.LOCATION_OFF_OUTLINED, COLOR_INFO),
            ("incomplete_characteristics", "Incomplete Specs", s.get("incomplete_characteristics_count", 0), "Missing beds/year · Click to filter", ft.Icons.FACT_CHECK_OUTLINED, ACCENT_PRIMARY),
        ]

        card_col = {"xs": 12, "sm": 6, "lg": 3}
        self.issues_grid.controls = [
            build_kpi_card(
                title=title,
                value=format_int(count),
                subtitle=sub,
                icon=icon,
                accent=accent,
                compact=True,
                selected=(active_flag == flag_key),
                on_click=lambda _e, fk=flag_key: self._on_issue_card_click(fk),
                col=card_col,
            )
            for flag_key, title, count, sub, icon, accent in issue_specs
        ]

        flagged_items = payload.get("flagged_listings") or []
        flagged_total = int(payload.get("flagged_total", len(flagged_items)) or 0)
        self.total_pages = max(1, ceil(flagged_total / self.PAGE_SIZE)) if flagged_total else 1
        if self.current_page > self.total_pages:
            self.current_page = self.total_pages

        filter_desc = f"flag '{active_flag}'" if active_flag else "all flags"
        self.pagination_label.value = (
            f"{flagged_total:,} flagged records ({filter_desc}) · Page {self.current_page} / {self.total_pages}"
        )
        self.prev_btn.disabled = self.current_page <= 1
        self.next_btn.disabled = self.current_page >= self.total_pages

        rows: list[ft.DataRow] = []
        for item in flagged_items:
            lid = str(item.get("listing_id", ""))
            source_url = str(item.get("source_url") or (f"https://divar.ir/v/{lid}" if lid else ""))
            flags = [str(f) for f in (item.get("quality_flags") or [])]
            score = float(item.get("quality_score", 0.0) or 0.0)
            score_color = COLOR_SUCCESS if score >= 0.8 else (COLOR_WARNING if score >= 0.5 else COLOR_ERROR)
            area_val = item.get("area_sqm")
            area_str = f"{area_val:g}" if area_val is not None else "—"

            rows.append(
                ft.DataRow(
                    cells=[
                        ft.DataCell(ft.Text(lid, size=12, font_family=FONT_MONO, color=TEXT_SECONDARY)),
                        ft.DataCell(
                            ft.Text(
                                str(item.get("neighborhood") or item.get("neighborhood_raw") or "—"),
                                size=12,
                                color=TEXT_PRIMARY,
                            )
                        ),
                        ft.DataCell(ft.Text(area_str, size=12, font_family=FONT_MONO, color=TEXT_PRIMARY)),
                        ft.DataCell(
                            ft.Text(
                                str(item.get("price_raw") or format_toman(item.get("price_amount"))),
                                size=12,
                                color=TEXT_PRIMARY,
                            )
                        ),
                        ft.DataCell(build_tag_chip(f"{score:.2f}", color=score_color, mono=True)),
                        ft.DataCell(
                            ft.Row(
                                wrap=True,
                                spacing=4,
                                run_spacing=4,
                                controls=[build_flag_pill(f) for f in flags] or [ft.Text("—", size=12, color=TEXT_MUTED)],
                            )
                        ),
                        ft.DataCell(
                            ghost_button(
                                "Open Ad",
                                icon=ft.Icons.OPEN_IN_NEW_ROUNDED,
                                url=source_url or None,
                                tooltip=source_url,
                                disabled=not bool(source_url),
                                color=COLOR_INFO,
                            )
                        ),
                        ft.DataCell(
                            secondary_button(
                                "Inspect",
                                icon=ft.Icons.VISIBILITY_OUTLINED,
                                on_click=lambda _e, target_id=lid: self._schedule_inspect(target_id),
                            )
                        ),
                    ]
                )
            )
        self.table.rows = rows
        self.table_host.content = self.table_scroll_row if rows else self.empty_state_holder

    def _schedule_inspect(self, listing_id: str) -> None:
        if self.page is not None:
            self.page.run_task(self._inspect_listing, listing_id)

    async def _inspect_listing(self, listing_id: str) -> None:
        try:
            detail = await self.api.get_listing_detail(listing_id)
            if self.page is not None:
                open_listing_detail_dialog(self.page, detail)
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)

    async def _on_flag_select(self, _e: ft.ControlEvent) -> None:
        self.current_page = 1
        await self.refresh()

    async def _on_refresh_click(self, _e: ft.ControlEvent) -> None:
        await self.refresh()

    async def _on_prev_page(self, _e: ft.ControlEvent) -> None:
        if self.current_page > 1:
            self.current_page -= 1
            await self.refresh()

    async def _on_next_page(self, _e: ft.ControlEvent) -> None:
        if self.current_page < self.total_pages:
            self.current_page += 1
            await self.refresh()

    async def _on_export_flagged(self, _e: ft.ControlEvent) -> None:
        set_button_loading(self.export_btn, True, "Export Flagged CSV", "Exporting...")
        if self.page is not None:
            self.page.update()

        try:
            selected_flag = (self.flag_dd.value or "").strip() or None
            content, _ = await self.api.download_export(
                format="csv",
                dataset_type="raw",
                quality_flag=selected_flag,
                include_raw=True,
            )
            export_dir = Path(self.state.export_dir)
            export_dir.mkdir(parents=True, exist_ok=True)
            suffix = selected_flag or "all_flagged"
            out_path = export_dir / f"quality_{suffix}.csv"
            out_path.write_bytes(content)
            show_toast(self.page, f"Exported flagged dataset to {out_path}")
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)
        finally:
            set_button_loading(self.export_btn, False, "Export Flagged CSV")
            if self.page is not None:
                self.page.update()

    async def refresh(self) -> None:
        self.loading_indicator.visible = True
        set_button_loading(self.refresh_btn, True, "Refresh", "Auditing...")
        if self.page is not None:
            self.page.update()

        try:
            selected_flag = (self.flag_dd.value or "").strip() or None
            payload = await self.api.get_data_quality(
                quality_flag=selected_flag,
                page=self.current_page,
                page_size=self.PAGE_SIZE,
            )
            self.state.backend_online = True
            self.error_slot.visible = False
            self.apply_quality_data(payload)
            if self.state.on_status_change:
                self.state.on_status_change()
        except ApiClientError as exc:
            self.state.backend_online = False
            self.error_slot.visible = True
            self.error_slot.content = build_error_state(
                title="Failed to load data quality audit",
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
