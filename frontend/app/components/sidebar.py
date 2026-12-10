"""Modern collapsible desktop navigation sidebar component."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import flet as ft

from frontend.app.theme.tokens import (
    ACCENT_CYAN,
    ACCENT_PRIMARY,
    ACCENT_PRIMARY_LIGHT,
    BG_HOVER,
    BG_INPUT,
    BG_SIDEBAR,
    BORDER_SUBTLE,
    COLOR_ERROR,
    COLOR_SUCCESS,
    COLOR_WARNING,
    FONT_MONO,
    RADIUS_MD,
    RADIUS_PILL,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
)


@dataclass(frozen=True)
class NavItemSpec:
    index: int
    group: str
    label: str
    icon: ft.IconData
    selected_icon: ft.IconData


NAV_ITEMS: tuple[NavItemSpec, ...] = (
    NavItemSpec(0, "OPERATIONS", "Dashboard", ft.Icons.DASHBOARD_OUTLINED, ft.Icons.DASHBOARD_ROUNDED),
    NavItemSpec(1, "OPERATIONS", "Crawler Config", ft.Icons.TUNE_OUTLINED, ft.Icons.TUNE_ROUNDED),
    NavItemSpec(2, "OPERATIONS", "Live Monitor", ft.Icons.MONITOR_HEART_OUTLINED, ft.Icons.MONITOR_HEART_ROUNDED),
    NavItemSpec(3, "DATA & ML", "Listings Explorer", ft.Icons.TABLE_CHART_OUTLINED, ft.Icons.TABLE_CHART_ROUNDED),
    NavItemSpec(4, "DATA & ML", "Data Quality", ft.Icons.FACT_CHECK_OUTLINED, ft.Icons.FACT_CHECK_ROUNDED),
    NavItemSpec(5, "DATA & ML", "Dataset Export", ft.Icons.DOWNLOAD_OUTLINED, ft.Icons.DOWNLOAD_ROUNDED),
    NavItemSpec(6, "ACCOUNT", "Divar Account", ft.Icons.PERSON_OUTLINE_ROUNDED, ft.Icons.PERSON_ROUNDED),
)


class NavigationSidebar:
    """Collapsible desktop navigation rail with grouped sections and API health footer."""

    EXPANDED_WIDTH = 238
    COLLAPSED_WIDTH = 74

    def __init__(
        self,
        on_select: Callable[[int], None],
        on_retry_health: Callable[[], None] | None = None,
        on_toggle_collapse: Callable[[bool], None] | None = None,
        on_open_settings: Callable[[], None] | None = None,
        backend_host: str = "127.0.0.1:8000",
    ) -> None:
        self.on_select = on_select
        self.on_retry_health = on_retry_health
        self.on_toggle_collapse = on_toggle_collapse
        self.on_open_settings = on_open_settings
        self.backend_host = backend_host.replace("http://", "").replace("https://", "")

        self.active_index: int = 0
        self.collapsed: bool = False
        self.backend_online: bool | None = None
        self.worker_state: str = "idle"
        self.divar_authenticated: bool = False

        self._nav_host = ft.Column(spacing=4, expand=True)
        self._header_host = ft.Container()
        self._footer_host = ft.Container()

        self.root = ft.Container(
            width=self.EXPANDED_WIDTH,
            bgcolor=BG_SIDEBAR,
            border=ft.Border.only(right=ft.BorderSide(1, BORDER_SUBTLE)),
            padding=ft.Padding.symmetric(horizontal=12, vertical=16),
            animate=ft.Animation(180, ft.AnimationCurve.EASE_OUT),
            content=ft.Column(
                expand=True,
                spacing=14,
                controls=[
                    self._header_host,
                    ft.Divider(height=1, color=BORDER_SUBTLE),
                    self._nav_host,
                    self._footer_host,
                ],
            ),
        )
        self._rebuild()

    def set_active(self, idx: int) -> None:
        self.active_index = idx
        self._rebuild_nav_items()

    def set_collapsed(self, collapsed: bool) -> None:
        if self.collapsed == collapsed:
            return
        self.collapsed = collapsed
        self.root.width = self.COLLAPSED_WIDTH if collapsed else self.EXPANDED_WIDTH
        self.root.padding = ft.Padding.symmetric(
            horizontal=10 if collapsed else 12,
            vertical=16,
        )
        self._rebuild()

    def set_backend_status(self, online: bool | None) -> None:
        self.backend_online = online
        self._rebuild_footer()

    def set_worker_state(self, worker_state: str) -> None:
        self.worker_state = (worker_state or "idle").lower()
        self._rebuild_nav_items()
        self._rebuild_footer()

    def set_divar_auth_status(self, authenticated: bool) -> None:
        self.divar_authenticated = bool(authenticated)
        self._rebuild_nav_items()

    def set_backend_host(self, backend_url: str) -> None:
        self.backend_host = (backend_url or "").replace("http://", "").replace("https://", "").rstrip("/")
        self._rebuild_footer()

    def _handle_collapse_click(self, _e: ft.ControlEvent) -> None:
        new_val = not self.collapsed
        self.set_collapsed(new_val)
        if self.on_toggle_collapse is not None:
            self.on_toggle_collapse(new_val)

    def _rebuild(self) -> None:
        self._rebuild_header()
        self._rebuild_nav_items()
        self._rebuild_footer()

    def _rebuild_header(self) -> None:
        logo_mark = ft.Container(
            width=34,
            height=34,
            border_radius=ft.BorderRadius.all(RADIUS_MD),
            bgcolor=ACCENT_PRIMARY,
            alignment=ft.Alignment.CENTER,
            content=ft.Icon(ft.Icons.APARTMENT_ROUNDED, size=19, color=TEXT_PRIMARY),
        )

        toggle_btn = ft.IconButton(
            icon=ft.Icons.MENU_ROUNDED if self.collapsed else ft.Icons.MENU_OPEN_ROUNDED,
            icon_size=18,
            icon_color=TEXT_SECONDARY,
            tooltip="Expand sidebar" if self.collapsed else "Collapse sidebar",
            on_click=self._handle_collapse_click,
            style=ft.ButtonStyle(
                padding=ft.Padding.all(6),
                shape=ft.RoundedRectangleBorder(radius=RADIUS_MD),
                overlay_color=BG_HOVER,
            ),
        )

        if self.collapsed:
            self._header_host.content = ft.Column(
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=6,
                controls=[logo_mark, toggle_btn],
            )
        else:
            self._header_host.content = ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Row(
                        spacing=10,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            logo_mark,
                            ft.Column(
                                spacing=1,
                                controls=[
                                    ft.Text(
                                        "HomeScope",
                                        size=15,
                                        weight=ft.FontWeight.BOLD,
                                        color=TEXT_PRIMARY,
                                    ),
                                    ft.Text(
                                        "Tehran ML Studio",
                                        size=11,
                                        color=TEXT_MUTED,
                                    ),
                                ],
                            ),
                        ],
                    ),
                    toggle_btn,
                ],
            )

    def _build_nav_tile(self, spec: NavItemSpec) -> ft.Container:
        selected = spec.index == self.active_index
        is_live_active = spec.index == 2 and self.worker_state in {"running", "paused", "stopping"}
        is_account_connected = spec.index == 6 and self.divar_authenticated

        icon_color = ACCENT_PRIMARY_LIGHT if selected else TEXT_SECONDARY
        icon_name = spec.selected_icon if selected else spec.icon

        live_dot = (
            ft.Container(
                width=7,
                height=7,
                border_radius=ft.BorderRadius.all(RADIUS_PILL),
                bgcolor=ACCENT_CYAN if self.worker_state == "running" else COLOR_WARNING,
            )
            if is_live_active
            else (
                ft.Container(
                    width=7,
                    height=7,
                    border_radius=ft.BorderRadius.all(RADIUS_PILL),
                    bgcolor=COLOR_SUCCESS,
                )
                if is_account_connected
                else None
            )
        )

        if self.collapsed:
            row_controls: list[ft.Control] = [ft.Icon(icon_name, size=20, color=icon_color)]
            tile_content: ft.Control = ft.Stack(
                alignment=ft.Alignment.CENTER,
                controls=[
                    ft.Icon(icon_name, size=20, color=icon_color),
                    *(
                        [
                            ft.Container(
                                right=4,
                                top=4,
                                content=live_dot,
                            )
                        ]
                        if live_dot is not None
                        else []
                    ),
                ],
            )
        else:
            row_controls = [
                ft.Container(
                    width=3,
                    height=18,
                    border_radius=ft.BorderRadius.all(RADIUS_PILL),
                    bgcolor=ACCENT_PRIMARY if selected else "transparent",
                ),
                ft.Icon(icon_name, size=18, color=icon_color),
                ft.Text(
                    spec.label,
                    size=13,
                    weight=ft.FontWeight.W_600 if selected else ft.FontWeight.W_500,
                    color=TEXT_PRIMARY if selected else TEXT_SECONDARY,
                    expand=True,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            ]
            if live_dot is not None:
                row_controls.append(live_dot)
            tile_content = ft.Row(
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=row_controls,
            )

        bg = ft.Colors.with_opacity(0.14, ACCENT_PRIMARY) if selected else "transparent"
        border_col = ft.Colors.with_opacity(0.32, ACCENT_PRIMARY) if selected else "transparent"

        tile = ft.Container(
            content=tile_content,
            bgcolor=bg,
            border=ft.Border.all(1, border_col),
            border_radius=ft.BorderRadius.all(RADIUS_MD),
            padding=ft.Padding.symmetric(
                horizontal=10 if self.collapsed else 8,
                vertical=10,
            ),
            height=42,
            alignment=ft.Alignment.CENTER if self.collapsed else None,
            tooltip=spec.label if self.collapsed else None,
            ink=True,
            on_click=lambda _e, target=spec.index: self.on_select(target),
        )

        def _on_hover(e: ft.HoverEvent, target_idx: int = spec.index, ctrl: ft.Container = tile) -> None:
            if target_idx == self.active_index:
                return
            hovered = str(e.data).lower() == "true"
            ctrl.bgcolor = BG_HOVER if hovered else "transparent"
            if self.root.page is not None:
                ctrl.update()

        tile.on_hover = _on_hover
        return tile

    def _rebuild_nav_items(self) -> None:
        controls: list[ft.Control] = []
        current_group = ""
        for item in NAV_ITEMS:
            if item.group != current_group:
                if current_group:
                    controls.append(ft.Container(height=8))
                current_group = item.group
                if not self.collapsed:
                    controls.append(
                        ft.Container(
                            padding=ft.Padding.only(left=10, bottom=4, top=2),
                            content=ft.Text(
                                current_group,
                                size=10,
                                weight=ft.FontWeight.W_600,
                                color=TEXT_MUTED,
                            ),
                        )
                    )
                else:
                    controls.append(ft.Divider(height=1, color=BORDER_SUBTLE))
            controls.append(self._build_nav_tile(item))

        self._nav_host.controls = controls

    def _rebuild_footer(self) -> None:
        if self.backend_online is True:
            dot_color = COLOR_SUCCESS
            status_text = "API Online"
        elif self.backend_online is False:
            dot_color = COLOR_ERROR
            status_text = "API Offline"
        else:
            dot_color = COLOR_WARNING
            status_text = "Checking..."

        dot = ft.Container(
            width=8,
            height=8,
            border_radius=ft.BorderRadius.all(RADIUS_PILL),
            bgcolor=dot_color,
        )

        if self.collapsed:
            self._footer_host.content = ft.Container(
                bgcolor=BG_INPUT,
                border=ft.Border.all(1, BORDER_SUBTLE),
                border_radius=ft.BorderRadius.all(RADIUS_MD),
                padding=ft.Padding.symmetric(vertical=10),
                alignment=ft.Alignment.CENTER,
                tooltip=f"{status_text} ({self.backend_host}) — Click to refresh",
                ink=True,
                on_click=(lambda _e: self.on_retry_health()) if self.on_retry_health else None,
                content=dot,
            )
            return

        retry_btn = ft.IconButton(
            icon=ft.Icons.REFRESH_ROUNDED,
            icon_size=15,
            icon_color=TEXT_SECONDARY,
            tooltip="Check API connection",
            on_click=(lambda _e: self.on_retry_health()) if self.on_retry_health else None,
            style=ft.ButtonStyle(
                padding=ft.Padding.all(4),
                shape=ft.RoundedRectangleBorder(radius=6),
            ),
        )
        settings_btn = ft.IconButton(
            icon=ft.Icons.SETTINGS_OUTLINED,
            icon_size=15,
            icon_color=TEXT_SECONDARY,
            tooltip="Server connection settings",
            on_click=(lambda _e: self.on_open_settings()) if self.on_open_settings else None,
            style=ft.ButtonStyle(
                padding=ft.Padding.all(4),
                shape=ft.RoundedRectangleBorder(radius=6),
            ),
        )

        footer_actions: list[ft.Control] = [retry_btn]
        if self.on_open_settings is not None:
            footer_actions.insert(0, settings_btn)

        self._footer_host.content = ft.Container(
            bgcolor=BG_INPUT,
            border=ft.Border.all(1, BORDER_SUBTLE),
            border_radius=ft.BorderRadius.all(RADIUS_MD),
            padding=ft.Padding.symmetric(horizontal=10, vertical=9),
            content=ft.Column(
                spacing=4,
                controls=[
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Row(
                                spacing=7,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                controls=[
                                    dot,
                                    ft.Text(
                                        status_text,
                                        size=12,
                                        weight=ft.FontWeight.W_600,
                                        color=TEXT_PRIMARY if self.backend_online is not False else COLOR_ERROR,
                                    ),
                                ],
                            ),
                            ft.Row(spacing=2, tight=True, controls=footer_actions),
                        ],
                    ),
                    ft.Text(
                        f"{self.backend_host} · {self.worker_state.upper()}",
                        size=10,
                        color=TEXT_MUTED,
                        font_family=FONT_MONO,
                        max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                ],
            ),
        )
