"""Screen 4: Listings Explorer with searchable/filterable table and record inspection."""

from __future__ import annotations

import re
from typing import Any

import flet as ft

from frontend.app.components.listing_detail_dialog import open_listing_detail_dialog
from frontend.app.components.status_badge import build_status_badge
from frontend.app.components.ui_kit import (
    build_data_table,
    build_empty_state,
    build_error_state,
    build_loading_indicator,
    build_page_header,
    build_section_card,
    build_tag_chip,
    ghost_button,
    primary_button,
    secondary_button,
    set_button_loading,
    styled_dropdown,
    styled_text_field,
)
from frontend.app.services.api_client import ApiClient, ApiClientError
from frontend.app.state.app_state import AppState
from frontend.app.theme.tokens import (
    ACCENT_CYAN,
    ACCENT_PRIMARY,
    COLOR_INFO,
    FONT_MONO,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    format_toman,
    show_toast,
)

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class ListingsExplorerPage:
    """Screen 4: Search and filter collected listings, and inspect snapshots/raw values."""

    PAGE_SIZE = 20

    def __init__(self, api: ApiClient, state: AppState) -> None:
        self.api = api
        self.state = state
        self.page: ft.Page | None = None
        self.current_page = 1
        self.total_pages = 1
        self._advanced_open = False

        self.search_field = styled_text_field(
            label="Search title, ID, or neighborhood",
            hint_text="e.g. نیاوران or fixTok01",
            prefix_icon=ft.Icons.SEARCH_ROUNDED,
            col={"xs": 12, "md": 4},
            on_submit=self._on_filter_click,
        )
        self.district_dd = styled_dropdown(
            label="District",
            value="",
            options=[ft.dropdown.Option(key="", text="All Districts")]
            + [ft.dropdown.Option(key=f"منطقه {d}", text=f"منطقه {d}") for d in range(1, 23)],
            col={"xs": 6, "md": 2},
            on_select=self._on_filter_click,
        )
        self.neighborhood_field = styled_text_field(
            label="Neighborhood",
            hint_text="Persian or slug",
            col={"xs": 6, "md": 3},
            on_submit=self._on_filter_click,
        )
        self.validity_dd = styled_dropdown(
            label="Validation Status",
            value="",
            options=[
                ft.dropdown.Option(key="", text="All Records"),
                ft.dropdown.Option(key="true", text="Valid Only"),
                ft.dropdown.Option(key="false", text="Flagged Only"),
            ],
            col={"xs": 6, "md": 3},
            on_select=self._on_filter_click,
        )

        # Advanced filters
        self.min_price_field = styled_text_field(
            label="Min Price (Toman)",
            col={"xs": 6, "sm": 4, "md": 3},
            keyboard_type=ft.KeyboardType.NUMBER,
            on_submit=self._on_filter_click,
        )
        self.max_price_field = styled_text_field(
            label="Max Price (Toman)",
            col={"xs": 6, "sm": 4, "md": 3},
            keyboard_type=ft.KeyboardType.NUMBER,
            on_submit=self._on_filter_click,
        )
        self.min_area_field = styled_text_field(
            label="Min Area (m²)",
            col={"xs": 6, "sm": 4, "md": 2},
            keyboard_type=ft.KeyboardType.NUMBER,
            on_submit=self._on_filter_click,
        )
        self.max_area_field = styled_text_field(
            label="Max Area (m²)",
            col={"xs": 6, "sm": 4, "md": 2},
            keyboard_type=ft.KeyboardType.NUMBER,
            on_submit=self._on_filter_click,
        )
        self.bedrooms_field = styled_text_field(
            label="Beds",
            col={"xs": 6, "sm": 4, "md": 2},
            keyboard_type=ft.KeyboardType.NUMBER,
            on_submit=self._on_filter_click,
        )
        self.min_year_field = styled_text_field(
            label="Min Year",
            col={"xs": 6, "sm": 4, "md": 3},
            keyboard_type=ft.KeyboardType.NUMBER,
            on_submit=self._on_filter_click,
        )
        self.date_from_field = styled_text_field(
            label="From Date (YYYY-MM-DD)",
            hint_text="2026-11-01",
            col={"xs": 6, "sm": 4, "md": 4},
            on_submit=self._on_filter_click,
        )
        self.sort_dd = styled_dropdown(
            label="Sort Order",
            value="collected_at:desc",
            options=[
                ft.dropdown.Option(key="collected_at:desc", text="Newest Collected"),
                ft.dropdown.Option(key="price_amount:desc", text="Price: High → Low"),
                ft.dropdown.Option(key="price_amount:asc", text="Price: Low → High"),
                ft.dropdown.Option(key="area_sqm:desc", text="Area: Largest First"),
                ft.dropdown.Option(key="quality_score:desc", text="Quality Score: Highest"),
            ],
            col={"xs": 12, "sm": 4, "md": 3},
            on_select=self._on_filter_click,
        )
        self.phone_filter_dd = styled_dropdown(
            label="Phone Status",
            value="",
            options=[
                ft.dropdown.Option(key="", text="All Listings"),
                ft.dropdown.Option(key="true", text="With Phone Only"),
                ft.dropdown.Option(key="false", text="Without Phone"),
            ],
            col={"xs": 12, "sm": 4, "md": 2},
            on_select=self._on_filter_click,
        )

        self.advanced_filters_panel = ft.Container(
            visible=False,
            padding=ft.Padding.only(top=8),
            content=ft.ResponsiveRow(
                spacing=12,
                run_spacing=12,
                controls=[
                    self.min_price_field,
                    self.max_price_field,
                    self.min_area_field,
                    self.max_area_field,
                    self.bedrooms_field,
                    self.min_year_field,
                    self.date_from_field,
                    self.sort_dd,
                    self.phone_filter_dd,
                ],
            ),
        )

        self.toggle_filters_btn = ghost_button(
            "More Filters",
            icon=ft.Icons.EXPAND_MORE_ROUNDED,
            on_click=self._on_toggle_advanced,
        )
        self.apply_btn = primary_button(
            "Apply Filters",
            icon=ft.Icons.FILTER_LIST_ROUNDED,
            on_click=self._on_filter_click,
        )
        self.reset_btn = ghost_button(
            "Reset",
            icon=ft.Icons.RESTART_ALT_ROUNDED,
            on_click=self._on_reset_click,
        )

        self.total_badge = ft.Container()
        self.loading_indicator = build_loading_indicator("Loading listings...", visible=False)
        self.phone_queue_btn = secondary_button(
            "Phone Queue",
            icon=ft.Icons.CALL_ROUNDED,
            on_click=self._on_open_phone_queue,
        )
        self.refresh_btn = secondary_button(
            "Refresh",
            icon=ft.Icons.REFRESH_ROUNDED,
            on_click=self._on_refresh_click,
        )

        self.pagination_label = ft.Text("Page 1 / 1 (0 listings)", color=TEXT_SECONDARY, size=12)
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
            column_spacing=18,
            columns=[
                ft.DataColumn(label=ft.Text("ID")),
                ft.DataColumn(label=ft.Text("Title")),
                ft.DataColumn(label=ft.Text("District")),
                ft.DataColumn(label=ft.Text("Neighborhood")),
                ft.DataColumn(label=ft.Text("Area"), numeric=True),
                ft.DataColumn(label=ft.Text("Beds"), numeric=True),
                ft.DataColumn(label=ft.Text("Year"), numeric=True),
                ft.DataColumn(label=ft.Text("Price (Toman)")),
                ft.DataColumn(label=ft.Text("Status")),
                ft.DataColumn(label=ft.Text("Link")),
                ft.DataColumn(label=ft.Text("Phone")),
                ft.DataColumn(label=ft.Text("Inspect")),
            ],
        )
        self.table_scroll_row = ft.Row(scroll=ft.ScrollMode.AUTO, controls=[self.table])
        self.empty_state_holder = build_empty_state(
            title="No listings match your filters",
            description="Try broadening your search terms or resetting active filters.",
            icon=ft.Icons.SEARCH_OFF_ROUNDED,
            action=secondary_button("Reset Filters", icon=ft.Icons.RESTART_ALT_ROUNDED, on_click=self._on_reset_click),
            height=240,
        )
        self.table_host = ft.Container(content=self.empty_state_holder)
        self.error_slot = ft.Container(visible=False)

        self.root = self._build()

    def _build(self) -> ft.Control:
        self.total_badge.content = build_tag_chip("0 listings", color=COLOR_INFO)

        header = build_page_header(
            title="Listings Explorer",
            subtitle="Search, filter, and inspect normalized Tehran residential apartment records",
            badge=self.total_badge,
            actions=[self.loading_indicator, self.phone_queue_btn, self.refresh_btn],
        )

        filter_card = build_section_card(
            content=ft.Column(
                spacing=12,
                controls=[
                    ft.ResponsiveRow(
                        spacing=12,
                        run_spacing=12,
                        controls=[
                            self.search_field,
                            self.district_dd,
                            self.neighborhood_field,
                            self.validity_dd,
                        ],
                    ),
                    self.advanced_filters_panel,
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            self.toggle_filters_btn,
                            ft.Row(
                                spacing=8,
                                tight=True,
                                controls=[self.reset_btn, self.apply_btn],
                            ),
                        ],
                    ),
                ],
            )
        )

        table_card = build_section_card(
            content=ft.Column(
                spacing=12,
                controls=[
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            self.pagination_label,
                            ft.Row(spacing=8, tight=True, controls=[self.prev_btn, self.next_btn]),
                        ],
                    ),
                    self.table_host,
                ],
            )
        )

        return ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            spacing=16,
            controls=[
                header,
                self.error_slot,
                filter_card,
                table_card,
            ],
        )

    def _active_advanced_count(self) -> int:
        count = 0
        for field in (
            self.min_price_field,
            self.max_price_field,
            self.min_area_field,
            self.max_area_field,
            self.bedrooms_field,
            self.min_year_field,
            self.date_from_field,
        ):
            if (field.value or "").strip():
                count += 1
        if self.sort_dd.value and self.sort_dd.value != "collected_at:desc":
            count += 1
        if (self.phone_filter_dd.value or "").strip():
            count += 1
        return count

    def _refresh_toggle_label(self) -> None:
        adv_count = self._active_advanced_count()
        suffix = f" ({adv_count})" if adv_count else ""
        if self._advanced_open:
            self.toggle_filters_btn.content = f"Hide Filters{suffix}"
            self.toggle_filters_btn.icon = ft.Icons.EXPAND_LESS_ROUNDED
        else:
            self.toggle_filters_btn.content = f"More Filters{suffix}"
            self.toggle_filters_btn.icon = ft.Icons.EXPAND_MORE_ROUNDED

    def _on_toggle_advanced(self, _e: ft.ControlEvent) -> None:
        self._advanced_open = not self._advanced_open
        self.advanced_filters_panel.visible = self._advanced_open
        self._refresh_toggle_label()
        if self.page is not None:
            self.page.update()

    def _validate_filters(self) -> bool:
        valid = True
        int_fields = [
            (self.min_price_field, "Invalid integer"),
            (self.max_price_field, "Invalid integer"),
            (self.bedrooms_field, "Invalid integer"),
            (self.min_year_field, "Invalid year"),
        ]
        float_fields = [
            (self.min_area_field, "Invalid number"),
            (self.max_area_field, "Invalid number"),
        ]

        for f, msg in int_fields:
            f.error = None
            raw = (f.value or "").strip()
            if raw:
                try:
                    val = int(raw)
                    if val < 0:
                        f.error = "Must be >= 0"
                        valid = False
                except ValueError:
                    f.error = msg
                    valid = False

        for f, msg in float_fields:
            f.error = None
            raw = (f.value or "").strip()
            if raw:
                try:
                    val = float(raw)
                    if val < 0:
                        f.error = "Must be >= 0"
                        valid = False
                except ValueError:
                    f.error = msg
                    valid = False

        self.date_from_field.error = None
        df = (self.date_from_field.value or "").strip()
        if df and "T" not in df and not _DATE_RE.match(df):
            self.date_from_field.error = "Use YYYY-MM-DD"
            valid = False

        if valid:
            min_p = (self.min_price_field.value or "").strip()
            max_p = (self.max_price_field.value or "").strip()
            if min_p and max_p and int(min_p) > int(max_p):
                self.max_price_field.error = "Must be >= Min Price"
                valid = False

            min_a = (self.min_area_field.value or "").strip()
            max_a = (self.max_area_field.value or "").strip()
            if min_a and max_a and float(min_a) > float(max_a):
                self.max_area_field.error = "Must be >= Min Area"
                valid = False

        if not valid and not self._advanced_open:
            self._advanced_open = True
            self.advanced_filters_panel.visible = True
            self._refresh_toggle_label()

        if not valid and self.page is not None:
            self.page.update()
        return valid

    def _collect_filters(self) -> dict[str, Any]:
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

        date_from = (self.date_from_field.value or "").strip()
        val_choice = (self.validity_dd.value or "").strip()
        is_valid = True if val_choice == "true" else (False if val_choice == "false" else None)
        phone_choice = (self.phone_filter_dd.value or "").strip()
        has_phone = True if phone_choice == "true" else (False if phone_choice == "false" else None)

        sort_raw = self.sort_dd.value or "collected_at:desc"
        if ":" in sort_raw:
            sort_by, sort_order = sort_raw.split(":", 1)
        else:
            sort_by, sort_order = "collected_at", "desc"

        return {
            "search": (self.search_field.value or "").strip() or None,
            "district": (self.district_dd.value or "").strip() or None,
            "neighborhood": (self.neighborhood_field.value or "").strip() or None,
            "is_valid": is_valid,
            "has_phone": has_phone,
            "min_price": to_int(self.min_price_field.value),
            "max_price": to_int(self.max_price_field.value),
            "min_area": to_float(self.min_area_field.value),
            "max_area": to_float(self.max_area_field.value),
            "bedrooms": to_int(self.bedrooms_field.value),
            "min_year": to_int(self.min_year_field.value),
            "date_from": f"{date_from}T00:00:00Z" if date_from and "T" not in date_from else (date_from or None),
            "sort_by": sort_by,
            "sort_order": sort_order,
            "page": self.current_page,
            "page_size": self.PAGE_SIZE,
        }

    def apply_listings(self, payload: dict[str, Any]) -> None:
        items = payload.get("items") or []
        total = int(payload.get("total", 0) or 0)
        self.total_pages = max(1, int(payload.get("total_pages", 1) or 1))
        if self.current_page > self.total_pages:
            self.current_page = self.total_pages

        self.total_badge.content = build_tag_chip(f"{total:,} listings", color=ACCENT_PRIMARY)

        if total == 0:
            self.pagination_label.value = "Showing 0 listings · Page 1 / 1"
        else:
            start_idx = (self.current_page - 1) * self.PAGE_SIZE + 1
            end_idx = min(total, start_idx + len(items) - 1)
            self.pagination_label.value = (
                f"Showing {start_idx:,}–{end_idx:,} of {total:,} · Page {self.current_page} / {self.total_pages}"
            )

        self.prev_btn.disabled = self.current_page <= 1
        self.next_btn.disabled = self.current_page >= self.total_pages

        rows: list[ft.DataRow] = []
        for item in items:
            lid = str(item.get("listing_id", ""))
            source_url = str(item.get("source_url") or (f"https://divar.ir/v/{lid}" if lid else ""))
            status_str = "valid" if item.get("is_valid") else "rejected"
            full_title = str(item.get("title") or "—")
            area_val = item.get("area_sqm")
            area_str = f"{area_val:g}" if area_val is not None else "—"

            rows.append(
                ft.DataRow(
                    cells=[
                        ft.DataCell(ft.Text(lid, size=12, font_family=FONT_MONO, color=TEXT_SECONDARY)),
                        ft.DataCell(
                            ft.Text(
                                full_title,
                                size=12,
                                color=TEXT_PRIMARY,
                                weight=ft.FontWeight.W_500,
                                max_lines=1,
                                overflow=ft.TextOverflow.ELLIPSIS,
                                width=190,
                                tooltip=full_title,
                            )
                        ),
                        ft.DataCell(ft.Text(str(item.get("district") or "—"), size=12, color=TEXT_SECONDARY)),
                        ft.DataCell(ft.Text(str(item.get("neighborhood") or "—"), size=12, color=TEXT_SECONDARY)),
                        ft.DataCell(ft.Text(area_str, size=12, font_family=FONT_MONO, color=TEXT_PRIMARY)),
                        ft.DataCell(
                            ft.Text(
                                str(item.get("bedrooms") if item.get("bedrooms") is not None else "—"),
                                size=12,
                                font_family=FONT_MONO,
                                color=TEXT_PRIMARY,
                            )
                        ),
                        ft.DataCell(
                            ft.Text(
                                str(item.get("construction_year") or "—"),
                                size=12,
                                font_family=FONT_MONO,
                                color=TEXT_PRIMARY,
                            )
                        ),
                        ft.DataCell(
                            ft.Text(
                                format_toman(item.get("price_amount")),
                                size=12,
                                font_family=FONT_MONO,
                                weight=ft.FontWeight.W_600,
                                color=TEXT_PRIMARY,
                            )
                        ),
                        ft.DataCell(build_status_badge(status_str)),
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
                            ft.Text(
                                str(item.get("contact_phone") or "—"),
                                size=12,
                                font_family=FONT_MONO,
                                color=ACCENT_CYAN if item.get("contact_phone") else TEXT_MUTED,
                                selectable=bool(item.get("contact_phone")),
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
        self._refresh_toggle_label()

    def _schedule_inspect(self, listing_id: str) -> None:
        if self.page is not None:
            self.page.run_task(self._inspect_listing, listing_id)

    async def _inspect_listing(self, listing_id: str) -> None:
        try:
            detail = await self.api.get_listing_detail(listing_id)
            if self.page is not None:
                open_listing_detail_dialog(
                    self.page,
                    detail,
                    api=self.api,
                    on_contact_updated=lambda: self.page.run_task(self.refresh) if self.page else None,
                )
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)

    async def refresh(self) -> None:
        self.loading_indicator.visible = True
        set_button_loading(self.refresh_btn, True, "Refresh", "Loading...")
        if self.page is not None:
            self.page.update()

        try:
            payload = await self.api.list_listings(**self._collect_filters())
            self.state.backend_online = True
            self.error_slot.visible = False
            self.apply_listings(payload)
            if self.state.on_status_change:
                self.state.on_status_change()
        except ApiClientError as exc:
            self.state.backend_online = False
            self.error_slot.visible = True
            self.error_slot.content = build_error_state(
                title="Failed to query listings",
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

    def _on_open_phone_queue(self, _e: ft.ControlEvent) -> None:
        if self.state.on_navigate:
            self.state.on_navigate(6)

    async def _on_filter_click(self, _e: ft.ControlEvent) -> None:
        if not self._validate_filters():
            show_toast(self.page, "Check invalid filter values.", is_error=True)
            return
        self.current_page = 1
        await self.refresh()

    async def _on_reset_click(self, _e: ft.ControlEvent) -> None:
        for field in (
            self.search_field,
            self.neighborhood_field,
            self.min_price_field,
            self.max_price_field,
            self.min_area_field,
            self.max_area_field,
            self.bedrooms_field,
            self.min_year_field,
            self.date_from_field,
        ):
            field.value = ""
            field.error = None
        self.district_dd.value = ""
        self.validity_dd.value = ""
        self.phone_filter_dd.value = ""
        self.sort_dd.value = "collected_at:desc"
        self.current_page = 1
        self._refresh_toggle_label()
        await self.refresh()

    async def _on_prev_page(self, _e: ft.ControlEvent) -> None:
        if self.current_page > 1:
            self.current_page -= 1
            await self.refresh()

    async def _on_next_page(self, _e: ft.ControlEvent) -> None:
        if self.current_page < self.total_pages:
            self.current_page += 1
            await self.refresh()
