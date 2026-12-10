"""Screen 2: Crawler Configuration & 24/7 Cloud Auto-Scheduler."""

from __future__ import annotations

import re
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
    ACCENT_CYAN,
    ACCENT_PRIMARY,
    BG_ELEVATED,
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
    card_container,
    format_timestamp,
    show_toast,
)

_TIME_HH_MM_RE = re.compile(r"^(\d{1,2}):(\d{2})$")


class CrawlerConfigPage:
    """Screen 2: Configure Tehran districts, limits, delay >= 2.5s, and 24/7 Auto-Scheduler."""

    def __init__(self, api: ApiClient, state: AppState) -> None:
        self.api = api
        self.state = state
        self.page: ft.Page | None = None
        self._schedule_loaded_once = False
        self._last_schedule_payload: dict[str, Any] = {}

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

        # Opt-in Limited Seller Contact Collection (uses authenticated Divar Account)
        self.divar_auth_badge_holder = ft.Container()
        self.collect_phones_switch = ft.Switch(
            label="Collect Seller Phone Numbers (Opt-in, Capped)",
            value=False,
            active_color=TEXT_PRIMARY,
            active_track_color=ACCENT_CYAN,
            inactive_thumb_color=TEXT_SECONDARY,
            inactive_track_color=BORDER_SUBTLE,
            label_text_style=ft.TextStyle(
                size=12,
                weight=ft.FontWeight.W_600,
                color=TEXT_PRIMARY,
            ),
            on_change=self._on_contact_toggle,
        )
        self.max_contacts_field = styled_text_field(
            label="Max Phone Lookups / Job (1 – 25)",
            value="10",
            helper="Hard safety cap per job to protect your Divar account",
            col={"xs": 12, "sm": 6, "md": 4},
            keyboard_type=ft.KeyboardType.NUMBER,
            on_change=self._on_config_changed,
        )
        self.contact_delay_field = styled_text_field(
            label="Contact Lookup Delay (4.0 – 30.0 s)",
            value="5.0",
            helper="Minimum 4.0s pause between phone lookups",
            col={"xs": 12, "sm": 6, "md": 4},
            keyboard_type=ft.KeyboardType.NUMBER,
            on_change=self._on_config_changed,
        )
        self.manage_divar_account_btn = secondary_button(
            "Manage Divar Account",
            icon=ft.Icons.PERSON_OUTLINE_ROUNDED,
            on_click=self._on_open_divar_account,
        )
        self.contact_quota_hint = ft.Text(
            "Sign in on Divar Account to collect up to 25 phone numbers per job.",
            size=12,
            color=TEXT_SECONDARY,
            expand=True,
        )
        self.contact_options_panel = ft.Container(
            visible=False,
            content=ft.ResponsiveRow(
                spacing=14,
                run_spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.START,
                controls=[self.max_contacts_field, self.contact_delay_field],
            ),
        )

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

        # 24/7 Cloud Auto-Scheduler Controls
        self.schedule_enabled_switch = ft.Switch(
            label="Enable 24/7 Auto-Schedule",
            value=False,
            active_color=TEXT_PRIMARY,
            active_track_color=ACCENT_PRIMARY,
            inactive_thumb_color=TEXT_SECONDARY,
            inactive_track_color=BORDER_SUBTLE,
            label_text_style=ft.TextStyle(
                size=12,
                weight=ft.FontWeight.W_600,
                color=TEXT_PRIMARY,
            ),
            on_change=self._on_schedule_toggle,
        )
        self.schedule_status_badge = ft.Container()
        self.schedule_type_dd = styled_dropdown(
            label="Schedule Mode",
            value="interval",
            options=[
                ft.dropdown.Option(key="interval", text="Interval (Every N minutes)"),
                ft.dropdown.Option(key="daily_hours", text="Specific Daily Hours (Asia/Tehran)"),
            ],
            col={"xs": 12, "md": 5},
            on_select=self._on_schedule_type_change,
        )
        self.interval_minutes_field = styled_text_field(
            label="Interval (minutes, >= 10)",
            value="120",
            helper="Minimum 10 minutes between automated runs",
            keyboard_type=ft.KeyboardType.NUMBER,
            on_change=self._on_schedule_field_change,
        )
        self.daily_hours_field = styled_text_field(
            label="Daily Hours (HH:MM in Asia/Tehran)",
            value="08:00, 14:00, 20:00, 02:00",
            helper="Comma-separated 24-hour times in Tehran local time (e.g. 08:00, 14:00, 20:00)",
            on_change=self._on_schedule_field_change,
        )
        self.interval_presets_row = ft.Row(
            wrap=True,
            spacing=8,
            run_spacing=6,
            controls=[
                self._preset_chip(f"{m}m", lambda _e, mins=m: self._apply_interval_preset(mins))
                for m in (60, 120, 240, 360, 720)
            ],
        )
        self.daily_presets_row = ft.Row(
            wrap=True,
            spacing=8,
            run_spacing=6,
            controls=[
                self._preset_chip(
                    "4x Daily (08/14/20/02)",
                    lambda _e: self._apply_daily_preset("08:00, 14:00, 20:00, 02:00"),
                ),
                self._preset_chip(
                    "2x Daily (09/21)",
                    lambda _e: self._apply_daily_preset("09:00, 21:00"),
                ),
                self._preset_chip(
                    "Peak (10/16/22)",
                    lambda _e: self._apply_daily_preset("10:00, 16:00, 22:00"),
                ),
            ],
        )
        self.interval_panel = ft.Container(
            col={"xs": 12, "md": 7},
            content=ft.Column(spacing=8, controls=[self.interval_minutes_field, self.interval_presets_row]),
        )
        self.daily_hours_panel = ft.Container(
            visible=False,
            col={"xs": 12, "md": 7},
            content=ft.Column(spacing=8, controls=[self.daily_hours_field, self.daily_presets_row]),
        )
        self.pause_on_restricted_cb = styled_checkbox(
            label="Auto-pause schedule if upstream site restricts access (403/429/CAPTCHA)",
            value=True,
        )
        self.schedule_next_run_text = ft.Text(
            "Auto-scheduler disabled · Save to persist 24/7 schedule on backend.",
            size=12,
            color=TEXT_SECONDARY,
            expand=True,
        )
        self.schedule_error_note = ft.Text("", size=11, color=COLOR_ERROR, visible=False)
        self.load_saved_config_btn = ghost_button(
            "Load Saved Config",
            icon=ft.Icons.DOWNLOAD_FOR_OFFLINE_OUTLINED,
            on_click=self._on_load_saved_config,
        )
        self.save_schedule_btn = primary_button(
            "Save Auto-Schedule",
            icon=ft.Icons.SCHEDULE_ROUNDED,
            on_click=self._on_save_schedule,
        )

        self.root = self._build()

    @staticmethod
    def _preset_chip(label: str, on_click) -> ft.Container:
        return ft.Container(
            bgcolor=BG_INPUT,
            border=ft.Border.all(1, BORDER_SUBTLE),
            border_radius=ft.BorderRadius.all(RADIUS_PILL),
            padding=ft.Padding.symmetric(horizontal=10, vertical=5),
            ink=True,
            on_click=on_click,
            content=ft.Text(label, size=11, font_family=FONT_MONO, color=TEXT_SECONDARY),
        )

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
        contact_suffix = ""
        if self.collect_phones_switch.value:
            max_c = (self.max_contacts_field.value or "10").strip() or "10"
            contact_suffix = f" · phones: max {max_c}"
        self.summary_text.value = (
            f"{adapter} · {mode} · {scope} · up to {limit_str} listings / {pages_str} pages @ {delay:.1f}s delay{contact_suffix}"
        )

    def _refresh_divar_auth_banner(self) -> None:
        if self.state.divar_authenticated:
            phone_lbl = self.state.divar_phone_masked or "Connected"
            self.divar_auth_badge_holder.content = build_tag_chip(
                f"DIVAR SIGNED IN · {self.state.divar_quota_remaining}/{self.state.divar_quota_limit} LEFT",
                color=COLOR_SUCCESS,
            )
            self.contact_quota_hint.value = (
                f"Account {phone_lbl} connected · {self.state.divar_quota_remaining} of "
                f"{self.state.divar_quota_limit} daily phone lookups remaining."
            )
        else:
            self.divar_auth_badge_holder.content = build_tag_chip(
                "DIVAR NOT SIGNED IN",
                color=TEXT_MUTED,
            )
            self.contact_quota_hint.value = (
                "Sign in on the Divar Account screen first to enable limited phone number collection."
            )
        self.contact_options_panel.visible = bool(self.collect_phones_switch.value)

    def _on_contact_toggle(self, _e: ft.ControlEvent) -> None:
        self.contact_options_panel.visible = bool(self.collect_phones_switch.value)
        self._refresh_summary()
        if self.page is not None:
            self.page.update()

    def _on_open_divar_account(self, _e: ft.ControlEvent) -> None:
        if self.state.on_navigate:
            self.state.on_navigate(6)

    def _refresh_schedule_badge(self) -> None:
        enabled = bool(self.schedule_enabled_switch.value)
        self.schedule_status_badge.content = build_tag_chip(
            "ACTIVE · 24/7" if enabled else "DISABLED",
            color=COLOR_SUCCESS if enabled else TEXT_MUTED,
        )

    def _sync_schedule_mode_panels(self) -> None:
        is_interval = (self.schedule_type_dd.value or "interval") == "interval"
        self.interval_panel.visible = is_interval
        self.daily_hours_panel.visible = not is_interval

    def _apply_interval_preset(self, minutes: int) -> None:
        self.interval_minutes_field.value = str(minutes)
        self.interval_minutes_field.error = None
        if self.page is not None:
            self.page.update()

    def _apply_daily_preset(self, hours_csv: str) -> None:
        self.daily_hours_field.value = hours_csv
        self.daily_hours_field.error = None
        if self.page is not None:
            self.page.update()

    def _on_schedule_toggle(self, _e: ft.ControlEvent) -> None:
        self._refresh_schedule_badge()
        if self.page is not None:
            self.page.update()

    def _on_schedule_type_change(self, _e: ft.ControlEvent) -> None:
        self.interval_minutes_field.error = None
        self.daily_hours_field.error = None
        self._sync_schedule_mode_panels()
        if self.page is not None:
            self.page.update()

    def _on_schedule_field_change(self, _e: ft.ControlEvent) -> None:
        self.interval_minutes_field.error = None
        self.daily_hours_field.error = None
        if self.page is not None:
            self.page.update()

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
        self.max_contacts_field.error = None
        self.contact_delay_field.error = None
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
        self.collect_phones_switch.value = False
        self.max_contacts_field.value = "10"
        self.max_contacts_field.error = None
        self.contact_delay_field.value = "5.0"
        self.contact_delay_field.error = None
        for cb in self.district_checks.values():
            cb.value = False
        self._refresh_delay_display()
        self._refresh_district_styles()
        self._refresh_divar_auth_banner()
        self._refresh_summary()
        if self.page is not None:
            self.page.update()

    def _build(self) -> ft.Control:
        header = build_page_header(
            title="Crawler Configuration",
            subtitle="Configure polite Tehran Divar collection parameters, compliance limits, and 24/7 scheduling",
        )

        policy_banner = build_callout_banner(
            title="Compliance Guardrails Active",
            message=(
                "Strictly respects robots.txt, enforces >= 2.5s crawl delay (>= 4.0s for opt-in "
                "authenticated contact lookups capped at <= 25/job), never bypasses CAPTCHA/auth, "
                "and halts immediately on HTTP 401/403/429."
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
                                tight=True,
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
            tight=True,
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

        self._refresh_divar_auth_banner()
        contact_card = build_section_card(
            title="Seller Phone Collection (Divar Account — Limited)",
            subtitle="Optional strictly capped phone extraction using your signed-in Divar account",
            header_right=ft.Row(
                spacing=10,
                tight=True,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[self.divar_auth_badge_holder, self.collect_phones_switch],
            ),
            content=ft.Column(
                spacing=12,
                controls=[
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=12,
                        controls=[
                            ft.Row(
                                spacing=8,
                                expand=True,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                controls=[
                                    ft.Icon(ft.Icons.CALL_OUTLINED, size=16, color=ACCENT_CYAN),
                                    self.contact_quota_hint,
                                ],
                            ),
                            self.manage_divar_account_btn,
                        ],
                    ),
                    self.contact_options_panel,
                ],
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
                        tight=True,
                        controls=[self.reset_btn, self.start_btn],
                    ),
                ],
            ),
            padding=16,
            bgcolor=BG_ELEVATED,
        )

        self._refresh_schedule_badge()
        self._sync_schedule_mode_panels()

        scheduler_card = build_section_card(
            title="24/7 Cloud Auto-Scheduler",
            subtitle="Persist recurring incremental collection in PostgreSQL across server restarts (Asia/Tehran)",
            header_right=ft.Row(
                spacing=12,
                tight=True,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[self.schedule_status_badge, self.schedule_enabled_switch],
            ),
            content=ft.Column(
                spacing=14,
                controls=[
                    ft.ResponsiveRow(
                        spacing=14,
                        run_spacing=14,
                        vertical_alignment=ft.CrossAxisAlignment.START,
                        controls=[
                            self.schedule_type_dd,
                            self.interval_panel,
                            self.daily_hours_panel,
                        ],
                    ),
                    self.pause_on_restricted_cb,
                    self.schedule_error_note,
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
                                ft.Row(
                                    spacing=8,
                                    expand=True,
                                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                    controls=[
                                        ft.Icon(ft.Icons.SCHEDULE_ROUNDED, size=16, color=ACCENT_CYAN),
                                        self.schedule_next_run_text,
                                    ],
                                ),
                                ft.Row(
                                    spacing=8,
                                    tight=True,
                                    controls=[self.load_saved_config_btn, self.save_schedule_btn],
                                ),
                            ],
                        ),
                    ),
                ],
            ),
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
                contact_card,
                action_bar,
                scheduler_card,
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

        self.max_contacts_field.error = None
        self.contact_delay_field.error = None
        if self.collect_phones_switch.value:
            raw_mc = (self.max_contacts_field.value or "").strip()
            try:
                mc = int(raw_mc)
                if not (1 <= mc <= 25):
                    self.max_contacts_field.error = "Must be between 1 and 25"
                    valid = False
            except ValueError:
                self.max_contacts_field.error = "Enter a valid integer (1–25)"
                valid = False

            raw_cd = (self.contact_delay_field.value or "").strip()
            try:
                cd = float(raw_cd)
                if not (4.0 <= cd <= 30.0):
                    self.contact_delay_field.error = "Must be between 4.0 and 30.0s"
                    valid = False
            except ValueError:
                self.contact_delay_field.error = "Enter a valid number (4.0–30.0)"
                valid = False

        if not valid and self.page is not None:
            self.page.update()
        return valid

    def _parse_daily_hours_list(self) -> list[str]:
        raw = (self.daily_hours_field.value or "").strip()
        return [part.strip() for part in raw.split(",") if part.strip()]

    def _validate_schedule_form(self) -> bool:
        valid = self._validate_form()
        self.interval_minutes_field.error = None
        self.daily_hours_field.error = None

        sched_type = self.schedule_type_dd.value or "interval"
        if sched_type == "interval":
            raw_min = (self.interval_minutes_field.value or "").strip()
            try:
                mins = int(raw_min)
                if not (10 <= mins <= 10080):
                    self.interval_minutes_field.error = "Must be between 10 and 10080 minutes"
                    valid = False
            except ValueError:
                self.interval_minutes_field.error = "Enter an integer >= 10"
                valid = False
        else:
            hours = self._parse_daily_hours_list()
            if not hours:
                self.daily_hours_field.error = "Enter at least one HH:MM time"
                valid = False
            else:
                for token in hours:
                    m = _TIME_HH_MM_RE.match(token)
                    if not m or not (0 <= int(m.group(1)) <= 23 and 0 <= int(m.group(2)) <= 59):
                        self.daily_hours_field.error = f"Invalid time '{token}'. Use HH:MM (00:00–23:59)"
                        valid = False
                        break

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
        try:
            max_contacts = max(1, min(25, int(self.max_contacts_field.value or 10)))
        except ValueError:
            max_contacts = 10
        try:
            contact_delay = max(4.0, min(30.0, round(float(self.contact_delay_field.value or 5.0), 1)))
        except ValueError:
            contact_delay = 5.0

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
            "collect_phone_numbers": bool(self.collect_phones_switch.value),
            "max_contact_fetches": max_contacts,
            "contact_delay_sec": contact_delay,
        }

    def build_schedule_payload(self) -> dict[str, Any]:
        """Build PUT /api/v1/crawler/schedule request payload combining schedule & current crawl config."""
        try:
            interval_mins = max(10, min(10080, int((self.interval_minutes_field.value or "120").strip())))
        except ValueError:
            interval_mins = 120

        hours = self._parse_daily_hours_list()
        if not hours:
            hours = ["08:00", "14:00", "20:00", "02:00"]

        return {
            "enabled": bool(self.schedule_enabled_switch.value),
            "schedule_type": self.schedule_type_dd.value or "interval",
            "interval_minutes": interval_mins,
            "daily_hours": hours,
            "timezone": "Asia/Tehran",
            "pause_on_restricted": bool(self.pause_on_restricted_cb.value),
            "crawl_config": self.build_start_payload(),
        }

    def apply_crawl_config(self, cfg: dict[str, Any]) -> None:
        """Load a persisted CrawlConfig dictionary into the form controls."""
        if not cfg:
            return
        self.adapter_dd.value = str(cfg.get("adapter") or "divar_public_ssr")
        self.category_dd.value = str(cfg.get("category") or "apartment_sell")
        self.mode_dd.value = str(cfg.get("mode") or "incremental")
        nbs = cfg.get("neighborhoods") or []
        self.neighborhood_field.value = ", ".join(str(x) for x in nbs)
        self.limit_field.value = str(cfg.get("limit") or 25)
        self.limit_field.error = None
        self.max_pages_field.value = str(cfg.get("max_pages") or 3)
        self.max_pages_field.error = None
        delay = max(2.5, min(30.0, float(cfg.get("request_delay_sec") or 6.0)))
        self.delay_slider.value = delay
        self.collect_phones_switch.value = bool(cfg.get("collect_phone_numbers", False))
        self.max_contacts_field.value = str(cfg.get("max_contact_fetches") or 10)
        self.max_contacts_field.error = None
        self.contact_delay_field.value = str(cfg.get("contact_delay_sec") or 5.0)
        self.contact_delay_field.error = None

        selected_districts = {int(d) for d in (cfg.get("districts") or [])}
        for d, cb in self.district_checks.items():
            cb.value = d in selected_districts

        self._refresh_delay_display()
        self._refresh_district_styles()
        self._refresh_divar_auth_banner()
        self._refresh_summary()

    def apply_schedule(
        self, payload: dict[str, Any], *, populate_crawl_form: bool = False
    ) -> None:
        """Render persisted schedule settings and timestamps into the Auto-Scheduler card."""
        self._last_schedule_payload = dict(payload or {})
        enabled = bool(payload.get("enabled", False))
        sched_type = str(payload.get("schedule_type") or "interval")
        interval_mins = int(payload.get("interval_minutes", 120) or 120)
        hours = payload.get("daily_hours") or ["08:00", "14:00", "20:00", "02:00"]

        self.schedule_enabled_switch.value = enabled
        self.schedule_type_dd.value = sched_type
        self.interval_minutes_field.value = str(interval_mins)
        self.daily_hours_field.value = ", ".join(str(h) for h in hours)
        self.pause_on_restricted_cb.value = bool(payload.get("pause_on_restricted", True))

        self._refresh_schedule_badge()
        self._sync_schedule_mode_panels()

        next_tehran = format_timestamp(payload.get("next_run_tehran"), fallback="—")
        last_tehran = format_timestamp(payload.get("last_run_tehran"), fallback="Never")
        last_status = str(payload.get("last_status") or "—")

        if enabled:
            self.schedule_next_run_text.value = (
                f"Next Run (Tehran): {next_tehran}  ·  Last Run: {last_tehran} ({last_status})"
            )
        else:
            self.schedule_next_run_text.value = (
                f"Schedule disabled  ·  Last Run: {last_tehran} ({last_status})"
            )

        last_err = payload.get("last_error")
        if last_err:
            self.schedule_error_note.value = f"Last notice: {last_err}"
            self.schedule_error_note.visible = True
        else:
            self.schedule_error_note.visible = False

        if populate_crawl_form and payload.get("crawl_config"):
            self.apply_crawl_config(payload["crawl_config"])

    def _on_load_saved_config(self, _e: ft.ControlEvent) -> None:
        cfg = self._last_schedule_payload.get("crawl_config")
        if cfg:
            self.apply_crawl_config(cfg)
            show_toast(self.page, "Loaded saved scheduled crawl configuration into form.")
        else:
            show_toast(self.page, "No saved schedule configuration available yet.", variant="info")
        if self.page is not None:
            self.page.update()

    async def _on_save_schedule(self, _e: ft.ControlEvent) -> None:
        if not self._validate_schedule_form():
            show_toast(self.page, "Fix highlighted schedule or crawler fields before saving.", is_error=True)
            return

        payload = self.build_schedule_payload()
        set_button_loading(self.save_schedule_btn, True, "Save Auto-Schedule", "Saving...")
        if self.page is not None:
            self.page.update()

        try:
            resp = await self.api.update_schedule(payload)
            self.apply_schedule(resp, populate_crawl_form=False)
            show_toast(self.page, resp.get("message") or "Auto-schedule saved.")
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)
        finally:
            set_button_loading(self.save_schedule_btn, False, "Save Auto-Schedule")
            if self.page is not None:
                self.page.update()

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
        try:
            auth = await self.api.get_divar_auth_status()
            self.state.divar_authenticated = bool(auth.get("authenticated", False))
            self.state.divar_phone_masked = auth.get("phone_masked")
            self.state.divar_quota_used = int(auth.get("daily_fetches_used", 0) or 0)
            self.state.divar_quota_limit = int(auth.get("daily_quota_limit", 25) or 25)
            self.state.divar_quota_remaining = int(auth.get("daily_quota_remaining", 0) or 0)
            self._refresh_divar_auth_banner()
        except ApiClientError:
            pass
        try:
            sched = await self.api.get_schedule()
            self.state.backend_online = True
            self.apply_schedule(sched, populate_crawl_form=not self._schedule_loaded_once)
            self._schedule_loaded_once = True
            if self.state.on_status_change:
                self.state.on_status_change()
            if self.page is not None:
                self.page.update()
        except ApiClientError:
            pass
