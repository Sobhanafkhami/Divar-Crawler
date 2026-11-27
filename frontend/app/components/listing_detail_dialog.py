"""Modal dialog for inspecting an individual listing, raw values, and snapshot history."""

from __future__ import annotations

from typing import Any

import flet as ft

from frontend.app.theme.tokens import (
    BG_ELEVATED,
    BG_SURFACE,
    COLOR_ERROR,
    COLOR_SUCCESS,
    COLOR_WARNING,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    format_toman,
)


def open_listing_detail_dialog(page: ft.Page, detail_payload: dict[str, Any]) -> None:
    """Show an AlertDialog with normalized vs raw fields, flags, and snapshots."""
    listing = detail_payload.get("listing", {})
    snapshots = detail_payload.get("snapshots", [])

    flags = listing.get("quality_flags") or []
    flag_chips = [
        ft.Container(
            content=ft.Text(flag, size=11, color=TEXT_PRIMARY),
            bgcolor=COLOR_WARNING if "incomplete" in flag else COLOR_ERROR,
            border_radius=ft.BorderRadius.all(10),
            padding=ft.Padding.symmetric(horizontal=8, vertical=3),
        )
        for flag in flags
    ]

    lid = str(listing.get("listing_id") or "")
    source_url = str(listing.get("source_url") or (f"https://divar.ir/v/{lid}" if lid else ""))

    info_rows = [
        ("Listing ID", lid),
        ("Listing URL", source_url or "—"),
        ("Title", listing.get("title")),
        ("District / Neighborhood", f"{listing.get('district') or '—'} / {listing.get('neighborhood') or '—'}"),
        ("Raw Neighborhood", listing.get("neighborhood_raw")),
        ("Price (Normalized)", format_toman(listing.get("price_amount"))),
        ("Price (Raw)", listing.get("price_raw")),
        ("Currency / Unit", f"{listing.get('price_currency') or '—'} -> {listing.get('price_unit') or '—'}"),
        ("Price / sqm", format_toman(listing.get("price_per_sqm"))),
        ("Area (sqm)", f"{listing.get('area_sqm') or '—'} (raw: {listing.get('area_raw') or '—'})"),
        ("Bedrooms / Year", f"{listing.get('bedrooms') if listing.get('bedrooms') is not None else '—'} / {listing.get('construction_year') or '—'}"),
        ("Floor / Total", f"{listing.get('floor_number') if listing.get('floor_number') is not None else '—'} / {listing.get('total_floors') or '—'}"),
        ("Amenities", f"Elevator={listing.get('elevator')} | Parking={listing.get('parking')} | Storage={listing.get('storage')} | Balcony={listing.get('balcony')}"),
        ("Geo Precision", f"{listing.get('geo_precision') or '—'} ({listing.get('latitude')}, {listing.get('longitude')})"),
        ("Published At", listing.get("published_at") or listing.get("published_at_raw")),
        ("Collected / Last Seen", f"{listing.get('collected_at')} / {listing.get('last_seen_at')}"),
        ("Quality Score / Valid", f"{listing.get('quality_score')} | is_valid={listing.get('is_valid')}"),
    ]

    spec_controls = [
        ft.Row(
            controls=[
                ft.Container(width=180, content=ft.Text(k, size=12, color=TEXT_SECONDARY, weight=ft.FontWeight.W_600)),
                ft.Text(str(v if v is not None else "—"), size=12, color=TEXT_PRIMARY, selectable=True, expand=True),
            ]
        )
        for k, v in info_rows
    ]

    snap_controls: list[ft.Control] = []
    for snap in snapshots[:15]:
        delta = snap.get("price_delta")
        delta_str = f" (delta: {delta:+,} Toman)" if delta is not None else ""
        changed = ", ".join(snap.get("changed_fields") or [])
        snap_controls.append(
            ft.Container(
                bgcolor=BG_ELEVATED,
                border_radius=ft.BorderRadius.all(8),
                padding=ft.Padding.all(8),
                content=ft.Column(
                    spacing=2,
                    controls=[
                        ft.Text(
                            f"Observed: {snap.get('observed_at')} | Price: {format_toman(snap.get('price_amount'))}{delta_str}",
                            size=12,
                            color=TEXT_PRIMARY,
                        ),
                        ft.Text(
                            f"Changed fields: {changed or 'initial observation'}",
                            size=11,
                            color=COLOR_WARNING if changed else COLOR_SUCCESS,
                        ),
                    ],
                ),
            )
        )

    dialog = ft.AlertDialog(
        modal=True,
        bgcolor=BG_SURFACE,
        title=ft.Text(
            f"Listing Inspection: {listing.get('listing_id', '')}",
            color=TEXT_PRIMARY,
            size=16,
            weight=ft.FontWeight.BOLD,
        ),
        content=ft.Container(
            width=760,
            height=520,
            content=ft.Column(
                scroll=ft.ScrollMode.AUTO,
                spacing=10,
                controls=[
                    ft.Row(wrap=True, spacing=6, controls=flag_chips)
                    if flag_chips
                    else ft.Text("No quality flags (clean record)", size=12, color=COLOR_SUCCESS),
                    ft.Divider(),
                    *spec_controls,
                    ft.Divider(),
                    ft.Text("Description (PII-Sanitized)", size=13, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                    ft.Text(listing.get("description") or "—", size=12, color=TEXT_SECONDARY, selectable=True),
                    ft.Divider(),
                    ft.Text(f"Historical Snapshots ({len(snapshots)})", size=13, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                    *(snap_controls or [ft.Text("No snapshots recorded.", size=12, color=TEXT_SECONDARY)]),
                ],
            ),
        ),
        actions=[
            ft.FilledButton(
                content="Open Ad on Divar",
                icon=ft.Icons.OPEN_IN_NEW,
                url=source_url or None,
                disabled=not bool(source_url),
            ),
            ft.TextButton(
                content="Close",
                on_click=lambda _e: page.pop_dialog(),
            ),
        ],
    )
    page.show_dialog(dialog)
