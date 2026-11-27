"""KPI metric card component."""

from __future__ import annotations

import flet as ft

from frontend.app.theme.tokens import (
    ACCENT_PRIMARY,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    card_container,
)


def build_kpi_card(
    title: str,
    value: str,
    subtitle: str = "",
    icon: ft.IconData = ft.Icons.ANALYTICS,
    accent: str = ACCENT_PRIMARY,
) -> ft.Container:
    """Create a sleek metric KPI card."""
    return card_container(
        ft.Column(
            spacing=6,
            controls=[
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Text(title, size=12, color=TEXT_SECONDARY, weight=ft.FontWeight.W_500),
                        ft.Icon(icon, size=18, color=accent),
                    ],
                ),
                ft.Text(value, size=22, color=TEXT_PRIMARY, weight=ft.FontWeight.BOLD),
                ft.Text(subtitle, size=11, color=TEXT_SECONDARY) if subtitle else ft.Container(),
            ],
        ),
        padding=14,
        expand=True,
    )
