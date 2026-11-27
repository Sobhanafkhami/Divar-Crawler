"""Chart components backed by flet_charts for Dashboard visualizations."""

from __future__ import annotations

import flet as ft
import flet_charts as fc

from frontend.app.theme.tokens import (
    ACCENT_CYAN,
    ACCENT_PRIMARY,
    BORDER_SUBTLE,
    CHART_PALETTE,
    COLOR_ERROR,
    COLOR_SUCCESS,
    COLOR_WARNING,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    card_container,
)


def _empty_chart(title: str, note: str = "No collected data yet") -> ft.Container:
    return card_container(
        ft.Column(
            spacing=8,
            controls=[
                ft.Text(title, size=14, weight=ft.FontWeight.W_600, color=TEXT_PRIMARY),
                ft.Container(
                    height=200,
                    alignment=ft.Alignment(0, 0),
                    content=ft.Text(note, color=TEXT_MUTED, size=13),
                ),
            ],
        ),
        expand=True,
    )


def build_bar_chart_card(
    title: str,
    labels: list[str],
    values: list[int],
    bar_color: str = ACCENT_PRIMARY,
) -> ft.Container:
    """Render a vertical bar chart for histograms or district distributions."""
    if not labels or not values or all(v == 0 for v in values):
        return _empty_chart(title)

    max_y = max(values) * 1.2
    groups = [
        fc.BarChartGroup(
            x=idx,
            rods=[
                fc.BarChartRod(
                    from_y=0,
                    to_y=val,
                    width=22,
                    color=bar_color,
                    border_radius=ft.BorderRadius.only(top_left=6, top_right=6),
                    tooltip=f"{labels[idx]}: {val}",
                )
            ],
        )
        for idx, val in enumerate(values)
    ]
    axis_labels = [
        fc.ChartAxisLabel(
            value=idx,
            label=ft.Text(lbl[:11], size=10, color=TEXT_SECONDARY),
        )
        for idx, lbl in enumerate(labels)
    ]

    chart = fc.BarChart(
        groups=groups,
        max_y=max_y,
        interactive=True,
        border=ft.Border.all(1, BORDER_SUBTLE),
        bottom_axis=fc.ChartAxis(labels=axis_labels, label_size=28),
        left_axis=fc.ChartAxis(label_size=36),
        expand=True,
    )
    return card_container(
        ft.Column(
            spacing=10,
            controls=[
                ft.Text(title, size=14, weight=ft.FontWeight.W_600, color=TEXT_PRIMARY),
                ft.Container(content=chart, height=220),
            ],
        ),
        expand=True,
    )


def build_line_chart_card(title: str, points_data: list[dict]) -> ft.Container:
    """Render a line chart for listings collected over time."""
    if not points_data:
        return _empty_chart(title)

    pts = [
        fc.LineChartDataPoint(
            x=idx,
            y=int(item["count"]),
            tooltip=f"{item['date']}: {item['count']}",
        )
        for idx, item in enumerate(points_data)
    ]
    max_y = max(int(item["count"]) for item in points_data) * 1.25
    x_labels = [
        fc.ChartAxisLabel(
            value=idx,
            label=ft.Text(str(item["date"])[-5:], size=10, color=TEXT_SECONDARY),
        )
        for idx, item in enumerate(points_data)
    ]
    chart = fc.LineChart(
        data_series=[
            fc.LineChartData(
                points=pts,
                stroke_width=3,
                curved=True,
                color=ACCENT_CYAN,
                point=True,
            )
        ],
        min_y=0,
        max_y=max(2, max_y),
        min_x=0,
        max_x=max(1, len(pts) - 1),
        border=ft.Border.all(1, BORDER_SUBTLE),
        bottom_axis=fc.ChartAxis(labels=x_labels, label_size=26),
        left_axis=fc.ChartAxis(label_size=36),
        expand=True,
    )
    return card_container(
        ft.Column(
            spacing=10,
            controls=[
                ft.Text(title, size=14, weight=ft.FontWeight.W_600, color=TEXT_PRIMARY),
                ft.Container(content=chart, height=220),
            ],
        ),
        expand=True,
    )


def build_quality_pie_card(title: str, distribution: list[dict]) -> ft.Container:
    """Render a pie chart + legend for data quality breakdown."""
    total = sum(int(item["count"]) for item in distribution)
    if total == 0:
        return _empty_chart(title)

    color_map = {
        "Valid (Clean)": COLOR_SUCCESS,
        "Valid (Warnings)": COLOR_WARNING,
        "Rejected / Flagged": COLOR_ERROR,
    }
    sections: list[fc.PieChartSection] = []
    legend_rows: list[ft.Control] = []

    for idx, item in enumerate(distribution):
        cnt = int(item["count"])
        cat = str(item["category"])
        color = color_map.get(cat, CHART_PALETTE[idx % len(CHART_PALETTE)])
        if cnt > 0:
            pct = round((cnt / total) * 100)
            sections.append(
                fc.PieChartSection(
                    value=cnt,
                    title=f"{pct}%",
                    radius=64,
                    color=color,
                    title_style=ft.TextStyle(
                        size=12, color=TEXT_PRIMARY, weight=ft.FontWeight.BOLD
                    ),
                )
            )
        legend_rows.append(
            ft.Row(
                spacing=8,
                controls=[
                    ft.Container(
                        width=10,
                        height=10,
                        bgcolor=color,
                        border_radius=ft.BorderRadius.all(3),
                    ),
                    ft.Text(f"{cat}: {cnt}", size=12, color=TEXT_SECONDARY),
                ],
            )
        )

    pie = fc.PieChart(sections=sections, center_space_radius=28, sections_space=2)
    return card_container(
        ft.Column(
            spacing=10,
            controls=[
                ft.Text(title, size=14, weight=ft.FontWeight.W_600, color=TEXT_PRIMARY),
                ft.Row(
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Container(content=pie, height=200, width=220),
                        ft.Column(spacing=8, controls=legend_rows),
                    ],
                ),
            ],
        ),
        expand=True,
    )
