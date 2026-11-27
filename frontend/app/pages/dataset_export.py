"""Screen 6: Dataset Export & Machine Learning Readiness."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import flet as ft

from frontend.app.services.api_client import ApiClient, ApiClientError
from frontend.app.state.app_state import AppState
from frontend.app.theme.tokens import (
    BG_ELEVATED,
    COLOR_INFO,
    COLOR_SUCCESS,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    card_container,
    show_toast,
)


class DatasetExportPage:
    """Screen 6: Export Raw, Cleaned, and ML-Ready datasets to CSV, JSON, or Parquet."""

    def __init__(self, api: ApiClient, state: AppState) -> None:
        self.api = api
        self.state = state
        self.page: ft.Page | None = None

        self.format_dd = ft.Dropdown(
            label="Export Format",
            value="parquet",
            options=[
                ft.dropdown.Option(key="csv", text="CSV (UTF-8 BOM Excel-compatible)"),
                ft.dropdown.Option(key="json", text="JSON (Records array)"),
                ft.dropdown.Option(key="parquet", text="Parquet (Typed Apache Arrow)"),
            ],
            width=280,
        )
        self.tier_dd = ft.Dropdown(
            label="Dataset Tier",
            value="ml_ready",
            options=[
                ft.dropdown.Option(key="ml_ready", text="ML-Ready (Target: price_amount, Leakage-Free)"),
                ft.dropdown.Option(key="cleaned", text="Cleaned (Valid records, optional raw)"),
                ft.dropdown.Option(key="raw", text="Raw (All collected records & flags)"),
            ],
            width=360,
            on_select=self._on_tier_change,
        )
        self.district_dd = ft.Dropdown(
            label="District Filter",
            value="",
            options=[ft.dropdown.Option(key="", text="All Districts")]
            + [ft.dropdown.Option(key=f"منطقه {d}", text=f"منطقه {d}") for d in range(1, 23)],
            width=200,
        )
        self.property_type_dd = ft.Dropdown(
            label="Property Type",
            value="apartment",
            options=[
                ft.dropdown.Option(key="", text="All"),
                ft.dropdown.Option(key="apartment", text="Apartment"),
            ],
            width=180,
        )
        self.date_from_field = ft.TextField(label="Date From (YYYY-MM-DD)", width=180)
        self.date_to_field = ft.TextField(label="Date To (YYYY-MM-DD)", width=180)
        self.min_quality_field = ft.TextField(label="Min Quality Score (0..1)", value="0.0", width=180)
        self.min_price_field = ft.TextField(label="Min Price (Toman)", width=180, keyboard_type=ft.KeyboardType.NUMBER)
        self.max_price_field = ft.TextField(label="Max Price (Toman)", width=180, keyboard_type=ft.KeyboardType.NUMBER)

        self.include_raw_cb = ft.Checkbox(label="Include raw fields (Raw/Cleaned only)", value=False, disabled=True)
        self.exclude_outliers_cb = ft.Checkbox(label="Exclude flagged outliers", value=False)
        self.output_dir_field = ft.TextField(label="Output Directory", value=self.state.export_dir, width=420)

        self.result_summary = ft.Text("Run Preview or Export to inspect dataset schema and row count.", color=TEXT_SECONDARY, size=12)
        self.preview_columns = ft.Text("", color=COLOR_INFO, size=12, selectable=True)
        self.root = self._build()

    def _on_tier_change(self, _e: ft.ControlEvent) -> None:
        is_ml = self.tier_dd.value == "ml_ready"
        self.include_raw_cb.disabled = is_ml
        if is_ml:
            self.include_raw_cb.value = False
        if self.page:
            self.page.update()

    def _build(self) -> ft.Control:
        anti_leakage_banner = ft.Container(
            bgcolor=BG_ELEVATED,
            border=ft.Border.all(1, COLOR_SUCCESS),
            border_radius=ft.BorderRadius.all(10),
            padding=ft.Padding.all(12),
            content=ft.Row(
                spacing=10,
                controls=[
                    ft.Icon(ft.Icons.SHIELD, color=COLOR_SUCCESS),
                    ft.Text(
                        "ML Anti-Leakage Policy: ML-Ready exports use `price_amount` as target and strictly omit "
                        "`price_per_sqm`, `price_per_sqm_raw`, `price_raw`, and `raw_payload`.",
                        color=TEXT_SECONDARY,
                        size=12,
                        expand=True,
                    ),
                ],
            ),
        )

        controls_card = card_container(
            ft.Column(
                spacing=12,
                controls=[
                    ft.Row(wrap=True, spacing=14, controls=[self.format_dd, self.tier_dd, self.district_dd, self.property_type_dd]),
                    ft.Row(
                        wrap=True,
                        spacing=14,
                        controls=[
                            self.date_from_field,
                            self.date_to_field,
                            self.min_quality_field,
                            self.min_price_field,
                            self.max_price_field,
                        ],
                    ),
                    ft.Row(wrap=True, spacing=20, controls=[self.include_raw_cb, self.exclude_outliers_cb]),
                    self.output_dir_field,
                    ft.Row(
                        spacing=12,
                        controls=[
                            ft.OutlinedButton(content="Preview Schema & Count", icon=ft.Icons.PREVIEW, on_click=self._on_preview),
                            ft.FilledButton(content="Export Dataset", icon=ft.Icons.DOWNLOAD, on_click=self._on_export),
                        ],
                    ),
                ],
            )
        )

        result_card = card_container(
            ft.Column(
                spacing=8,
                controls=[
                    ft.Text("Export Summary", size=15, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                    self.result_summary,
                    self.preview_columns,
                ],
            )
        )

        return ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            spacing=14,
            controls=[
                ft.Text("Dataset Export & ML Preparation", size=22, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                anti_leakage_banner,
                controls_card,
                result_card,
            ],
        )

    def _collect_params(self) -> dict[str, Any]:
        def to_int(txt: str | None) -> int | None:
            if not txt or not txt.strip():
                return None
            try:
                return int(txt.strip())
            except ValueError:
                return None

        def to_float(txt: str | None) -> float | None:
            if not txt or not txt.strip():
                return None
            try:
                return float(txt.strip())
            except ValueError:
                return None

        df = (self.date_from_field.value or "").strip()
        dt = (self.date_to_field.value or "").strip()
        return {
            "format": self.format_dd.value or "parquet",
            "dataset_type": self.tier_dd.value or "ml_ready",
            "district": (self.district_dd.value or "").strip() or None,
            "property_type": (self.property_type_dd.value or "").strip() or None,
            "date_from": f"{df}T00:00:00Z" if df and "T" not in df else (df or None),
            "date_to": f"{dt}T23:59:59Z" if dt and "T" not in dt else (dt or None),
            "min_quality_score": to_float(self.min_quality_field.value),
            "min_price": to_int(self.min_price_field.value),
            "max_price": to_int(self.max_price_field.value),
            "include_raw": bool(self.include_raw_cb.value),
            "exclude_outliers": bool(self.exclude_outliers_cb.value),
        }

    async def _on_preview(self, _e: ft.ControlEvent) -> None:
        try:
            params = self._collect_params()
            res = await self.api.preview_export(**params)
            self.result_summary.value = (
                f"Preview ({res.get('dataset_type')}): {res.get('row_count', 0):,} rows | "
                f"{len(res.get('columns', []))} columns"
            )
            self.preview_columns.value = "Columns: " + ", ".join(res.get("columns") or [])
            if self.page:
                self.page.update()
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)

    async def _on_export(self, _e: ft.ControlEvent) -> None:
        try:
            params = self._collect_params()
            fmt = params["format"]
            tier = params["dataset_type"]
            content, headers = await self.api.download_export(**params)
            out_dir = Path((self.output_dir_field.value or self.state.export_dir).strip() or "./exports")
            out_dir.mkdir(parents=True, exist_ok=True)
            ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            out_file = out_dir / f"tehran_{tier}_{ts}.{fmt}"
            out_file.write_bytes(content)

            row_count = headers.get("x-export-row-count") or headers.get("X-Export-Row-Count") or "?"
            self.result_summary.value = (
                f"Saved {row_count} rows ({len(content):,} bytes) to: {out_file.resolve()}"
            )
            show_toast(self.page, f"Export saved: {out_file.name}")
            if self.page:
                self.page.update()
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)

    async def refresh(self) -> None:
        return None
