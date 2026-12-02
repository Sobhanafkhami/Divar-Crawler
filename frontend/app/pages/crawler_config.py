"""Screen 2: Crawler Configuration with strict compliance limits."""

from __future__ import annotations

from typing import Any

import flet as ft

from frontend.app.components.ui_kit import (
    build_callout_banner,
    build_page_header,
    build_section_card,
    build_tag_chip,
    ghost_button,
    open_confirm_dialog,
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
    ACCENT_PRIMARY,
    BG_ELEVATED,
    BG_INPUT,
    BORDER_SUBTLE,
    COLOR_INFO,
    COLOR_SUCCESS,
    COLOR_WARNING,
    FONT_MONO,
    RADIUS_MD,
    TEXT_MUTED,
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
            d: styled_checkbox(
                label=f"منطقه {d}",
                value=False,
                on_change=self._on_district_toggle,
            )
            for d in range(1, 23)
        }
        self._district_tiles: dict[int, ft.Container] = {}

        self.adapter_dd = styled_dropdown(
            label="Collection Adapter",
            value="divar_public_ssr",
            options=[
                ft.dropdown.Option(key="divar_public_ssr", text="Divar Public SSR (Live Polite Web)"),
                ft.dropdown.Option(key="divar_fixture", text="Divar Fixture Replay (Offline Verified)"),
            ],
            col={"xs": 12, "md": 4},
            on_select=self._on_config_changed,
        )
        self.category_dd = styled_dropdown(
            label="Property Category",
            value="apartment_sell",
            options=[
                ft.dropdown.Option(key="apartment_sell", text="Apartment Sale — فروش آپارتمان (Active v1)"),
                ft.dropdown.Option(key="apartment_rent", text="Apartment Rent (Future v2 - Disabled)", disabled=True),
                ft.dropdown.Option(key="apartment_mortgage", text="Mortgage / Rahna (Future v2 - Disabled)", disabled=True),
                ft.dropdown.Option(key="villa_sell", text="Villa Sale (Future v2 - Disabled)", disabled=True),
                ft.dropdown.Option(key="commercial_sell", text="Commercial Sale (Future v2 - Disabled)", disabled=True),
            ],
            col={"xs": 12, "md": 4},
            on_select=self._on_config_changed,
        )
        self.mode_dd = styled_dropdown(
            label="Collection Mode",
            value="incremental",
            options=[
                ft.dropdown.Option(key="incremental", text="Incremental (Stop on seen listings)"),
                ft.dropdown.Option(key="initial", text="Initial (Full scan up to limit)"),
            ],
            col={"xs": 12, "md": 4},
            on_select=self._on_config_changed,
        )

        self.neighborhood_field = styled_text_field(
            label="Optional Neighborhood Filter",
            hint_text="Comma-separated Persian names or slugs (e.g. نیاوران, سعادت‌آباد, vanak)",
            helper="Leave blank to crawl across the selected districts without neighborhood restriction.",
            prefix_icon=ft.Icons.LOCATION_ON_OUTLINED,
            on_change=self._on_config_changed,
        )
        self.limit_field = styled_text_field(
            label="Collection Limit (1 – 500)",
            value="25",
            helper="Max listings to collect per job",
            col={"xs": 12, "sm": 6, "md": 3},
            keyboard_type=ft.KeyboardType.NUMBER,
            on_change=self._on_config_changed,
        )
        self.max_pages_field = styled_text_field(
            label="Max Browse Pages (1 – 20)",
            value="3",
            helper="Browse pagination cap",
            col={"xs": 12, "sm": 6, "md": 3},
            keyboard_type=ft.KeyboardType.NUMBER,
            on_change=self._on_config_changed,
        )

        self.delay_value_text = ft.Text(
            "6.0 s",
            size=16,
            weight=ft.FontWeight.BOLD,
            font_family=FONT_MONO,
            color=TEXT_PRIMARY,
        )
        self.delay_badge_holder = ft.Container()
        self.delay_slider = ft.Slider(
            min=2.5,
            max=30.0,
            divisions=55,
            value=6.0,
            label="{value}s",
            on_change=self._on_delay_change,
        )

        self.district_count_holder = ft.Container()
        self.summary_text = ft.Text("", size=12, color=TEXT_SECONDARY, expand=True)
        self.reset_btn = secondary_button(
            "Reset Defaults",
            icon=ft.Icons.RESTART_ALT_ROUNDED,
            on_click=self._on_reset_defaults,
        )
        self.start_btn = primary_button(
            "Start Collection Job",
            icon=ft.Icons.PLAY_ARROW_ROUNDED,
            on_click=self._on_start_click,
        )
        self.root = self._build()

    def _politeness_badge(self, delay: float) -> ft.Container:
        if delay < 5.0:
            return build_tag_chip("Minimum Safe Floor", color=COLOR_WARNING)
        if delay <= 15.0:
            return build_tag_chip("Recommended SSR Pace", color=COLOR_SUCCESS)
        return build_tag_chip("Conservative", color=COLOR_INFO)

    def _refresh_delay_display(self) -> None:
        val = max(2.5, round(float(self.delay_slider.value or 6.0), 1))
        self.delay_value_text.value = f"{val:.1f} s"
        self.delay_badge_holder.content = self._politeness_badge(val)

    def _refresh_district_styles(self) -> None:
        selected_count = sum(1 for cb in self.district_checks.values() if cb.value)
        if selected_count == 0:
            self.district_count_holder.content = build_tag_chip("All 22 districts (default)", color=COLOR_INFO)
        else:
            self.district_count_holder.content = build_tag_chip(
                f"{selected_count} of 22 selected",
                color=ACCENT_PRIMARY,
            )
        for d, tile in self._district_tiles.items():
            checked = bool(self.district_checks[d].value)
            tile.bgcolor = ft.Colors.with_opacity(0.12, ACCENT_PRIMARY) if checked else BG_INPUT
            tile.border = ft.Border.all(
                1,
                ft.Colors.with_opacity(0.45, ACCENT_PRIMARY) if checked else BORDER_SUBTLE,
            )

    def _refresh_summary(self) -> None:
        adapter = self.adapter_dd.value or "divar_public_ssr"
        mode = self.mode_dd.value or "incremental"
        selected_count = sum(1 for cb in self.district_checks.values() if cb.value)
        scope = "All Tehran" if selected_count == 0 else f"{selected_count} district(s)"
        delay = max(2.5, round(float(self.delay_slider.value or 6.0), 1))
        limit_str = (self.limit_field.value or "25").strip() or "25"
        pages_str = (self.max_pages_field.value or "3").strip() or "3"
        self.summary_text.value = (
            f"{adapter} · {mode} · {scope} · up to {limit_str} listings / {pages_str} pages @ {delay:.1f}s delay"
        )

    def _on_delay_change(self, _e: ft.ControlEvent) -> None:
        self._refresh_delay_display()
        self._refresh_summary()
        if self.page is not None:
            self.page.update()

    def _on_district_toggle(self, _e: ft.ControlEvent) -> None:
        self._refresh_district_styles()
        self._refresh_summary()
        if self.page is not None:
            self.page.update()

    def _on_config_changed(self, _e: ft.ControlEvent) -> None:
        self.limit_field.error = None
        self.max_pages_field.error = None
        self._refresh_summary()
        if self.page is not None:
            self.page.update()

    def _select_all_districts(self, selected: bool) -> None:
        for cb in self.district_checks.values():
            cb.value = selected
        self._refresh_district_styles()
        self._refresh_summary()
        if self.page is not None:
            self.page.update()

    def _on_reset_defaults(self, _e: ft.ControlEvent) -> None:
        self.adapter_dd.value = "divar_public_ssr"
        self.category_dd.value = "apartment_sell"
        self.mode_dd.value = "incremental"
        self.neighborhood_field.value = ""
        self.limit_field.value = "25"
        self.limit_field.error = None
        self.max_pages_field.value = "3"
        self.max_pages_field.error = None
        self.delay_slider.value = 6.0
        for cb in self.district_checks.values():
            cb.value = False
        self._refresh_delay_display()
        self._refresh_district_styles()
        self._refresh_summary()
        if self.page is not None:
            self.page.update()

    def _build(self) -> ft.Control:
        header = build_page_header(
            title="Crawler Configuration",
            subtitle="Configure polite Tehran Divar collection parameters and compliance guardrails",
        )

        policy_banner = build_callout_banner(
            title="Compliance Guardrails Active",
            message=(
                "Strictly respects robots.txt, enforces >= 2.5s request delay, never bypasses "
                "CAPTCHA/auth, omits seller phone endpoints, and halts automatically on HTTP 403/429."
            ),
            variant="info",
            icon=ft.Icons.VERIFIED_USER_OUTLINED,
        )

        delay_panel = ft.Container(
            col={"xs": 12, "md": 6},
            bgcolor=BG_INPUT,
            border=ft.Border.all(1, BORDER_SUBTLE),
            border_radius=ft.BorderRadius.all(RADIUS_MD),
            padding=ft.Padding.symmetric(horizontal=14, vertical=10),
            content=ft.Column(
                spacing=4,
                controls=[
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Text("Request Delay Interval", size=12, color=TEXT_SECONDARY, weight=ft.FontWeight.W_500),
                            ft.Row(
                                spacing=8,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                controls=[self.delay_value_text, self.delay_badge_holder],
                            ),
                        ],
                    ),
                    self.delay_slider,
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.Text("2.5s floor", size=10, color=TEXT_MUTED),
                            ft.Text("8–15s recommended for multi-page SSR", size=10, color=TEXT_MUTED),
                            ft.Text("30.0s max", size=10, color=TEXT_MUTED),
                        ],
                    ),
                ],
            ),
        )

        form_card = build_section_card(
            title="Source, Category & Execution Budget",
            subtitle="Select the adapter, collection strategy, and polite rate limits",
            content=ft.Column(
                spacing=16,
                controls=[
                    ft.ResponsiveRow(
                        spacing=14,
                        run_spacing=14,
                        controls=[self.adapter_dd, self.category_dd, self.mode_dd],
                    ),
                    self.neighborhood_field,
                    ft.Divider(height=1, color=BORDER_SUBTLE),
                    ft.ResponsiveRow(
                        spacing=14,
                        run_spacing=14,
                        vertical_alignment=ft.CrossAxisAlignment.START,
                        controls=[self.limit_field, self.max_pages_field, delay_panel],
                    ),
                ],
            ),
        )

        district_tiles: list[ft.Control] = []
        for d, cb in self.district_checks.items():
            tile = ft.Container(
                width=128,
                bgcolor=BG_INPUT,
                border=ft.Border.all(1, BORDER_SUBTLE),
                border_radius=ft.BorderRadius.all(RADIUS_MD),
                padding=ft.Padding.symmetric(horizontal=8, vertical=4),
                content=cb,
            )
            self._district_tiles[d] = tile
            district_tiles.append(tile)

        district_header_right = ft.Row(
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                self.district_count_holder,
                ghost_button("Select All", on_click=lambda _e: self._select_all_districts(True)),
                ghost_button("Clear", on_click=lambda _e: self._select_all_districts(False)),
            ],
        )

        district_card = build_section_card(
            title="Tehran Municipal Districts",
            subtitle="Leave all unchecked to scan across all 22 Tehran districts",
            header_right=district_header_right,
            content=ft.Row(
                wrap=True,
                spacing=8,
                run_spacing=8,
                controls=district_tiles,
            ),
        )

        action_bar = card_container(
            ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=14,
                controls=[
                    ft.Row(
                        spacing=8,
                        expand=True,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Icon(ft.Icons.TUNE_ROUNDED, size=16, color=TEXT_MUTED),
                            self.summary_text,
                        ],
                    ),
                    ft.Row(
                        spacing=10,
                        controls=[self.reset_btn, self.start_btn],
                    ),
                ],
            ),
            padding=16,
            bgcolor=BG_ELEVATED,
        )

        self._refresh_delay_display()
        self._refresh_district_styles()
        self._refresh_summary()

        return ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            spacing=16,
            controls=[
                header,
                policy_banner,
                form_card,
                district_card,
                action_bar,
            ],
        )

    def _validate_form(self) -> bool:
        valid = True
        self.limit_field.error = None
        self.max_pages_field.error = None

        raw_limit = (self.limit_field.value or "").strip()
        try:
            lim = int(raw_limit)
            if not (1 <= lim <= 500):
                self.limit_field.error = "Must be between 1 and 500"
                valid = False
        except ValueError:
            self.limit_field.error = "Enter a valid integer (1–500)"
            valid = False

        raw_pages = (self.max_pages_field.value or "").strip()
        try:
            pages = int(raw_pages)
            if not (1 <= pages <= 20):
                self.max_pages_field.error = "Must be between 1 and 20"
                valid = False
        except ValueError:
            self.max_pages_field.error = "Enter a valid integer (1–20)"
            valid = False

        if not valid and self.page is not None:
            self.page.update()
        return valid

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

    async def _execute_start(self, payload: dict[str, Any]) -> None:
        set_button_loading(self.start_btn, True, "Start Collection Job", "Starting...")
        if self.page is not None:
            self.page.update()
        try:
            resp = await self.api.start_crawler(payload)
            show_toast(self.page, resp.get("message", "Collection started."))
            if self.state.on_navigate:
                self.state.on_navigate(2)  # Jump directly to Live Monitoring
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)
        finally:
            set_button_loading(self.start_btn, False, "Start Collection Job")
            if self.page is not None:
                self.page.update()

    async def _on_start_click(self, _e: ft.ControlEvent) -> None:
        if not self._validate_form():
            show_toast(self.page, "Fix highlighted configuration errors before starting.", is_error=True)
            return

        payload = self.build_start_payload()
        if (
            payload["adapter"] == "divar_public_ssr"
            and payload["mode"] == "initial"
            and payload["limit"] >= 100
        ):
            open_confirm_dialog(
                self.page,
                title="Confirm Large Live Scan",
                message=(
                    f"You are starting a live Initial scan for up to {payload['limit']} listings across "
                    f"{payload['max_pages']} pages at {payload['request_delay_sec']:.1f}s per request. Proceed?"
                ),
                confirm_label="Start Live Scan",
                on_confirm=lambda: self._execute_start(payload),
            )
            return

        await self._execute_start(payload)

    async def refresh(self) -> None:
        return None
