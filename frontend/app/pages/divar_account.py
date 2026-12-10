"""Screen 7: Divar Account Login, Session Token Import, and Daily Safety Quota."""

from __future__ import annotations

import asyncio
from typing import Any

import flet as ft

from frontend.app.components.ui_kit import (
    build_callout_banner,
    build_loading_indicator,
    build_page_header,
    build_section_card,
    build_tag_chip,
    danger_button,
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
    format_timestamp,
    show_toast,
)


class DivarAccountPage:
    """Screen 7: Sign into a personal Divar account and manage daily contact lookup caps."""

    def __init__(self, api: ApiClient, state: AppState) -> None:
        self.api = api
        self.state = state
        self.page: ft.Page | None = None
        self._last_session: dict[str, Any] = {}

        # Status header widgets
        self.status_badge_host = ft.Container()
        self.loading_indicator = build_loading_indicator("Syncing account...", visible=False)
        self.refresh_btn = secondary_button(
            "Refresh",
            icon=ft.Icons.REFRESH_ROUNDED,
            on_click=self._on_refresh_click,
        )
        self.logout_btn = danger_button(
            "Sign Out",
            icon=ft.Icons.LOGOUT_ROUNDED,
            on_click=self._on_logout_click,
            disabled=True,
        )

        # Session overview widgets
        self.account_phone_text = ft.Text("—", size=14, weight=ft.FontWeight.BOLD, font_family=FONT_MONO, color=TEXT_PRIMARY)
        self.token_preview_text = ft.Text("Not connected", size=12, font_family=FONT_MONO, color=TEXT_SECONDARY)
        self.token_expiry_text = ft.Text("—", size=12, font_family=FONT_MONO, color=TEXT_SECONDARY)
        self.auth_method_text = ft.Text("—", size=12, color=TEXT_SECONDARY)
        self.quota_summary_text = ft.Text("0 / 25 used today (25 remaining)", size=12, font_family=FONT_MONO, color=ACCENT_CYAN)
        self.total_fetches_text = ft.Text("0 lifetime lookups", size=11, color=TEXT_MUTED)
        self.quota_progress = ft.ProgressBar(
            value=0.0,
            color=ACCENT_CYAN,
            bgcolor=BG_INPUT,
            height=7,
            border_radius=ft.BorderRadius.all(RADIUS_PILL),
        )
        self.status_message_text = ft.Text(
            "Connect your Divar account below to enable limited seller phone lookups.",
            size=12,
            color=TEXT_SECONDARY,
        )

        # Method 1: Browser Sign-In + Token / Cookie Connect (recommended & CAPTCHA-safe)
        self.token_input_field = styled_text_field(
            label="Divar Session Token, Cookie Header, or cURL Snippet",
            hint_text="Paste 'token' cookie value (eyJ...), Cookie: token=...; did=..., or DevTools Copy as cURL",
            helper="Stored only in your local database. Never echoed back in API responses.",
            prefix_icon=ft.Icons.KEY_ROUNDED,
        )
        self.token_input_field.multiline = True
        self.token_input_field.min_lines = 2
        self.token_input_field.max_lines = 4

        self.token_phone_hint_field = styled_text_field(
            label="Optional Account Phone Label",
            hint_text="e.g. 09123456789 (optional — helps identify your account)",
            prefix_icon=ft.Icons.PHONE_ANDROID_ROUNDED,
            col={"xs": 12, "md": 6},
        )
        self.open_divar_btn = secondary_button(
            "Open divar.ir in Browser",
            icon=ft.Icons.OPEN_IN_NEW_ROUNDED,
            url="https://divar.ir",
        )
        self.connect_token_btn = primary_button(
            "Connect Divar Session",
            icon=ft.Icons.LINK_ROUNDED,
            on_click=self._on_import_token_click,
        )

        # Method 2: Direct SMS OTP Login
        self.otp_phone_field = styled_text_field(
            label="Iranian Mobile Number",
            hint_text="09123456789",
            prefix_icon=ft.Icons.SMS_OUTLINED,
            col={"xs": 12, "md": 6},
            keyboard_type=ft.KeyboardType.PHONE,
        )
        self.otp_code_field = styled_text_field(
            label="SMS Verification Code (OTP)",
            hint_text="Enter 5 or 6 digit code from Divar SMS",
            prefix_icon=ft.Icons.PIN_OUTLINED,
            col={"xs": 12, "md": 6},
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        self.send_otp_btn = secondary_button(
            "Send OTP Code",
            icon=ft.Icons.SEND_ROUNDED,
            on_click=self._on_send_otp_click,
        )
        self.confirm_otp_btn = primary_button(
            "Verify & Sign In",
            icon=ft.Icons.VERIFIED_USER_OUTLINED,
            on_click=self._on_confirm_otp_click,
        )
        self.otp_feedback_slot = ft.Container(visible=False)

        # Safety Quota Settings
        self.quota_limit_field = styled_text_field(
            label="Daily Contact Lookup Cap (1 – 50 / day)",
            value="25",
            helper="Resets automatically each day (Asia/Tehran). Lower caps protect your account from Divar rate limits.",
            prefix_icon=ft.Icons.SHIELD_OUTLINED,
            col={"xs": 12, "md": 5},
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        self.save_quota_btn = primary_button(
            "Save Safety Quota",
            icon=ft.Icons.SAVE_OUTLINED,
            on_click=self._on_save_quota_click,
        )

        # Contact Phone Lookup Queue (All Unfetched OR Filtered — strictly capped & rate-limited)
        self._queue_polling = False
        self._queue_status_data: dict[str, Any] = {}
        self.queue_status_badge_host = ft.Container()
        self.queue_mode_dd = styled_dropdown(
            label="Queue Selection Mode",
            value="all_unfetched",
            options=[
                ft.dropdown.Option(
                    key="all_unfetched",
                    text="All Collected Unfetched Listings (Safe Slow Batch)",
                ),
                ft.dropdown.Option(
                    key="filtered",
                    text="Filtered Listings (Target Specific Criteria)",
                ),
            ],
            col={"xs": 12, "md": 5},
            on_select=self._on_queue_mode_change,
        )
        self.queue_max_items_field = styled_text_field(
            label="Max Listings / Run (1 – 25)",
            value="10",
            helper="Hard cap per run (also bounded by remaining daily quota)",
            col={"xs": 6, "md": 3},
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        self.queue_delay_field = styled_text_field(
            label="Delay Between Lookups (4 – 120 s)",
            value="15.0",
            helper="Slower spacing helps protect your Divar account",
            col={"xs": 6, "md": 4},
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        self.queue_skip_unavail_cb = styled_checkbox(
            label="Skip listings previously marked chat-only, hidden, or 404",
            value=True,
        )

        # Queue filter controls (visible when mode == "filtered")
        self.queue_search_field = styled_text_field(
            label="Search Title / ID / Neighborhood",
            hint_text="e.g. نیاوران",
            col={"xs": 12, "md": 4},
        )
        self.queue_district_dd = styled_dropdown(
            label="District",
            value="",
            options=[ft.dropdown.Option(key="", text="All Districts")]
            + [ft.dropdown.Option(key=f"منطقه {d}", text=f"منطقه {d}") for d in range(1, 23)],
            col={"xs": 6, "md": 4},
        )
        self.queue_neighborhood_field = styled_text_field(
            label="Neighborhood",
            hint_text="Persian name",
            col={"xs": 6, "md": 4},
        )
        self.queue_min_price_field = styled_text_field(
            label="Min Price (Toman)",
            col={"xs": 6, "md": 3},
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        self.queue_max_price_field = styled_text_field(
            label="Max Price (Toman)",
            col={"xs": 6, "md": 3},
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        self.queue_min_area_field = styled_text_field(
            label="Min Area (m²)",
            col={"xs": 6, "md": 2},
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        self.queue_max_area_field = styled_text_field(
            label="Max Area (m²)",
            col={"xs": 6, "md": 2},
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        self.queue_bedrooms_field = styled_text_field(
            label="Beds",
            col={"xs": 6, "md": 2},
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        self.queue_validity_dd = styled_dropdown(
            label="Record Validity",
            value="true",
            options=[
                ft.dropdown.Option(key="", text="All Records"),
                ft.dropdown.Option(key="true", text="Valid Only"),
                ft.dropdown.Option(key="false", text="Flagged Only"),
            ],
            col={"xs": 12, "md": 4},
        )
        self.queue_filters_panel = ft.Container(
            visible=False,
            bgcolor=BG_ELEVATED,
            border=ft.Border.all(1, BORDER_SUBTLE),
            border_radius=ft.BorderRadius.all(RADIUS_MD),
            padding=ft.Padding.all(12),
            content=ft.Column(
                spacing=10,
                controls=[
                    ft.Text(
                        "FILTERED QUEUE CRITERIA",
                        size=11,
                        weight=ft.FontWeight.W_600,
                        color=TEXT_MUTED,
                    ),
                    ft.ResponsiveRow(
                        spacing=10,
                        run_spacing=10,
                        controls=[
                            self.queue_search_field,
                            self.queue_district_dd,
                            self.queue_neighborhood_field,
                            self.queue_min_price_field,
                            self.queue_max_price_field,
                            self.queue_min_area_field,
                            self.queue_max_area_field,
                            self.queue_bedrooms_field,
                            self.queue_validity_dd,
                        ],
                    ),
                ],
            ),
        )

        self.queue_preview_btn = secondary_button(
            "Preview Queue",
            icon=ft.Icons.PREVIEW_OUTLINED,
            on_click=self._on_queue_preview_click,
        )
        self.queue_start_btn = primary_button(
            "Start Phone Queue",
            icon=ft.Icons.PLAY_ARROW_ROUNDED,
            on_click=self._on_queue_start_click,
        )
        self.queue_pause_btn = secondary_button(
            "Pause",
            icon=ft.Icons.PAUSE_ROUNDED,
            on_click=self._on_queue_pause_resume_click,
            disabled=True,
        )
        self.queue_stop_btn = danger_button(
            "Stop",
            icon=ft.Icons.STOP_ROUNDED,
            on_click=self._on_queue_stop_click,
            disabled=True,
        )

        self.queue_summary_text = ft.Text(
            "Select All Unfetched or Filtered mode, preview matched listings, then start the capped queue.",
            size=12,
            color=TEXT_SECONDARY,
        )
        self.queue_progress = ft.ProgressBar(
            value=0.0,
            color=ACCENT_PRIMARY,
            bgcolor=BG_INPUT,
            height=7,
            border_radius=ft.BorderRadius.all(RADIUS_PILL),
        )
        self.queue_counters_text = ft.Text(
            "0 / 0 processed · 0 fetched · 0 unavailable · 0 errors",
            size=12,
            font_family=FONT_MONO,
            color=TEXT_PRIMARY,
        )
        self.queue_events_list = ft.Column(spacing=4, scroll=ft.ScrollMode.AUTO, height=130)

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

    @staticmethod
    def _info_tile(label: str, value_ctrl: ft.Control, col: dict[str, int]) -> ft.Container:
        return ft.Container(
            col=col,
            bgcolor=BG_INPUT,
            border=ft.Border.all(1, BORDER_SUBTLE),
            border_radius=ft.BorderRadius.all(RADIUS_MD),
            padding=ft.Padding.symmetric(horizontal=12, vertical=10),
            content=ft.Column(
                spacing=4,
                controls=[
                    ft.Text(label, size=11, color=TEXT_MUTED, weight=ft.FontWeight.W_500),
                    value_ctrl,
                ],
            ),
        )

    def _apply_quota_preset(self, val: int) -> None:
        self.quota_limit_field.value = str(val)
        self.quota_limit_field.error = None
        if self.page is not None:
            self.page.update()

    def _apply_queue_delay_preset(self, seconds: float) -> None:
        self.queue_delay_field.value = f"{seconds:.1f}"
        self.queue_delay_field.error = None
        if self.page is not None:
            self.page.update()

    def _on_queue_mode_change(self, _e: ft.ControlEvent | None = None) -> None:
        is_filtered = (self.queue_mode_dd.value or "all_unfetched") == "filtered"
        self.queue_filters_panel.visible = is_filtered
        if not is_filtered and (self.queue_delay_field.value or "").strip() in {"", "5.0", "8.0"}:
            self.queue_delay_field.value = "15.0"
        elif is_filtered and (self.queue_delay_field.value or "").strip() == "15.0":
            self.queue_delay_field.value = "8.0"
        if self.page is not None:
            self.page.update()

    def _build(self) -> ft.Control:
        self.status_badge_host.content = build_tag_chip("NOT SIGNED IN", color=TEXT_MUTED)

        header = build_page_header(
            title="Divar Account",
            subtitle="Authenticate with your own Divar account to perform strictly limited seller phone lookups",
            badge=self.status_badge_host,
            actions=[self.loading_indicator, self.refresh_btn, self.logout_btn],
        )

        safety_banner = build_callout_banner(
            title="Account Safety & Compliance Notice",
            message=(
                "Divar limits how many seller phone numbers a single account can view per day. "
                "This app enforces >= 4.0s spacing, a strict per-job cap (max 25), a daily safety quota, "
                "and halts immediately on HTTP 401/403/429 or CAPTCHA without attempting any bypass."
            ),
            variant="warning",
            icon=ft.Icons.SECURITY_ROUNDED,
        )

        session_card = build_section_card(
            title="Active Session & Daily Safety Quota",
            subtitle="Current authentication status and remaining daily contact lookups (Asia/Tehran reset)",
            content=ft.Column(
                spacing=14,
                controls=[
                    ft.ResponsiveRow(
                        spacing=12,
                        run_spacing=12,
                        controls=[
                            self._info_tile("Account Phone", self.account_phone_text, {"xs": 6, "md": 3}),
                            self._info_tile("Session Token", self.token_preview_text, {"xs": 6, "md": 3}),
                            self._info_tile("Token Expires", self.token_expiry_text, {"xs": 6, "md": 3}),
                            self._info_tile("Auth Method", self.auth_method_text, {"xs": 6, "md": 3}),
                        ],
                    ),
                    ft.Container(
                        bgcolor=BG_ELEVATED,
                        border=ft.Border.all(1, BORDER_SUBTLE),
                        border_radius=ft.BorderRadius.all(RADIUS_MD),
                        padding=ft.Padding.symmetric(horizontal=14, vertical=12),
                        content=ft.Column(
                            spacing=6,
                            controls=[
                                ft.Row(
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                    controls=[
                                        self.quota_summary_text,
                                        self.total_fetches_text,
                                    ],
                                ),
                                self.quota_progress,
                                self.status_message_text,
                            ],
                        ),
                    ),
                ],
            ),
        )

        browser_steps = ft.Container(
            bgcolor=BG_ELEVATED,
            border=ft.Border.all(1, BORDER_SUBTLE),
            border_radius=ft.BorderRadius.all(RADIUS_MD),
            padding=ft.Padding.all(12),
            content=ft.Column(
                spacing=4,
                controls=[
                    ft.Text("How to connect cleanly via your browser (works even when Divar enforces CAPTCHA):", size=12, weight=ft.FontWeight.W_600, color=TEXT_PRIMARY),
                    ft.Text("1. Click 'Open divar.ir in Browser' and sign in normally with your mobile OTP.", size=12, color=TEXT_SECONDARY),
                    ft.Text("2. Press F12 -> Application -> Cookies -> https://divar.ir -> copy the value of the 'token' cookie.", size=12, color=TEXT_SECONDARY),
                    ft.Text("   (Alternatively, in Network tab right-click any api.divar.ir request -> Copy as cURL and paste it here.)", size=11, color=TEXT_MUTED),
                    ft.Text("3. Paste below and click 'Connect Divar Session'.", size=12, color=TEXT_SECONDARY),
                ],
            ),
        )

        token_card = build_section_card(
            title="Method 1 — Browser Sign-In & Session Connect (Recommended)",
            subtitle="Reliable & CAPTCHA-safe: sign in directly on divar.ir and link your active browser session token",
            header_right=self.open_divar_btn,
            content=ft.Column(
                spacing=12,
                controls=[
                    browser_steps,
                    self.token_input_field,
                    ft.ResponsiveRow(
                        spacing=12,
                        run_spacing=12,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            self.token_phone_hint_field,
                            ft.Container(
                                col={"xs": 12, "md": 6},
                                alignment=ft.Alignment.CENTER_RIGHT,
                                content=self.connect_token_btn,
                            ),
                        ],
                    ),
                ],
            ),
        )

        otp_card = build_section_card(
            title="Method 2 — Direct SMS OTP Sign-In",
            subtitle="Request and verify a Divar SMS code directly (if Divar responds with LoginPlatformDenied or CAPTCHA, use Method 1 above)",
            content=ft.Column(
                spacing=12,
                controls=[
                    ft.ResponsiveRow(
                        spacing=12,
                        run_spacing=12,
                        controls=[
                            self.otp_phone_field,
                            self.otp_code_field,
                        ],
                    ),
                    self.otp_feedback_slot,
                    ft.Row(
                        spacing=10,
                        alignment=ft.MainAxisAlignment.END,
                        controls=[self.send_otp_btn, self.confirm_otp_btn],
                    ),
                ],
            ),
        )

        quota_presets = ft.Row(
            wrap=True,
            spacing=8,
            run_spacing=6,
            controls=[
                self._preset_chip(f"{v}/day", lambda _e, limit=v: self._apply_quota_preset(limit))
                for v in (10, 15, 25, 35, 50)
            ],
        )

        quota_card = build_section_card(
            title="Daily Account Safety Quota",
            subtitle="Hard maximum contact lookups permitted per day across both crawl jobs and manual lookups",
            content=ft.Column(
                spacing=12,
                controls=[
                    ft.ResponsiveRow(
                        spacing=12,
                        run_spacing=12,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            self.quota_limit_field,
                            ft.Container(
                                col={"xs": 12, "md": 7},
                                content=ft.Row(
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                    wrap=True,
                                    spacing=10,
                                    controls=[quota_presets, self.save_quota_btn],
                                ),
                            ),
                        ],
                    ),
                ],
            ),
        )

        self.queue_status_badge_host.content = build_tag_chip("QUEUE IDLE", color=TEXT_MUTED)
        queue_delay_presets = ft.Row(
            wrap=True,
            spacing=8,
            run_spacing=6,
            controls=[
                self._preset_chip(
                    f"{int(sec)}s delay",
                    lambda _e, s=sec: self._apply_queue_delay_preset(s),
                )
                for sec in (8.0, 15.0, 30.0, 60.0)
            ],
        )

        queue_card = build_section_card(
            title="Contact Phone Lookup Queue (Stored Listings — Capped)",
            subtitle="Queue already-collected listings sequentially with polite spacing (All Unfetched or Filtered; capped <= 25/run & daily quota)",
            header_right=self.queue_status_badge_host,
            content=ft.Column(
                spacing=12,
                controls=[
                    ft.ResponsiveRow(
                        spacing=12,
                        run_spacing=12,
                        controls=[
                            self.queue_mode_dd,
                            self.queue_max_items_field,
                            self.queue_delay_field,
                        ],
                    ),
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        wrap=True,
                        spacing=10,
                        controls=[self.queue_skip_unavail_cb, queue_delay_presets],
                    ),
                    self.queue_filters_panel,
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        wrap=True,
                        spacing=10,
                        controls=[
                            ft.Row(spacing=8, tight=True, controls=[self.queue_preview_btn, self.queue_start_btn]),
                            ft.Row(spacing=8, tight=True, controls=[self.queue_pause_btn, self.queue_stop_btn]),
                        ],
                    ),
                    ft.Container(
                        bgcolor=BG_ELEVATED,
                        border=ft.Border.all(1, BORDER_SUBTLE),
                        border_radius=ft.BorderRadius.all(RADIUS_MD),
                        padding=ft.Padding.all(12),
                        content=ft.Column(
                            spacing=6,
                            controls=[
                                self.queue_counters_text,
                                self.queue_progress,
                                self.queue_summary_text,
                                ft.Divider(height=1, color=BORDER_SUBTLE),
                                self.queue_events_list,
                            ],
                        ),
                    ),
                ],
            ),
        )

        return ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            spacing=16,
            controls=[
                header,
                safety_banner,
                session_card,
                queue_card,
                token_card,
                otp_card,
                quota_card,
            ],
        )

    def apply_session(self, payload: dict[str, Any]) -> None:
        """Render non-sensitive DivarSession status payload into UI controls & shared AppState."""
        self._last_session = dict(payload or {})
        authed = bool(payload.get("authenticated", False))
        status_label = str(payload.get("status") or "logged_out")
        used = int(payload.get("daily_fetches_used", 0) or 0)
        limit = max(1, int(payload.get("daily_quota_limit", 25) or 25))
        remaining = max(0, int(payload.get("daily_quota_remaining", max(0, limit - used)) or 0))
        total = int(payload.get("total_fetches", 0) or 0)

        self.state.divar_authenticated = authed
        self.state.divar_phone_masked = payload.get("phone_masked")
        self.state.divar_quota_used = used
        self.state.divar_quota_limit = limit
        self.state.divar_quota_remaining = remaining

        if authed:
            self.status_badge_host.content = build_tag_chip("CONNECTED", color=COLOR_SUCCESS)
        elif status_label == "expired":
            self.status_badge_host.content = build_tag_chip("SESSION EXPIRED", color=COLOR_ERROR)
        elif status_label == "rate_limited":
            self.status_badge_host.content = build_tag_chip("RATE LIMITED", color=COLOR_WARNING)
        elif status_label == "pending_otp":
            self.status_badge_host.content = build_tag_chip("AWAITING OTP", color=COLOR_INFO)
        else:
            self.status_badge_host.content = build_tag_chip("NOT SIGNED IN", color=TEXT_MUTED)

        self.logout_btn.disabled = not bool(authed or payload.get("token_preview"))
        self.account_phone_text.value = str(payload.get("phone_masked") or "—")
        self.token_preview_text.value = str(payload.get("token_preview") or "Not connected")
        self.token_expiry_text.value = format_timestamp(payload.get("token_expires_at"), fallback="Unknown / Session")
        self.auth_method_text.value = (
            "Browser Token" if payload.get("auth_method") == "token_import" else "Direct SMS OTP"
        )
        self.quota_summary_text.value = f"{used} / {limit} used today ({remaining} remaining)"
        self.total_fetches_text.value = f"{total:,} lifetime lookups"
        self.quota_progress.value = min(1.0, used / limit)
        self.quota_progress.color = (
            COLOR_ERROR if remaining == 0 else (COLOR_WARNING if remaining <= 5 else ACCENT_CYAN)
        )
        self.quota_limit_field.value = str(limit)
        self.status_message_text.value = str(
            payload.get("status_message")
            or ("Connected and ready for limited contact lookups." if authed else "Sign in above to enable seller phone lookups.")
        )

        if self.state.on_status_change:
            self.state.on_status_change()

    async def refresh(self) -> None:
        self.loading_indicator.visible = True
        set_button_loading(self.refresh_btn, True, "Refresh", "Syncing...")
        if self.page is not None:
            self.page.update()
        try:
            data = await self.api.get_divar_auth_status()
            self.state.backend_online = True
            self.apply_session(data)
            try:
                q_status = await self.api.get_contact_queue_status()
                self.apply_queue_status(q_status)
                if q_status.get("is_running"):
                    self.start_queue_polling()
            except ApiClientError:
                pass
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)
        finally:
            self.loading_indicator.visible = False
            set_button_loading(self.refresh_btn, False, "Refresh")
            if self.page is not None:
                self.page.update()

    def build_queue_payload(self) -> dict[str, Any]:
        """Build validated ContactQueueRequest payload from UI controls."""
        def _to_int(txt: str | None) -> int | None:
            raw = (txt or "").strip()
            if not raw:
                return None
            return int(raw)

        def _to_float(txt: str | None) -> float | None:
            raw = (txt or "").strip()
            if not raw:
                return None
            return float(raw)

        mode = self.queue_mode_dd.value or "all_unfetched"
        try:
            max_items = max(1, min(25, int((self.queue_max_items_field.value or "10").strip())))
        except ValueError:
            max_items = 10
        try:
            delay_sec = max(4.0, min(120.0, float((self.queue_delay_field.value or "15.0").strip())))
        except ValueError:
            delay_sec = 15.0

        payload: dict[str, Any] = {
            "mode": mode,
            "max_items": max_items,
            "delay_sec": delay_sec,
            "skip_unavailable": bool(self.queue_skip_unavail_cb.value),
        }
        if mode == "filtered":
            val_choice = (self.queue_validity_dd.value or "").strip()
            is_valid = True if val_choice == "true" else (False if val_choice == "false" else None)
            payload.update(
                {
                    "search": (self.queue_search_field.value or "").strip() or None,
                    "district": (self.queue_district_dd.value or "").strip() or None,
                    "neighborhood": (self.queue_neighborhood_field.value or "").strip() or None,
                    "min_price": _to_int(self.queue_min_price_field.value),
                    "max_price": _to_int(self.queue_max_price_field.value),
                    "min_area": _to_float(self.queue_min_area_field.value),
                    "max_area": _to_float(self.queue_max_area_field.value),
                    "bedrooms": _to_int(self.queue_bedrooms_field.value),
                    "is_valid": is_valid,
                }
            )
        return payload

    def validate_queue_form(self) -> bool:
        valid = True
        self.queue_max_items_field.error = None
        self.queue_delay_field.error = None

        try:
            mc = int((self.queue_max_items_field.value or "").strip())
            if not (1 <= mc <= 25):
                self.queue_max_items_field.error = "1 to 25"
                valid = False
        except ValueError:
            self.queue_max_items_field.error = "Integer (1–25)"
            valid = False

        try:
            ds = float((self.queue_delay_field.value or "").strip())
            if not (4.0 <= ds <= 120.0):
                self.queue_delay_field.error = "4.0 to 120.0s"
                valid = False
        except ValueError:
            self.queue_delay_field.error = "Number (4–120)"
            valid = False

        if (self.queue_mode_dd.value or "all_unfetched") == "filtered":
            for fld in (self.queue_min_price_field, self.queue_max_price_field, self.queue_bedrooms_field):
                fld.error = None
                raw = (fld.value or "").strip()
                if raw:
                    try:
                        if int(raw) < 0:
                            fld.error = ">= 0"
                            valid = False
                    except ValueError:
                        fld.error = "Invalid integer"
                        valid = False
            for fld in (self.queue_min_area_field, self.queue_max_area_field):
                fld.error = None
                raw = (fld.value or "").strip()
                if raw:
                    try:
                        if float(raw) < 0:
                            fld.error = ">= 0"
                            valid = False
                    except ValueError:
                        fld.error = "Invalid number"
                        valid = False

        if not valid and self.page is not None:
            self.page.update()
        return valid

    def apply_queue_status(self, data: dict[str, Any]) -> None:
        self._queue_status_data = dict(data or {})
        is_running = bool(data.get("is_running", False))
        st = str(data.get("status") or "idle").lower()
        queued = int(data.get("queued_total", 0) or 0)
        processed = int(data.get("processed", 0) or 0)
        fetched = int(data.get("fetched", 0) or 0)
        unavailable = int(data.get("unavailable", 0) or 0)
        errors = int(data.get("errors", 0) or 0)
        pct = float(data.get("progress_percent", 0.0) or 0.0)

        color_map = {
            "running": ACCENT_CYAN,
            "paused": COLOR_WARNING,
            "stopping": COLOR_WARNING,
            "completed": COLOR_SUCCESS,
            "stopped": TEXT_SECONDARY,
            "stopped_restricted": COLOR_ERROR,
            "failed": COLOR_ERROR,
        }
        self.queue_status_badge_host.content = build_tag_chip(
            f"QUEUE {st.upper()}",
            color=color_map.get(st, TEXT_MUTED),
        )
        self.queue_start_btn.disabled = is_running
        self.queue_pause_btn.disabled = not is_running
        self.queue_pause_btn.content = "Resume" if st == "paused" else "Pause"
        self.queue_pause_btn.icon = ft.Icons.PLAY_ARROW_ROUNDED if st == "paused" else ft.Icons.PAUSE_ROUNDED
        self.queue_stop_btn.disabled = not is_running

        self.queue_progress.value = min(1.0, max(0.0, pct / 100.0))
        self.queue_counters_text.value = (
            f"{processed} / {queued} processed · {fetched} fetched · "
            f"{unavailable} unavailable · {errors} errors  ({pct:.0f}%)"
        )
        cur_lid = data.get("current_listing_id")
        stop_reason = data.get("stop_reason")
        if is_running and cur_lid:
            self.queue_summary_text.value = (
                f"Processing listing {cur_lid} (delay {float(data.get('delay_sec', 15.0)):.1f}s) · "
                f"Daily quota left: {data.get('daily_quota_remaining', '?')}/{data.get('daily_quota_limit', '?')}"
            )
        elif stop_reason:
            self.queue_summary_text.value = str(stop_reason)

        events = data.get("recent_events") or []
        controls: list[ft.Control] = []
        for ev in events[:25]:
            lvl = str(ev.get("level") or "INFO").upper()
            col = COLOR_ERROR if lvl == "ERROR" else (COLOR_WARNING if lvl == "WARNING" else TEXT_SECONDARY)
            ts = format_timestamp(ev.get("timestamp"), fallback="")
            msg = str(ev.get("message") or "")
            controls.append(
                ft.Text(f"[{ts}] {lvl}: {msg}", size=11, font_family=FONT_MONO, color=col, selectable=True)
            )
        self.queue_events_list.controls = controls or [
            ft.Text("No queue activity yet.", size=11, color=TEXT_MUTED)
        ]

        # Keep top quota bar in sync
        if "daily_fetches_used" in data and "daily_quota_limit" in data:
            used = int(data["daily_fetches_used"])
            limit = max(1, int(data["daily_quota_limit"]))
            rem = max(0, int(data.get("daily_quota_remaining", limit - used)))
            self.state.divar_quota_used = used
            self.state.divar_quota_limit = limit
            self.state.divar_quota_remaining = rem
            self.quota_summary_text.value = f"{used} / {limit} used today ({rem} remaining)"
            self.quota_progress.value = min(1.0, used / limit)

    def start_queue_polling(self) -> None:
        if self._queue_polling or self.page is None:
            return
        self._queue_polling = True
        self.page.run_task(self._poll_queue_loop)

    def stop_queue_polling(self) -> None:
        self._queue_polling = False

    async def _poll_queue_loop(self) -> None:
        while self._queue_polling:
            try:
                q_status = await self.api.get_contact_queue_status()
                self.apply_queue_status(q_status)
                if self.page is not None:
                    self.page.update()
                if not q_status.get("is_running"):
                    self._queue_polling = False
                    # Refresh session status once queue finishes
                    try:
                        sess = await self.api.get_divar_auth_status()
                        self.apply_session(sess)
                        if self.page is not None:
                            self.page.update()
                    except ApiClientError:
                        pass
                    break
            except ApiClientError:
                self._queue_polling = False
                break
            await asyncio.sleep(2.0)

    async def _on_queue_preview_click(self, _e: ft.ControlEvent) -> None:
        if not self.validate_queue_form():
            show_toast(self.page, "Fix highlighted queue settings first.", is_error=True)
            return
        set_button_loading(self.queue_preview_btn, True, "Preview Queue", "Checking...")
        if self.page is not None:
            self.page.update()
        try:
            res = await self.api.preview_contact_queue(self.build_queue_payload())
            matched = int(res.get("matched_total", 0))
            eff = int(res.get("effective_queue_size", 0))
            rem = int(res.get("daily_quota_remaining", 0))
            est = float(res.get("estimated_duration_sec", 0.0))
            self.queue_summary_text.value = (
                f"Preview ({res.get('mode')}): {matched:,} unfetched listing(s) matched · "
                f"will queue {eff} (capped by max_items & {rem} daily quota left) · est. ~{est:.0f}s."
            )
            samples = res.get("sample_listings") or []
            if samples:
                self.queue_events_list.controls = [
                    ft.Text(
                        f"• {s.get('listing_id')} — {s.get('neighborhood') or s.get('district') or 'Tehran'} — {s.get('title') or ''}",
                        size=11,
                        font_family=FONT_MONO,
                        color=TEXT_SECONDARY,
                    )
                    for s in samples
                ]
            show_toast(self.page, f"Queue preview ready: {eff} of {matched} listing(s) eligible.")
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)
        finally:
            set_button_loading(self.queue_preview_btn, False, "Preview Queue")
            if self.page is not None:
                self.page.update()

    async def _on_queue_start_click(self, _e: ft.ControlEvent) -> None:
        if not self.validate_queue_form():
            show_toast(self.page, "Fix highlighted queue settings before starting.", is_error=True)
            return
        set_button_loading(self.queue_start_btn, True, "Start Phone Queue", "Starting...")
        if self.page is not None:
            self.page.update()
        try:
            res = await self.api.start_contact_queue(self.build_queue_payload())
            self.apply_queue_status(res)
            self.start_queue_polling()
            show_toast(
                self.page,
                f"Started contact queue for {res.get('queued_total', 0)} listing(s).",
            )
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)
        finally:
            set_button_loading(self.queue_start_btn, False, "Start Phone Queue")
            if self.page is not None:
                self.page.update()

    async def _on_queue_pause_resume_click(self, _e: ft.ControlEvent) -> None:
        st = str(self._queue_status_data.get("status") or "").lower()
        try:
            if st == "paused":
                resp = await self.api.resume_contact_queue()
            else:
                resp = await self.api.pause_contact_queue()
            show_toast(self.page, resp.get("message") or "Updated queue state.")
            q_status = await self.api.get_contact_queue_status()
            self.apply_queue_status(q_status)
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)
        if self.page is not None:
            self.page.update()

    async def _on_queue_stop_click(self, _e: ft.ControlEvent) -> None:
        try:
            resp = await self.api.stop_contact_queue()
            show_toast(self.page, resp.get("message") or "Stopping queue...")
            q_status = await self.api.get_contact_queue_status()
            self.apply_queue_status(q_status)
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)
        if self.page is not None:
            self.page.update()

    async def _on_refresh_click(self, _e: ft.ControlEvent) -> None:
        await self.refresh()

    async def _on_import_token_click(self, _e: ft.ControlEvent) -> None:
        raw = (self.token_input_field.value or "").strip()
        self.token_input_field.error = None
        if not raw:
            self.token_input_field.error = "Paste your Divar token cookie, Cookie header, or cURL snippet."
            if self.page is not None:
                self.page.update()
            return

        set_button_loading(self.connect_token_btn, True, "Connect Divar Session", "Connecting...")
        if self.page is not None:
            self.page.update()
        try:
            resp = await self.api.import_divar_token(
                raw,
                phone_hint=(self.token_phone_hint_field.value or "").strip() or None,
            )
            self.token_input_field.value = ""
            self.apply_session(resp.get("session") or {})
            show_toast(self.page, resp.get("message") or "Divar account connected.")
        except ApiClientError as exc:
            self.token_input_field.error = str(exc)
            show_toast(self.page, str(exc), is_error=True)
        finally:
            set_button_loading(self.connect_token_btn, False, "Connect Divar Session")
            if self.page is not None:
                self.page.update()

    async def _on_send_otp_click(self, _e: ft.ControlEvent) -> None:
        phone = (self.otp_phone_field.value or "").strip()
        self.otp_phone_field.error = None
        if not phone:
            self.otp_phone_field.error = "Enter your Iranian mobile number (09...)"
            if self.page is not None:
                self.page.update()
            return

        set_button_loading(self.send_otp_btn, True, "Send OTP Code", "Sending...")
        if self.page is not None:
            self.page.update()
        try:
            resp = await self.api.request_divar_otp(phone)
            self.apply_session(resp.get("session") or {})
            ok = bool(resp.get("ok"))
            msg = str(resp.get("message") or "")
            self.otp_feedback_slot.visible = True
            self.otp_feedback_slot.content = build_callout_banner(
                title="OTP Sent" if ok else "Direct OTP Restricted",
                message=msg,
                variant="success" if ok else "warning",
                icon=ft.Icons.MARK_EMAIL_READ_OUTLINED if ok else ft.Icons.INFO_OUTLINE_ROUNDED,
            )
            show_toast(self.page, msg, is_error=not ok)
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)
        finally:
            set_button_loading(self.send_otp_btn, False, "Send OTP Code")
            if self.page is not None:
                self.page.update()

    async def _on_confirm_otp_click(self, _e: ft.ControlEvent) -> None:
        phone = (self.otp_phone_field.value or "").strip()
        code = (self.otp_code_field.value or "").strip()
        self.otp_phone_field.error = None
        self.otp_code_field.error = None
        has_err = False
        if not phone:
            self.otp_phone_field.error = "Required"
            has_err = True
        if not code:
            self.otp_code_field.error = "Enter the SMS code"
            has_err = True
        if has_err:
            if self.page is not None:
                self.page.update()
            return

        set_button_loading(self.confirm_otp_btn, True, "Verify & Sign In", "Verifying...")
        if self.page is not None:
            self.page.update()
        try:
            resp = await self.api.confirm_divar_otp(phone, code)
            self.apply_session(resp.get("session") or {})
            ok = bool(resp.get("ok"))
            msg = str(resp.get("message") or "")
            self.otp_feedback_slot.visible = True
            self.otp_feedback_slot.content = build_callout_banner(
                title="Signed In" if ok else "Verification Failed",
                message=msg,
                variant="success" if ok else "warning",
                icon=ft.Icons.CHECK_CIRCLE_OUTLINE if ok else ft.Icons.WARNING_AMBER_ROUNDED,
            )
            if ok:
                self.otp_code_field.value = ""
            show_toast(self.page, msg, is_error=not ok)
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)
        finally:
            set_button_loading(self.confirm_otp_btn, False, "Verify & Sign In")
            if self.page is not None:
                self.page.update()

    def _validate_quota_field(self) -> int | None:
        self.quota_limit_field.error = None
        raw = (self.quota_limit_field.value or "").strip()
        try:
            val = int(raw)
            if not (1 <= val <= 50):
                self.quota_limit_field.error = "Must be between 1 and 50"
                return None
            return val
        except ValueError:
            self.quota_limit_field.error = "Enter a valid integer (1–50)"
            return None

    async def _on_save_quota_click(self, _e: ft.ControlEvent) -> None:
        val = self._validate_quota_field()
        if val is None:
            if self.page is not None:
                self.page.update()
            return
        set_button_loading(self.save_quota_btn, True, "Save Safety Quota", "Saving...")
        if self.page is not None:
            self.page.update()
        try:
            resp = await self.api.update_divar_auth_settings(val)
            self.apply_session(resp.get("session") or {})
            show_toast(self.page, resp.get("message") or "Daily quota updated.")
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)
        finally:
            set_button_loading(self.save_quota_btn, False, "Save Safety Quota")
            if self.page is not None:
                self.page.update()

    async def _execute_logout(self) -> None:
        set_button_loading(self.logout_btn, True, "Sign Out", "Signing out...")
        if self.page is not None:
            self.page.update()
        try:
            resp = await self.api.logout_divar()
            self.apply_session(resp.get("session") or {})
            show_toast(self.page, resp.get("message") or "Signed out of Divar account.")
        except ApiClientError as exc:
            show_toast(self.page, str(exc), is_error=True)
        finally:
            set_button_loading(self.logout_btn, False, "Sign Out")
            if self.page is not None:
                self.page.update()

    def _on_logout_click(self, _e: ft.ControlEvent) -> None:
        open_confirm_dialog(
            self.page,
            title="Sign Out of Divar Account",
            message="This clears the saved Divar session token from the database. Already collected phone numbers remain saved.",
            confirm_label="Sign Out",
            is_destructive=True,
            on_confirm=self._execute_logout,
        )
