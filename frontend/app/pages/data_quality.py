"""Screen 5: Data Quality inspection, flag filtering, and flagged subset export."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import flet as ft

from frontend.app.components.kpi_card import build_kpi_card
from frontend.app.components.listing_detail_dialog import open_listing_detail_dialog
from frontend.app.services.api_client import ApiClient, ApiClientError
from frontend.app.state.app_state import AppState
from frontend.app.theme.tokens import (
    ACCENT_PRIMARY,
    BG_ELEVATED,
    COLOR_ERROR,
    COLOR_INFO,
    COLOR_WARNING,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    card_container,
    format_int,
    format_toman,
    show_toast,
)


class DataQualityPage:
    """Screen 5: Displays quality issue counts, filterable flagged records, and subset export."""

    def __init__(self, api: ApiClient, state: AppState) -> None:
        self.api = api
        self.state = state
        self.page: ft.Page | None = None

        self.row_1 = ft.Row(spacing=10)
        self.row_2 = ft.Row(spacing=10)
        self.flag_dd = ft.Dropdown(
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
            width=280,
            on_select=self._on_flag_select,
        )
        self.table = ft.DataTable(
            heading_row_color=BG_ELEVATED,
            column_spacing=16,
            columns=[
                ft.DataColumn(label="Listing ID"),
                ft.DataColumn(label="Neighborhood"),
                ft.DataColumn(label="Area"),
                ft.DataColumn(label="Price (Raw)"),
                ft.DataColumn(label="Score", numeric=True),
                ft.DataColumn(label="Flags"),
                ft.DataColumn(label="Link"),
                ft.DataColumn(label="Inspect"),
            ],
            rows=[],
        )
        self.root = self._build()

    def _build(self) -> ft.Control:
        self.apply_quality_data({})
        return ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            spacing=14,
            controls=[
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Text("Data Quality & Anomaly Audit", size=22, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                        ft.Row(
                            spacing=10,
                            controls=[
                                self.flag_dd,
                                ft.OutlinedButton(content="Export Flagged CSV", icon=ft.Icons.DOWNLOAD, on_click=self._on_export_flagged),
                                ft.FilledButton(content="Refresh", icon=ft.Icons.REFRESH, on_click=self._on_refresh_click),
                            ],
                        ),
                    ],
                ),
                self.row_1,
                self.row_2,
                card_container(
                    ft.Column(
                        spacing=8,
                        controls=[
                            ft.Text("Flagged Listings (Preserved, Never Silently Deleted)", size=15, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                            ft.Row(scroll=ft.ScrollMode.AUTO, controls=[self.table]),
                        ],
                    )
                ),
            ],
        )

    def apply_quality_data(self, payload: dict[str, Any]) -> None:
        s = payload.get("live_summary") or {}
        self.row_1.controls = [
            build_kpi_card("Missing Price", format_int(s.get("missing_price_count", 0)), "Negotiable / absent", ft.Icons.MONEY_OFF, COLOR_WARNING),
            build_kpi_card("Invalid Prices", format_int(s.get("invalid_price_count", 0)), "Zero or negative", ft.Icons.ERROR, COLOR_ERROR),
            build_kpi_card("Ambiguous Currency", format_int(s.get("ambiguous_currency_count", 0)), "Missing Toman/Rial", ft.Icons.HELP_OUTLINE, COLOR_WARNING),
            build_kpi_card("Duplicate Listings", format_int(s.get("duplicate_listing_count", 0)), "Content fingerprint match", ft.Icons.CONTENT_COPY, COLOR_ERROR),
        ]
        self.row_2.controls = [
            build_kpi_card("Suspicious / Outliers", format_int(s.get("suspicious_price_count", 0)), "Domain or IQR bounds", ft.Icons.REPORT_PROBLEM, COLOR_ERROR),
            build_kpi_card("Invalid Area", format_int(s.get("invalid_area_count", 0)), "Outside 15-2000 sqm", ft.Icons.SQUARE_FOOT, COLOR_ERROR),
            build_kpi_card("Incomplete Location", format_int(s.get("incomplete_location_count", 0)), "Unmapped district/nb", ft.Icons.LOCATION_OFF, COLOR_INFO),
            build_kpi_card("Incomplete Specs", format_int(s.get("incomplete_characteristics_count", 0)), f"Avg Score: {s.get('average_quality_score', 0.0):.2f}", ft.Icons.FACT_CHECK, ACCENT_PRIMARY),
        ]

        rows: list[ft.DataRow] = []
        for item in payload.get("flagged_listings") or []:
            lid = str(item.get("listing_id", ""))
            source_url = str(item.get("source_url") or (f"https://divar.ir/v/{lid}" if lid else ""))
            flags_str = ", ".join(item.get("quality_flags") or [])
            rows.append(
                ft.DataRow(
                    cells=[
                        ft.DataCell(ft.Text(lid, size=12, color=TEXT_PRIMARY)),
                        ft.DataCell(ft.Text(str(item.get("neighborhood") or item.get("neighborhood_raw") or "—"), size=12, color=TEXT_SECONDARY)),
                        ft.DataCell(ft.Text(str(item.get("area_sqm") or "—"), size=12, color=TEXT_PRIMARY)),
                        ft.DataCell(ft.Text(str(item.get("price_raw") or format_toman(item.get("price_amount"))), size=12, color=TEXT_PRIMARY)),
                        ft.DataCell(ft.Text(f"{float(item.get('quality_score', 0.0)):.2f}", size=12, color=TEXT_PRIMARY)),
                        ft.DataCell(ft.Text(flags_str, size=11, color=COLOR_WARNING)),
                        ft.DataCell(
                            ft.TextButton(
                                content="Open Ad",
                                icon=ft.Icons.OPEN_IN_NEW,
                                url=source_url or None,
                                tooltip=source_url,
                                disabled=not bool(source_url),
                            )
                        ),
                        ft.DataCell(
                            ft.OutlinedButton(
                                content="Inspect",
                                on_click=lambda _e, target_id=lid: self._schedule_inspect(target_id),
                            )
                        ),
                    ]
                )
            )
        self.table.rows = rows

    def _schedule_inspect(self, listing_id: str) -> None:
        if self.page:
            self.page.run_task(self._inspect_listing, listing_id)

    async def _inspect_listing(self, listing_id: str) -> None:
        try:
            detail = await self.api.get_listing_detail(listing_id)
            if self.page:
                open_listing_detail_dialog(self.page, detail)
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)

    async def _on_flag_select(self, _e: ft.ControlEvent) -> None:
        await self.refresh()

    async def _on_refresh_click(self, _e: ft.ControlEvent) -> None:
        await self.refresh()

    async def _on_export_flagged(self, _e: ft.ControlEvent) -> None:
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

    async def refresh(self) -> None:
        try:
            selected_flag = (self.flag_dd.value or "").strip() or None
            payload = await self.api.get_data_quality(quality_flag=selected_flag)
            self.apply_quality_data(payload)
            if self.page:
                self.page.update()
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)
