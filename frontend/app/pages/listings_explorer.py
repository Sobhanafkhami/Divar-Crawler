"""Screen 4: Listings Explorer with searchable/filterable table and record inspection."""

from __future__ import annotations

from typing import Any

import flet as ft

from frontend.app.components.listing_detail_dialog import open_listing_detail_dialog
from frontend.app.components.status_badge import build_status_badge
from frontend.app.services.api_client import ApiClient, ApiClientError
from frontend.app.state.app_state import AppState
from frontend.app.theme.tokens import (
    BG_ELEVATED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    card_container,
    format_toman,
    show_toast,
)


class ListingsExplorerPage:
    """Screen 4: Search and filter collected listings, and inspect snapshots/raw values."""

    def __init__(self, api: ApiClient, state: AppState) -> None:
        self.api = api
        self.state = state
        self.page: ft.Page | None = None
        self.current_page = 1
        self.total_pages = 1

        self.search_field = ft.TextField(label="Search title / ID / neighborhood", width=240)
        self.district_dd = ft.Dropdown(
            label="District",
            value="",
            options=[ft.dropdown.Option(key="", text="All Districts")]
            + [ft.dropdown.Option(key=f"منطقه {d}", text=f"منطقه {d}") for d in range(1, 23)],
            width=160,
        )
        self.neighborhood_field = ft.TextField(label="Neighborhood", width=160)
        self.min_price_field = ft.TextField(label="Min Price (Toman)", width=150, keyboard_type=ft.KeyboardType.NUMBER)
        self.max_price_field = ft.TextField(label="Max Price (Toman)", width=150, keyboard_type=ft.KeyboardType.NUMBER)
        self.min_area_field = ft.TextField(label="Min Area", width=110, keyboard_type=ft.KeyboardType.NUMBER)
        self.max_area_field = ft.TextField(label="Max Area", width=110, keyboard_type=ft.KeyboardType.NUMBER)
        self.bedrooms_field = ft.TextField(label="Beds", width=85, keyboard_type=ft.KeyboardType.NUMBER)
        self.min_year_field = ft.TextField(label="Min Year", width=105, keyboard_type=ft.KeyboardType.NUMBER)
        self.date_from_field = ft.TextField(label="From Date (YYYY-MM-DD)", width=160)

        self.pagination_label = ft.Text("Page 1 / 1 (0 total)", color=TEXT_SECONDARY, size=12)
        self.table = ft.DataTable(
            heading_row_color=BG_ELEVATED,
            column_spacing=18,
            columns=[
                ft.DataColumn(label="ID"),
                ft.DataColumn(label="Title"),
                ft.DataColumn(label="District"),
                ft.DataColumn(label="Neighborhood"),
                ft.DataColumn(label="Area", numeric=True),
                ft.DataColumn(label="Beds", numeric=True),
                ft.DataColumn(label="Year", numeric=True),
                ft.DataColumn(label="Price (Toman)"),
                ft.DataColumn(label="Status"),
                ft.DataColumn(label="Link"),
                ft.DataColumn(label="Inspect"),
            ],
            rows=[],
        )
        self.root = self._build()

    def _build(self) -> ft.Control:
        filter_card = card_container(
            ft.Column(
                spacing=10,
                controls=[
                    ft.Row(
                        wrap=True,
                        spacing=10,
                        controls=[
                            self.search_field,
                            self.district_dd,
                            self.neighborhood_field,
                            self.min_price_field,
                            self.max_price_field,
                            self.min_area_field,
                            self.max_area_field,
                            self.bedrooms_field,
                            self.min_year_field,
                            self.date_from_field,
                        ],
                    ),
                    ft.Row(
                        spacing=10,
                        controls=[
                            ft.FilledButton(content="Apply Filters", icon=ft.Icons.FILTER_LIST, on_click=self._on_filter_click),
                            ft.OutlinedButton(content="Reset", on_click=self._on_reset_click),
                        ],
                    ),
                ],
            )
        )

        table_card = card_container(
            ft.Column(
                spacing=10,
                controls=[
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            self.pagination_label,
                            ft.Row(
                                spacing=8,
                                controls=[
                                    ft.OutlinedButton(content="Prev", on_click=self._on_prev_page),
                                    ft.OutlinedButton(content="Next", on_click=self._on_next_page),
                                ],
                            ),
                        ],
                    ),
                    ft.Row(scroll=ft.ScrollMode.AUTO, controls=[self.table]),
                ],
            )
        )

        return ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            spacing=14,
            controls=[
                ft.Text("Listings Explorer", size=22, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                filter_card,
                table_card,
            ],
        )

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
        return {
            "search": (self.search_field.value or "").strip() or None,
            "district": (self.district_dd.value or "").strip() or None,
            "neighborhood": (self.neighborhood_field.value or "").strip() or None,
            "min_price": to_int(self.min_price_field.value),
            "max_price": to_int(self.max_price_field.value),
            "min_area": to_float(self.min_area_field.value),
            "max_area": to_float(self.max_area_field.value),
            "bedrooms": to_int(self.bedrooms_field.value),
            "min_year": to_int(self.min_year_field.value),
            "date_from": f"{date_from}T00:00:00Z" if date_from and "T" not in date_from else (date_from or None),
            "page": self.current_page,
            "page_size": 20,
        }

    def apply_listings(self, payload: dict[str, Any]) -> None:
        items = payload.get("items") or []
        total = int(payload.get("total", 0))
        self.total_pages = int(payload.get("total_pages", 1))
        self.pagination_label.value = f"Page {self.current_page} / {self.total_pages} ({total:,} listings)"

        rows: list[ft.DataRow] = []
        for item in items:
            lid = str(item.get("listing_id", ""))
            source_url = str(item.get("source_url") or (f"https://divar.ir/v/{lid}" if lid else ""))
            status_str = "valid" if item.get("is_valid") else "rejected"
            rows.append(
                ft.DataRow(
                    cells=[
                        ft.DataCell(ft.Text(lid, size=12, color=TEXT_PRIMARY)),
                        ft.DataCell(ft.Text(str(item.get("title") or "—")[:34], size=12, color=TEXT_PRIMARY)),
                        ft.DataCell(ft.Text(str(item.get("district") or "—"), size=12, color=TEXT_SECONDARY)),
                        ft.DataCell(ft.Text(str(item.get("neighborhood") or "—"), size=12, color=TEXT_SECONDARY)),
                        ft.DataCell(ft.Text(str(item.get("area_sqm") or "—"), size=12, color=TEXT_PRIMARY)),
                        ft.DataCell(ft.Text(str(item.get("bedrooms") if item.get("bedrooms") is not None else "—"), size=12, color=TEXT_PRIMARY)),
                        ft.DataCell(ft.Text(str(item.get("construction_year") or "—"), size=12, color=TEXT_PRIMARY)),
                        ft.DataCell(ft.Text(format_toman(item.get("price_amount")), size=12, color=TEXT_PRIMARY)),
                        ft.DataCell(build_status_badge(status_str)),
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

    async def refresh(self) -> None:
        try:
            payload = await self.api.list_listings(**self._collect_filters())
            self.apply_listings(payload)
            if self.page:
                self.page.update()
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)

    async def _on_filter_click(self, _e: ft.ControlEvent) -> None:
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
        self.district_dd.value = ""
        self.current_page = 1
        await self.refresh()

    async def _on_prev_page(self, _e: ft.ControlEvent) -> None:
        if self.current_page > 1:
            self.current_page -= 1
            await self.refresh()

    async def _on_next_page(self, _e: ft.ControlEvent) -> None:
        if self.current_page < self.total_pages:
            self.current_page += 1
            await self.refresh()
