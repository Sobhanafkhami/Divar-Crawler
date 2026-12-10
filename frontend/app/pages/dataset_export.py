"""Screen 6: Dataset Export & Machine Learning Readiness."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import flet as ft

from frontend.app.components.ui_kit import (
    build_callout_banner,
    build_empty_state,
    build_page_header,
    build_section_card,
    build_tag_chip,
    ghost_button,
    primary_button,
    secondary_button,
    set_button_loading,
    styled_checkbox,
    styled_dropdown,
    styled_text_field,
)
from frontend.app.services.api_client import ApiClient, ApiClientError
from frontend.app.state.app_state import AppState
from frontend.app.theme.tokens import (
    ACCENT_CYAN,
    ACCENT_PRIMARY,
    BG_ELEVATED,
    BG_INPUT,
    BORDER_SUBTLE,
    COLOR_INFO,
    COLOR_SUCCESS,
    COLOR_WARNING,
    RADIUS_LG,
    RADIUS_MD,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    format_bytes,
    show_toast,
)

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class DatasetExportPage:
    """Screen 6: Export Raw, Cleaned, and ML-Ready datasets to CSV, JSON, or Parquet."""

    def __init__(self, api: ApiClient, state: AppState) -> None:
        self.api = api
        self.state = state
        self.page: ft.Page | None = None

        self.format_dd = styled_dropdown(
            label="Export Format",
            value="parquet",
            options=[
                ft.dropdown.Option(key="parquet", text="Parquet (Typed Apache Arrow)"),
                ft.dropdown.Option(key="csv", text="CSV (UTF-8 BOM Excel-compatible)"),
                ft.dropdown.Option(key="json", text="JSON (Records array)"),
            ],
            col={"xs": 12, "sm": 6, "md": 3},
        )
        self.tier_dd = styled_dropdown(
            label="Dataset Tier",
            value="ml_ready",
            options=[
                ft.dropdown.Option(key="ml_ready", text="ML-Ready (Target: price_amount)"),
                ft.dropdown.Option(key="cleaned", text="Cleaned (Valid records)"),
                ft.dropdown.Option(key="raw", text="Raw (All collected & flags)"),
            ],
            col={"xs": 12, "sm": 6, "md": 4},
            on_select=self._on_tier_change,
        )
        self.district_dd = styled_dropdown(
            label="District Filter",
            value="",
            options=[ft.dropdown.Option(key="", text="All Districts")]
            + [ft.dropdown.Option(key=f"منطقه {d}", text=f"منطقه {d}") for d in range(1, 23)],
            col={"xs": 12, "sm": 6, "md": 3},
        )
        self.property_type_dd = styled_dropdown(
            label="Property Type",
            value="apartment",
            options=[
                ft.dropdown.Option(key="", text="All"),
                ft.dropdown.Option(key="apartment", text="Apartment"),
            ],
            col={"xs": 12, "sm": 6, "md": 2},
        )

        self.date_from_field = styled_text_field(
            label="Date From (YYYY-MM-DD)",
            hint_text="2026-11-01",
            col={"xs": 6, "sm": 4, "md": 2},
        )
        self.date_to_field = styled_text_field(
            label="Date To (YYYY-MM-DD)",
            hint_text="2026-12-31",
            col={"xs": 6, "sm": 4, "md": 2},
        )
        self.min_quality_field = styled_text_field(
            label="Min Quality (0.0 – 1.0)",
            value="0.0",
            col={"xs": 12, "sm": 4, "md": 2},
        )
        self.min_price_field = styled_text_field(
            label="Min Price (Toman)",
            col={"xs": 6, "md": 3},
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        self.max_price_field = styled_text_field(
            label="Max Price (Toman)",
            col={"xs": 6, "md": 3},
            keyboard_type=ft.KeyboardType.NUMBER,
        )

        self.include_raw_cb = styled_checkbox(
            label="Include raw fields (Raw / Cleaned only)",
            value=False,
            disabled=True,
        )
        self.include_contacts_cb = styled_checkbox(
            label="Include collected seller phones (Raw / Cleaned only)",
            value=False,
            disabled=True,
        )
        self.include_description_cb = styled_checkbox(
            label="Include listing description & normalized text (for NLP)",
            value=False,
            on_change=self._on_description_option_change,
        )
        self.exclude_outliers_cb = styled_checkbox(
            label="Exclude flagged statistical outliers",
            value=False,
        )
        self.output_dir_field = styled_text_field(
            label="Output Directory",
            value=self.state.export_dir,
            prefix_icon=ft.Icons.FOLDER_OPEN_OUTLINED,
            helper="Local directory where exported files are written",
        )

        self.preview_btn = secondary_button(
            "Preview Schema & Count",
            icon=ft.Icons.PREVIEW_OUTLINED,
            on_click=self._on_preview,
        )
        self.export_btn = primary_button(
            "Export Dataset",
            icon=ft.Icons.DOWNLOAD_ROUNDED,
            on_click=self._on_export,
        )
        self.reset_btn = ghost_button(
            "Reset Filters",
            icon=ft.Icons.RESTART_ALT_ROUNDED,
            on_click=self._on_reset_filters,
        )

        self.policy_banner_host = ft.Container()
        self.tier_cards_row = ft.ResponsiveRow(spacing=12, run_spacing=12)
        self._tier_card_map: dict[str, ft.Container] = {}

        self.result_summary = ft.Text(
            "Run Preview Schema or Export Dataset to inspect matched rows and column schema.",
            color=TEXT_SECONDARY,
            size=13,
        )
        self.preview_columns = ft.Text("", color=COLOR_INFO, size=12, selectable=True)
        self.summary_metrics_row = ft.Row(wrap=True, spacing=8, run_spacing=8)
        self.columns_chip_wrap = ft.Row(wrap=True, spacing=6, run_spacing=6)
        self.export_result_banner = ft.Container(visible=False)
        self.preview_body_host = ft.Container()

        self.root = self._build()

    def _build_tier_cards(self) -> None:
        current = self.tier_dd.value or "ml_ready"
        specs = [
            (
                "ml_ready",
                "ML-Ready",
                "Leakage-free supervised features targeting price_amount. Omits price/sqm and raw text.",
                COLOR_SUCCESS,
                "Recommended",
            ),
            (
                "cleaned",
                "Cleaned",
                "All valid listings passing currency, area, and deduplication checks. Preserves outliers by default.",
                COLOR_INFO,
                None,
            ),
            (
                "raw",
                "Raw Archive",
                "Every collected record including invalid, ambiguous, duplicate, and flagged listings.",
                COLOR_WARNING,
                None,
            ),
        ]

        cards: list[ft.Control] = []
        for key, title, desc, accent, badge_text in specs:
            selected = current == key
            top_controls: list[ft.Control] = [
                ft.Text(title, size=14, weight=ft.FontWeight.W_600, color=TEXT_PRIMARY),
            ]
            if badge_text:
                top_controls.append(build_tag_chip(badge_text, color=accent))

            card = ft.Container(
                col={"xs": 12, "md": 4},
                bgcolor=ft.Colors.with_opacity(0.08, accent) if selected else BG_INPUT,
                border=ft.Border.all(
                    1.5 if selected else 1,
                    accent if selected else BORDER_SUBTLE,
                ),
                border_radius=ft.BorderRadius.all(RADIUS_LG),
                padding=ft.Padding.all(14),
                ink=True,
                on_click=lambda _e, target=key: self._select_tier(target),
                content=ft.Column(
                    spacing=6,
                    controls=[
                        ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=top_controls,
                        ),
                        ft.Text(desc, size=12, color=TEXT_SECONDARY),
                    ],
                ),
            )
            self._tier_card_map[key] = card
            cards.append(card)
        self.tier_cards_row.controls = cards

    def _refresh_policy_banner(self) -> None:
        tier = self.tier_dd.value or "ml_ready"
        if tier == "ml_ready":
            if self.include_description_cb.value:
                msg = (
                    "ML-Ready + NLP mode active: includes PII-sanitized description and normalized_description "
                    "for NLP feature extraction alongside price_amount (target), while strictly omitting "
                    "price_per_sqm, price_per_sqm_raw, price_raw, raw_payload, and seller contacts."
                )
            else:
                msg = (
                    "ML-Ready exports designate price_amount (Toman) as target and strictly omit "
                    "price_per_sqm, price_per_sqm_raw, price_raw, raw_payload, and raw description "
                    "(enable the NLP description checkbox below to include sanitized text)."
                )
            self.policy_banner_host.content = build_callout_banner(
                title="ML Anti-Leakage Policy Enforced",
                message=msg,
                variant="success",
                icon=ft.Icons.SHIELD_OUTLINED,
            )
        elif tier == "cleaned":
            self.policy_banner_host.content = build_callout_banner(
                title="Cleaned Dataset Policy",
                message=(
                    "Excludes blocking defects (missing/invalid price, ambiguous currency, invalid area, duplicates). "
                    "Statistical outliers remain included unless 'Exclude flagged statistical outliers' is checked."
                ),
                variant="info",
                icon=ft.Icons.INFO_OUTLINE_ROUNDED,
            )
        else:
            self.policy_banner_host.content = build_callout_banner(
                title="Raw Diagnostic Archive",
                message=(
                    "Includes all persisted records regardless of validation status, with full quality flags "
                    "for audit, debugging, or custom filtering."
                ),
                variant="warning",
                icon=ft.Icons.WARNING_AMBER_ROUNDED,
            )

    def _sync_tier_state(self) -> None:
        is_ml = self.tier_dd.value == "ml_ready"
        self.include_raw_cb.disabled = is_ml
        self.include_contacts_cb.disabled = is_ml
        if is_ml:
            self.include_raw_cb.value = False
            self.include_contacts_cb.value = False
        self._build_tier_cards()
        self._refresh_policy_banner()

    def _select_tier(self, tier_key: str) -> None:
        self.tier_dd.value = tier_key
        self._sync_tier_state()
        if self.page is not None:
            self.page.update()

    def _on_tier_change(self, _e: ft.ControlEvent) -> None:
        self._sync_tier_state()
        if self.page is not None:
            self.page.update()

    def _on_description_option_change(self, _e: ft.ControlEvent) -> None:
        self._refresh_policy_banner()
        if self.page is not None:
            self.page.update()

    def _on_reset_filters(self, _e: ft.ControlEvent) -> None:
        self.district_dd.value = ""
        self.property_type_dd.value = "apartment"
        self.date_from_field.value = ""
        self.date_from_field.error = None
        self.date_to_field.value = ""
        self.date_to_field.error = None
        self.min_quality_field.value = "0.0"
        self.min_quality_field.error = None
        self.min_price_field.value = ""
        self.min_price_field.error = None
        self.max_price_field.value = ""
        self.max_price_field.error = None
        self.exclude_outliers_cb.value = False
        self.include_description_cb.value = False
        self._refresh_policy_banner()
        if self.page is not None:
            self.page.update()

    def _build(self) -> ft.Control:
        header = build_page_header(
            title="Dataset Export & ML Preparation",
            subtitle="Preview schemas and export leakage-free Tehran housing datasets to Parquet, CSV, or JSON",
        )

        self._sync_tier_state()

        config_card = build_section_card(
            title="Export Configuration",
            subtitle="Choose output format, cohort filters, and destination path",
            content=ft.Column(
                spacing=16,
                controls=[
                    self.tier_cards_row,
                    ft.Divider(height=1, color=BORDER_SUBTLE),
                    ft.ResponsiveRow(
                        spacing=12,
                        run_spacing=12,
                        controls=[
                            self.format_dd,
                            self.tier_dd,
                            self.district_dd,
                            self.property_type_dd,
                        ],
                    ),
                    ft.ResponsiveRow(
                        spacing=12,
                        run_spacing=12,
                        controls=[
                            self.date_from_field,
                            self.date_to_field,
                            self.min_quality_field,
                            self.min_price_field,
                            self.max_price_field,
                        ],
                    ),
                    ft.Row(
                        wrap=True,
                        spacing=24,
                        controls=[
                            self.include_description_cb,
                            self.include_raw_cb,
                            self.include_contacts_cb,
                            self.exclude_outliers_cb,
                        ],
                    ),
                    self.output_dir_field,
                    ft.Container(
                        bgcolor=BG_ELEVATED,
                        border=ft.Border.all(1, BORDER_SUBTLE),
                        border_radius=ft.BorderRadius.all(RADIUS_MD),
                        padding=ft.Padding.symmetric(horizontal=14, vertical=10),
                        content=ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            spacing=12,
                            controls=[
                                self.reset_btn,
                                ft.Row(spacing=10, tight=True, controls=[self.preview_btn, self.export_btn]),
                            ],
                        ),
                    ),
                ],
            ),
        )

        self.preview_body_host.content = build_empty_state(
            title="Schema preview not loaded",
            description="Click 'Preview Schema & Count' to inspect the exact row count and output columns before exporting.",
            icon=ft.Icons.PREVIEW_OUTLINED,
            height=150,
        )

        result_card = build_section_card(
            title="Schema Preview & Export Summary",
            content=ft.Column(
                spacing=12,
                controls=[
                    self.export_result_banner,
                    self.result_summary,
                    self.preview_body_host,
                ],
            ),
        )

        return ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            spacing=16,
            controls=[
                header,
                self.policy_banner_host,
                config_card,
                result_card,
            ],
        )

    def _validate_inputs(self) -> bool:
        valid = True
        for f in (
            self.date_from_field,
            self.date_to_field,
            self.min_quality_field,
            self.min_price_field,
            self.max_price_field,
        ):
            f.error = None

        df = (self.date_from_field.value or "").strip()
        if df and "T" not in df and not _DATE_RE.match(df):
            self.date_from_field.error = "Use YYYY-MM-DD"
            valid = False

        dt = (self.date_to_field.value or "").strip()
        if dt and "T" not in dt and not _DATE_RE.match(dt):
            self.date_to_field.error = "Use YYYY-MM-DD"
            valid = False

        mq = (self.min_quality_field.value or "").strip()
        if mq:
            try:
                q_val = float(mq)
                if not (0.0 <= q_val <= 1.0):
                    self.min_quality_field.error = "0.0 to 1.0"
                    valid = False
            except ValueError:
                self.min_quality_field.error = "Invalid number"
                valid = False

        for pf in (self.min_price_field, self.max_price_field):
            raw = (pf.value or "").strip()
            if raw:
                try:
                    if int(raw) < 0:
                        pf.error = "Must be >= 0"
                        valid = False
                except ValueError:
                    pf.error = "Invalid integer"
                    valid = False

        if valid:
            min_p = (self.min_price_field.value or "").strip()
            max_p = (self.max_price_field.value or "").strip()
            if min_p and max_p and int(min_p) > int(max_p):
                self.max_price_field.error = "Must be >= Min Price"
                valid = False

        if not valid and self.page is not None:
            self.page.update()
        return valid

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
            "include_contacts": bool(self.include_contacts_cb.value),
            "include_description": bool(self.include_description_cb.value),
            "exclude_outliers": bool(self.exclude_outliers_cb.value),
        }

    def apply_preview(self, res: dict[str, Any]) -> None:
        """Render schema preview summary and column chips."""
        tier = str(res.get("dataset_type") or self.tier_dd.value or "ml_ready")
        row_count = int(res.get("row_count", 0) or 0)
        cols = [str(c) for c in (res.get("columns") or [])]

        self.result_summary.value = (
            f"Preview ({tier}): {row_count:,} matched rows · {len(cols)} schema columns"
        )
        self.preview_columns.value = ", ".join(cols)

        self.summary_metrics_row.controls = [
            build_tag_chip(f"Tier: {tier}", color=ACCENT_PRIMARY),
            build_tag_chip(f"Format: {(self.format_dd.value or 'parquet').upper()}", color=ACCENT_CYAN),
            build_tag_chip(f"Rows: {row_count:,}", color=COLOR_SUCCESS if row_count else COLOR_WARNING),
            build_tag_chip(f"Columns: {len(cols)}", color=COLOR_INFO),
        ]

        chips: list[ft.Control] = []
        for col_name in cols:
            if tier == "ml_ready" and col_name == "price_amount":
                chips.append(build_tag_chip("price_amount (TARGET)", color=COLOR_SUCCESS, mono=True))
            elif col_name in {"description", "normalized_description"}:
                chips.append(build_tag_chip(f"{col_name} (NLP)", color=ACCENT_CYAN, mono=True))
            else:
                chips.append(build_tag_chip(col_name, color=TEXT_SECONDARY, mono=True))
        self.columns_chip_wrap.controls = chips

        self.preview_body_host.content = ft.Column(
            spacing=10,
            controls=[
                self.summary_metrics_row,
                ft.Container(
                    bgcolor=BG_INPUT,
                    border=ft.Border.all(1, BORDER_SUBTLE),
                    border_radius=ft.BorderRadius.all(RADIUS_MD),
                    padding=ft.Padding.all(12),
                    content=ft.Column(
                        spacing=8,
                        controls=[
                            ft.Text("EXPORT SCHEMA COLUMNS", size=11, weight=ft.FontWeight.W_600, color=TEXT_MUTED),
                            self.columns_chip_wrap if chips else ft.Text("No columns returned.", size=12, color=TEXT_MUTED),
                        ],
                    ),
                ),
            ],
        )

    async def _on_preview(self, _e: ft.ControlEvent) -> None:
        if not self._validate_inputs():
            show_toast(self.page, "Fix invalid filter fields before previewing.", is_error=True)
            return

        set_button_loading(self.preview_btn, True, "Preview Schema & Count", "Previewing...")
        if self.page is not None:
            self.page.update()

        try:
            params = self._collect_params()
            res = await self.api.preview_export(**params)
            self.apply_preview(res)
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)
        finally:
            set_button_loading(self.preview_btn, False, "Preview Schema & Count")
            if self.page is not None:
                self.page.update()

    async def _on_export(self, _e: ft.ControlEvent) -> None:
        if not self._validate_inputs():
            show_toast(self.page, "Fix invalid filter fields before exporting.", is_error=True)
            return

        set_button_loading(self.export_btn, True, "Export Dataset", "Exporting...")
        if self.page is not None:
            self.page.update()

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
            size_str = format_bytes(len(content))
            self.result_summary.value = (
                f"Saved {row_count} rows ({size_str}) to {out_file.resolve()}"
            )
            self.export_result_banner.visible = True
            self.export_result_banner.content = build_callout_banner(
                title="Dataset Export Complete",
                message=f"Saved {row_count} rows ({size_str}) → {out_file.resolve()}",
                variant="success",
                icon=ft.Icons.CHECK_CIRCLE_OUTLINE_ROUNDED,
            )
            show_toast(self.page, f"Export saved: {out_file.name}")
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)
        finally:
            set_button_loading(self.export_btn, False, "Export Dataset")
            if self.page is not None:
                self.page.update()

    async def refresh(self) -> None:
        return None
