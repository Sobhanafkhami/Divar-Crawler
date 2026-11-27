"""Screen 2: Crawler Configuration with strict compliance limits."""

from __future__ import annotations

from typing import Any

import flet as ft

from frontend.app.services.api_client import ApiClient, ApiClientError
from frontend.app.state.app_state import AppState
from frontend.app.theme.tokens import (
    ACCENT_PRIMARY,
    BG_ELEVATED,
    COLOR_INFO,
    COLOR_WARNING,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    card_container,
    show_toast,
)


class CrawlerConfigPage:
    """Screen 2: Configure Tehran districts, category, limits, delay >= 2.5s, and start jobs."""

    def __init__(self, api: ApiClient, state: AppState) -> None:
        self.api = api
        self.state = state
        self.page: ft.Page | None = None

        self.district_checks: dict[int, ft.Checkbox] = {
            d: ft.Checkbox(label=f"منطقه {d}", value=False)
            for d in range(1, 23)
        }
        self.adapter_dd = ft.Dropdown(
            label="Collection Adapter",
            value="divar_public_ssr",
            options=[
                ft.dropdown.Option(key="divar_public_ssr", text="Divar Public SSR (Live Polite Web)"),
                ft.dropdown.Option(key="divar_fixture", text="Divar Fixture Replay (Offline Verified)"),
            ],
            width=360,
        )
        self.category_dd = ft.Dropdown(
            label="Property Category",
            value="apartment_sell",
            options=[
                ft.dropdown.Option(key="apartment_sell", text="Apartment Sale — فروش آپارتمان (Active v1)"),
                ft.dropdown.Option(key="apartment_rent", text="Apartment Rent (Future v2 - Disabled)", disabled=True),
                ft.dropdown.Option(key="apartment_mortgage", text="Mortgage / Rahna (Future v2 - Disabled)", disabled=True),
                ft.dropdown.Option(key="villa_sell", text="Villa Sale (Future v2 - Disabled)", disabled=True),
                ft.dropdown.Option(key="commercial_sell", text="Commercial Sale (Future v2 - Disabled)", disabled=True),
            ],
            width=360,
        )
        self.mode_dd = ft.Dropdown(
            label="Collection Mode",
            value="incremental",
            options=[
                ft.dropdown.Option(key="incremental", text="Incremental (Stop on previously seen listings)"),
                ft.dropdown.Option(key="initial", text="Initial (Full scan up to limit)"),
            ],
            width=360,
        )
        self.neighborhood_field = ft.TextField(
            label="Optional Neighborhood Filter (comma-separated Persian names or slugs)",
            hint_text="e.g. نیاوران, سعادت‌آباد, vanak",
            width=480,
        )
        self.limit_field = ft.TextField(
            label="Collection Limit (1 - 500)",
            value="25",
            width=220,
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        self.max_pages_field = ft.TextField(
            label="Max Browse Pages (1 - 20)",
            value="3",
            width=220,
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        self.delay_label = ft.Text(
            "Request Delay: 6.0s (Permitted Floor >= 2.5s; 8-15s recommended for multi-page SSR)",
            color=TEXT_PRIMARY,
            size=13,
        )
        self.delay_slider = ft.Slider(
            min=2.5,
            max=30.0,
            divisions=55,
            value=6.0,
            label="{value}s",
            on_change=self._on_delay_change,
            width=460,
        )
        self.start_btn = ft.FilledButton(
            content="Start Collection Job",
            icon=ft.Icons.PLAY_ARROW,
            on_click=self._on_start_click,
        )
        self.root = self._build()

    def _on_delay_change(self, e: ft.ControlEvent) -> None:
        val = max(2.5, round(float(self.delay_slider.value or 6.0), 1))
        self.delay_label.value = (
            f"Request Delay: {val:.1f}s (Permitted Floor >= 2.5s; 8-15s recommended for multi-page SSR)"
        )
        if self.page:
            self.page.update()

    def _select_all_districts(self, selected: bool) -> None:
        for cb in self.district_checks.values():
            cb.value = selected
        if self.page:
            self.page.update()

    def _build(self) -> ft.Control:
        policy_banner = ft.Container(
            bgcolor=BG_ELEVATED,
            border=ft.Border.all(1, COLOR_INFO),
            border_radius=ft.BorderRadius.all(10),
            padding=ft.Padding.all(12),
            content=ft.Row(
                spacing=10,
                controls=[
                    ft.Icon(ft.Icons.VERIFIED_USER, color=COLOR_INFO),
                    ft.Text(
                        "Compliance Guardrail Active: Respects robots.txt, enforces >= 2.5s request delay, "
                        "never bypasses CAPTCHA/auth, never collects seller phone numbers, and halts on HTTP 403/429.",
                        color=TEXT_SECONDARY,
                        size=12,
                        expand=True,
                    ),
                ],
            ),
        )

        district_grid = ft.Row(
            wrap=True,
            spacing=8,
            run_spacing=4,
            controls=list(self.district_checks.values()),
        )

        form_card = card_container(
            ft.Column(
                spacing=14,
                controls=[
                    ft.Text("Source & Category Configuration", size=16, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                    ft.Row(wrap=True, spacing=16, controls=[self.adapter_dd, self.category_dd, self.mode_dd]),
                    self.neighborhood_field,
                    ft.Row(wrap=True, spacing=16, controls=[self.limit_field, self.max_pages_field]),
                    ft.Column(spacing=4, controls=[self.delay_label, self.delay_slider]),
                ],
            )
        )

        district_card = card_container(
            ft.Column(
                spacing=10,
                controls=[
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.Text(
                                "Tehran Municipal Districts (Select none to include all Tehran)",
                                size=15,
                                weight=ft.FontWeight.BOLD,
                                color=TEXT_PRIMARY,
                            ),
                            ft.Row(
                                spacing=8,
                                controls=[
                                    ft.OutlinedButton(content="Select All", on_click=lambda _e: self._select_all_districts(True)),
                                    ft.OutlinedButton(content="Clear", on_click=lambda _e: self._select_all_districts(False)),
                                ],
                            ),
                        ],
                    ),
                    district_grid,
                ],
            )
        )

        return ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            spacing=14,
            controls=[
                ft.Text("Crawler Configuration", size=22, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                policy_banner,
                form_card,
                district_card,
                ft.Row(controls=[self.start_btn]),
            ],
        )

    def build_start_payload(self) -> dict[str, Any]:
        """Build validated REST request body from UI form controls."""
        districts = [d for d, cb in self.district_checks.items() if cb.value]
        raw_nb = (self.neighborhood_field.value or "").strip()
        neighborhoods = [s.strip() for s in raw_nb.split(",") if s.strip()] if raw_nb else []
        try:
            limit = max(1, min(500, int(self.limit_field.value or 25)))
        except ValueError:
            limit = 25
        try:
            max_pages = max(1, min(20, int(self.max_pages_field.value or 3)))
        except ValueError:
            max_pages = 3
        delay = max(2.5, round(float(self.delay_slider.value or 3.5), 1))

        return {
            "adapter": self.adapter_dd.value or "divar_public_ssr",
            "category": self.category_dd.value or "apartment_sell",
            "city": "tehran",
            "districts": districts,
            "neighborhoods": neighborhoods,
            "limit": limit,
            "max_pages": max_pages,
            "request_delay_sec": delay,
            "mode": self.mode_dd.value or "incremental",
        }

    async def _on_start_click(self, _e: ft.ControlEvent) -> None:
        payload = self.build_start_payload()
        try:
            resp = await self.api.start_crawler(payload)
            show_toast(self.page, resp.get("message", "Collection started."))
            if self.state.on_navigate:
                self.state.on_navigate(2)  # Jump directly to Live Monitoring
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)

    async def refresh(self) -> None:
        return None
