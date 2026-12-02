"""Semantic status badge and quality flag pill components."""

from __future__ import annotations

import flet as ft

from frontend.app.theme.tokens import (
    ACCENT_CYAN,
    COLOR_ERROR,
    COLOR_INFO,
    COLOR_SUCCESS,
    COLOR_WARNING,
    FONT_MONO,
    RADIUS_PILL,
    RADIUS_SM,
    TEXT_MUTED,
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

_WARNING_FLAGS = {
    "incomplete_location",
    "incomplete_characteristics",
    "ambiguous_currency",
    "price_per_sqm_mismatch",
}

_ERROR_FLAGS = {
    "missing_price",
    "invalid_price",
    "invalid_area",
    "duplicate_listing",
    "suspicious_price",
}


def build_status_badge(status: str) -> ft.Container:
    """Create a high-contrast tinted status pill with leading dot indicator."""
    key = (status or "idle").lower()
    color = STATUS_COLORS.get(key, TEXT_MUTED)
    label = key.replace("_", " ").upper()

    return ft.Container(
        content=ft.Row(
            spacing=6,
            tight=True,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Container(
                    width=6,
                    height=6,
                    bgcolor=color,
                    border_radius=ft.BorderRadius.all(RADIUS_PILL),
                ),
                ft.Text(
                    label,
                    size=11,
                    weight=ft.FontWeight.W_600,
                    color=color,
                ),
            ],
        ),
        bgcolor=ft.Colors.with_opacity(0.13, color),
        border=ft.Border.all(1, ft.Colors.with_opacity(0.32, color)),
        border_radius=ft.BorderRadius.all(RADIUS_PILL),
        padding=ft.Padding.symmetric(horizontal=10, vertical=4),
    )


def build_flag_pill(flag: str) -> ft.Container:
    """Create a semantic tinted pill for a listing quality flag."""
    key = (flag or "").strip().lower()
    if key in _WARNING_FLAGS or "incomplete" in key or "ambiguous" in key:
        color = COLOR_WARNING
    elif key in _ERROR_FLAGS or "invalid" in key or "missing" in key or "duplicate" in key:
        color = COLOR_ERROR
    else:
        color = COLOR_INFO

    return ft.Container(
        bgcolor=ft.Colors.with_opacity(0.12, color),
        border=ft.Border.all(1, ft.Colors.with_opacity(0.30, color)),
        border_radius=ft.BorderRadius.all(RADIUS_SM),
        padding=ft.Padding.symmetric(horizontal=8, vertical=3),
        content=ft.Text(
            flag,
            size=11,
            color=color,
            font_family=FONT_MONO,
            weight=ft.FontWeight.W_500,
        ),
    )
