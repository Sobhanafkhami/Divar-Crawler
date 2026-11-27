"""Consistent design system colors, spacing, and formatting helpers for Flet UI."""

from __future__ import annotations

import flet as ft

BG_PRIMARY = "#0B1120"
BG_SURFACE = "#111827"
BG_ELEVATED = "#1E293B"
BORDER_SUBTLE = "#293548"

TEXT_PRIMARY = "#F8FAFC"
TEXT_SECONDARY = "#94A3B8"
TEXT_MUTED = "#64748B"

ACCENT_PRIMARY = "#6366F1"  # Indigo
ACCENT_CYAN = "#06B6D4"     # Cyan
COLOR_SUCCESS = "#10B981"   # Emerald
COLOR_WARNING = "#F59E0B"   # Amber
COLOR_ERROR = "#EF4444"     # Rose
COLOR_INFO = "#38BDF8"      # Sky

CHART_PALETTE = [
    "#6366F1",
    "#06B6D4",
    "#10B981",
    "#F59E0B",
    "#EC4899",
    "#8B5CF6",
    "#14B8A6",
]


def card_container(content: ft.Control, padding: int = 16, expand: bool | int = False) -> ft.Container:
    """Build a standardized elevated card container."""
    return ft.Container(
        content=content,
        bgcolor=BG_SURFACE,
        border=ft.Border.all(1, BORDER_SUBTLE),
        border_radius=ft.BorderRadius.all(12),
        padding=ft.Padding.all(padding),
        expand=expand,
    )


def format_toman(amount: int | float | None) -> str:
    """Format Toman amounts cleanly in human-readable form."""
    if amount is None:
        return "—"
    val = int(round(amount))
    if val >= 1_000_000_000:
        return f"{val / 1_000_000_000:,.2f}B Toman"
    if val >= 1_000_000:
        return f"{val / 1_000_000:,.1f}M Toman"
    return f"{val:,} Toman"


def format_int(val: int | None) -> str:
    return f"{val:,}" if val is not None else "—"


def show_toast(page: ft.Page | None, message: str, is_error: bool = False) -> None:
    """Display a non-blocking snackbar notification safely."""
    if page is None:
        return
    snack = ft.SnackBar(
        content=ft.Text(message, color=TEXT_PRIMARY),
        bgcolor=COLOR_ERROR if is_error else BG_ELEVATED,
    )
    page.show_dialog(snack)
