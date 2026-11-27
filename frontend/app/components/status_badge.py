"""Semantic status badge pill component."""

from __future__ import annotations

import flet as ft

from frontend.app.theme.tokens import (
    ACCENT_CYAN,
    COLOR_ERROR,
    COLOR_INFO,
    COLOR_SUCCESS,
    COLOR_WARNING,
    TEXT_MUTED,
    TEXT_PRIMARY,
)

STATUS_COLORS: dict[str, str] = {
    "running": ACCENT_CYAN,
    "completed": COLOR_SUCCESS,
    "valid": COLOR_SUCCESS,
    "paused": COLOR_WARNING,
    "stopped": COLOR_WARNING,
    "stopping": COLOR_WARNING,
    "stopped_restricted": COLOR_ERROR,
    "failed": COLOR_ERROR,
    "rejected": COLOR_ERROR,
    "idle": TEXT_MUTED,
    "pending": COLOR_INFO,
}


def build_status_badge(status: str) -> ft.Container:
    """Create a colored status chip."""
    key = (status or "idle").lower()
    color = STATUS_COLORS.get(key, TEXT_MUTED)
    return ft.Container(
        content=ft.Text(
            key.upper().replace("_", " "),
            size=11,
            weight=ft.FontWeight.BOLD,
            color=TEXT_PRIMARY,
        ),
        bgcolor=color,
        border_radius=ft.BorderRadius.all(14),
        padding=ft.Padding.symmetric(horizontal=10, vertical=4),
    )
