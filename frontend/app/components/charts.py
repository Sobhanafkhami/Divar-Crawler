"""Chart components backed by flet_charts for Dashboard visualizations."""

from __future__ import annotations

import flet as ft
import flet_charts as fc

from frontend.app.components.ui_kit import build_empty_state, build_section_card
from frontend.app.theme.tokens import (
    ACCENT_CYAN,
    ACCENT_PRIMARY,
    BG_ELEVATED,
    BG_SURFACE,
    BORDER_DEFAULT,
    BORDER_SUBTLE,
    CHART_PALETTE,
    COLOR_ERROR,
    COLOR_SUCCESS,
    COLOR_WARNING,
    RADIUS_MD,
    RADIUS_SM,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    format_int,
)


def _empty_chart(
    title: str,
    note: str = "Start a collection job to populate analytics.",
    subtitle: str | None = None,
    col: dict | int | None = None,
) -> ft.Container:
    return build_section_card(
        title=title,
        subtitle=subtitle,
        col=col,
        expand=True if col is None else None,
        content=build_empty_state(
            title="No data yet",
            description=note,
            icon=ft.Icons.BAR_CHART_ROUNDED,
            height=220,
        ),
    )


def build_bar_chart_card(
    title: str,
    labels: list[str],
    values: list[int],
    bar_color: str = ACCENT_PRIMARY,
    *,
    subtitle: str | None = None,
    tooltip_extras: list[str] | None = None,
    col: dict | int | None = None,
) -> ft.Container:
    """Render a vertical bar chart for price histograms or district distributions."""
    if not labels or not values or all(v == 0 for v in values):
        return _empty_chart(title, subtitle=subtitle, col=col)

    max_y = max(values) * 1.22
    groups: list[fc.BarChartGroup] = []
    for idx, val in enumerate(values):
        extra = f"\n{tooltip_extras[idx]}" if tooltip_extras and idx < len(tooltip_extras) and tooltip_extras[idx] else ""
        groups.append(
            fc.BarChartGroup(
                x=idx,
                rods=[
                    fc.BarChartRod(
                        from_y=0,
                        to_y=val,
                        width=20,
                        color=bar_color,
                        bg_from_y=0,
                        bg_to_y=max_y,
                        bgcolor=ft.Colors.with_opacity(0.06, TEXT_SECONDARY),
                        border_radius=ft.BorderRadius.only(top_left=6, top_right=6),
                        tooltip=fc.BarChartRodTooltip(
                            text=f"{labels[idx]}\n{val:,} listings{extra}",
                            text_style=ft.TextStyle(
                                color=TEXT_PRIMARY,
                                size=11,
                                weight=ft.FontWeight.W_500,
                            ),
                        ),
                    )
                ],
            )
        )

    axis_labels = [
        fc.ChartAxisLabel(
            value=idx,
            label=ft.Container(
                padding=ft.Padding.only(top=6),
                content=ft.Text(
                    lbl[:10] + ("…" if len(lbl) > 10 else ""),
                    size=10,
                    color=TEXT_SECONDARY,
                    tooltip=lbl,
                ),
            ),
        )
        for idx, lbl in enumerate(labels)
    ]

    chart = fc.BarChart(
        groups=groups,
        max_y=max_y,
        interactive=True,
        tooltip=fc.BarChartTooltip(
            bgcolor=BG_ELEVATED,
            border_radius=ft.BorderRadius.all(RADIUS_MD),
            border_side=ft.BorderSide(1, BORDER_DEFAULT),
            fit_inside_horizontally=True,
            fit_inside_vertically=True,
        ),
        horizontal_grid_lines=fc.ChartGridLines(
            color=BORDER_SUBTLE,
            width=1,
            dash_pattern=[4, 4],
        ),
        border=ft.Border.only(bottom=ft.BorderSide(1, BORDER_DEFAULT)),
        top_axis=fc.ChartAxis(show_labels=False),
        right_axis=fc.ChartAxis(show_labels=False),
        bottom_axis=fc.ChartAxis(labels=axis_labels, label_size=30),
        left_axis=fc.ChartAxis(label_size=38),
        expand=True,
    )

    return build_section_card(
        title=title,
        subtitle=subtitle,
        col=col,
        expand=True if col is None else None,
        content=ft.Container(content=chart, height=224, padding=ft.Padding.only(top=6, right=8)),
    )


def build_line_chart_card(
    title: str,
    points_data: list[dict],
    *,
    subtitle: str | None = None,
    col: dict | int | None = None,
) -> ft.Container:
    """Render a smooth area-line chart for listings collected over time."""
    if not points_data:
        return _empty_chart(title, subtitle=subtitle, col=col)

    pts = [
        fc.LineChartDataPoint(
            x=idx,
            y=int(item["count"]),
            tooltip=fc.LineChartDataPointTooltip(
                text=f"{item['date']}\n{int(item['count']):,} listings",
                text_style=ft.TextStyle(
                    color=TEXT_PRIMARY,
                    size=11,
                    weight=ft.FontWeight.W_500,
                ),
            ),
        )
        for idx, item in enumerate(points_data)
    ]
    max_val = max(int(item["count"]) for item in points_data)
    max_y = max(4.0, max_val * 1.25)

    x_labels = [
        fc.ChartAxisLabel(
            value=idx,
            label=ft.Container(
                padding=ft.Padding.only(top=6),
                content=ft.Text(str(item["date"])[-5:], size=10, color=TEXT_SECONDARY),
            ),
        )
        for idx, item in enumerate(points_data)
    ]

    chart = fc.LineChart(
        data_series=[
            fc.LineChartData(
                points=pts,
                stroke_width=2.5,
                curved=len(pts) > 2,
                prevent_curve_over_shooting=True,
                rounded_stroke_cap=True,
                color=ACCENT_CYAN,
                below_line_gradient=ft.LinearGradient(
                    begin=ft.Alignment.TOP_CENTER,
                    end=ft.Alignment.BOTTOM_CENTER,
                    colors=[
                        ft.Colors.with_opacity(0.22, ACCENT_CYAN),
                        ft.Colors.with_opacity(0.0, ACCENT_CYAN),
                    ],
                ),
                point=fc.ChartCirclePoint(
                    color=ACCENT_CYAN,
                    radius=4,
                    stroke_color=BG_SURFACE,
                    stroke_width=2,
                ),
            )
        ],
        tooltip=fc.LineChartTooltip(
            bgcolor=BG_ELEVATED,
            border_radius=ft.BorderRadius.all(RADIUS_MD),
            border_side=ft.BorderSide(1, BORDER_DEFAULT),
            fit_inside_horizontally=True,
            fit_inside_vertically=True,
        ),
        horizontal_grid_lines=fc.ChartGridLines(
            color=BORDER_SUBTLE,
            width=1,
            dash_pattern=[4, 4],
        ),
        min_y=0,
        max_y=max_y,
        min_x=0,
        max_x=max(1, len(pts) - 1),
        border=ft.Border.only(bottom=ft.BorderSide(1, BORDER_DEFAULT)),
        top_axis=fc.ChartAxis(show_labels=False),
        right_axis=fc.ChartAxis(show_labels=False),
        bottom_axis=fc.ChartAxis(labels=x_labels, label_size=28),
        left_axis=fc.ChartAxis(label_size=38),
        expand=True,
    )

    return build_section_card(
        title=title,
        subtitle=subtitle,
        col=col,
        expand=True if col is None else None,
        content=ft.Container(content=chart, height=224, padding=ft.Padding.only(top=6, right=12)),
    )


def build_quality_pie_card(
    title: str,
    distribution: list[dict],
    *,
    subtitle: str | None = None,
    col: dict | int | None = None,
) -> ft.Container:
    """Render a refined donut chart with center total metric and detailed legend."""
    total = sum(int(item["count"]) for item in distribution)
    if total == 0:
        return _empty_chart(title, subtitle=subtitle, col=col)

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
        pct = round((cnt / total) * 100) if total else 0
        if cnt > 0:
            sections.append(
                fc.PieChartSection(
                    value=cnt,
                    title=f"{pct}%" if pct >= 6 else "",
                    radius=30,
                    color=color,
                    title_style=ft.TextStyle(
                        size=11,
                        color=TEXT_PRIMARY,
                        weight=ft.FontWeight.BOLD,
                    ),
                )
            )
        legend_rows.append(
            ft.Container(
                padding=ft.Padding.symmetric(horizontal=10, vertical=8),
                border_radius=ft.BorderRadius.all(RADIUS_MD),
                bgcolor=BG_ELEVATED,
                border=ft.Border.all(1, BORDER_SUBTLE),
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    spacing=12,
                    controls=[
                        ft.Row(
                            spacing=8,
                            controls=[
                                ft.Container(
                                    width=10,
                                    height=10,
                                    bgcolor=color,
                                    border_radius=ft.BorderRadius.all(RADIUS_SM),
                                ),
                                ft.Text(cat, size=12, color=TEXT_PRIMARY, weight=ft.FontWeight.W_500),
                            ],
                        ),
                        ft.Row(
                            spacing=6,
                            controls=[
                                ft.Text(format_int(cnt), size=12, color=TEXT_PRIMARY, weight=ft.FontWeight.W_600),
                                ft.Text(f"({pct}%)", size=11, color=TEXT_MUTED),
                            ],
                        ),
                    ],
                ),
            )
        )

    pie = fc.PieChart(
        sections=sections,
        center_space_radius=44,
        sections_space=3,
    )

    donut_stack = ft.Container(
        width=180,
        height=180,
        content=ft.Stack(
            controls=[
                pie,
                ft.Container(
                    alignment=ft.Alignment.CENTER,
                    content=ft.Column(
                        alignment=ft.MainAxisAlignment.CENTER,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=1,
                        controls=[
                            ft.Text(format_int(total), size=20, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                            ft.Text("records", size=11, color=TEXT_MUTED),
                        ],
                    ),
                ),
            ],
        ),
    )

    return build_section_card(
        title=title,
        subtitle=subtitle,
        col=col,
        expand=True if col is None else None,
        content=ft.Container(
            height=224,
            alignment=ft.Alignment.CENTER,
            content=ft.Row(
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=20,
                controls=[
                    donut_stack,
                    ft.Column(
                        spacing=8,
                        alignment=ft.MainAxisAlignment.CENTER,
                        expand=True,
                        controls=legend_rows,
                    ),
                ],
            ),
        ),
    )
