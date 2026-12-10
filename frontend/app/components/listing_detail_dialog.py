"""Modal dialog for inspecting an individual listing, raw values, and snapshot history."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from frontend.app.components.status_badge import build_flag_pill, build_status_badge
from frontend.app.components.ui_kit import (
    build_tag_chip,
    primary_button,
    secondary_button,
    set_button_loading,
)
from frontend.app.services.api_client import ApiClient, ApiClientError
from frontend.app.theme.tokens import (
    ACCENT_CYAN,
    BG_ELEVATED,
    BG_INPUT,
    BG_SURFACE,
    BORDER_SUBTLE,
    COLOR_ERROR,
    COLOR_INFO,
    COLOR_SUCCESS,
    COLOR_WARNING,
    FONT_MONO,
    RADIUS_LG,
    RADIUS_MD,
    RADIUS_XL,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    format_timestamp,
    format_toman,
    show_toast,
)


def _metric_tile(label: str, value: str, accent: str = TEXT_PRIMARY) -> ft.Container:
    return ft.Container(
        expand=True,
        bgcolor=BG_ELEVATED,
        border=ft.Border.all(1, BORDER_SUBTLE),
        border_radius=ft.BorderRadius.all(RADIUS_MD),
        padding=ft.Padding.symmetric(horizontal=12, vertical=10),
        content=ft.Column(
            spacing=3,
            controls=[
                ft.Text(label, size=11, color=TEXT_MUTED, weight=ft.FontWeight.W_500),
                ft.Text(
                    value,
                    size=13,
                    color=accent,
                    weight=ft.FontWeight.BOLD,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            ],
        ),
    )


def _amenity_pill(label: str, icon: ft.IconData, val: bool | None) -> ft.Container:
    if val is True:
        color = COLOR_SUCCESS
        status = "Yes"
    elif val is False:
        color = TEXT_MUTED
        status = "No"
    else:
        color = TEXT_MUTED
        status = "—"

    return ft.Container(
        bgcolor=ft.Colors.with_opacity(0.10, color) if val is True else BG_INPUT,
        border=ft.Border.all(
            1,
            ft.Colors.with_opacity(0.30, color) if val is True else BORDER_SUBTLE,
        ),
        border_radius=ft.BorderRadius.all(RADIUS_MD),
        padding=ft.Padding.symmetric(horizontal=10, vertical=6),
        content=ft.Row(
            spacing=6,
            tight=True,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Icon(icon, size=15, color=color),
                ft.Text(f"{label}: {status}", size=11, color=color if val is True else TEXT_SECONDARY, weight=ft.FontWeight.W_500),
            ],
        ),
    )


def _kv_row(label: str, value: Any, mono: bool = False) -> ft.Row:
    text_val = str(value) if value not in (None, "") else "—"
    return ft.Row(
        spacing=10,
        vertical_alignment=ft.CrossAxisAlignment.START,
        controls=[
            ft.Container(
                width=124,
                content=ft.Text(label, size=11, color=TEXT_MUTED, weight=ft.FontWeight.W_500),
            ),
            ft.Text(
                text_val,
                size=12,
                color=TEXT_PRIMARY,
                font_family=FONT_MONO if mono else None,
                selectable=True,
                expand=True,
            ),
        ],
    )


def open_listing_detail_dialog(
    page: ft.Page,
    detail_payload: dict[str, Any],
    *,
    api: ApiClient | None = None,
    on_contact_updated: Callable[[], None] | None = None,
) -> None:
    """Show a modern AlertDialog with normalized vs raw fields, seller contact lookup, flags, and snapshots."""
    listing = detail_payload.get("listing", {})
    snapshots = detail_payload.get("snapshots", [])

    lid = str(listing.get("listing_id") or "")
    source_url = str(listing.get("source_url") or (f"https://divar.ir/v/{lid}" if lid else ""))
    is_valid = bool(listing.get("is_valid", False))
    score = listing.get("quality_score")
    score_val = float(score) if score is not None else 0.0
    score_color = COLOR_SUCCESS if score_val >= 0.8 else (COLOR_WARNING if score_val >= 0.5 else COLOR_ERROR)

    flags = listing.get("quality_flags") or []
    flags_section = (
        ft.Row(wrap=True, spacing=6, run_spacing=6, controls=[build_flag_pill(str(f)) for f in flags])
        if flags
        else build_tag_chip("No quality flags — clean record", color=COLOR_SUCCESS)
    )

    area_val = listing.get("area_sqm")
    area_display = f"{area_val:g} m²" if area_val is not None else "—"
    beds = listing.get("bedrooms")
    year = listing.get("construction_year")
    floor = listing.get("floor_number")
    total_floors = listing.get("total_floors")
    floor_str = f"{floor if floor is not None else '—'}/{total_floors or '—'}"
    specs_display = f"{beds if beds is not None else '—'} bd · {year or '—'} · Fl {floor_str}"

    hero_strip = ft.Row(
        spacing=10,
        controls=[
            _metric_tile("Normalized Price", format_toman(listing.get("price_amount")), ACCENT_CYAN),
            _metric_tile("Price / sqm", format_toman(listing.get("price_per_sqm"))),
            _metric_tile("Area", area_display),
            _metric_tile("Specs (Beds · Yr · Floor)", specs_display),
        ],
    )

    amenities_row = ft.Row(
        wrap=True,
        spacing=8,
        run_spacing=8,
        controls=[
            _amenity_pill("Elevator", ft.Icons.ELEVATOR_OUTLINED, listing.get("elevator")),
            _amenity_pill("Parking", ft.Icons.LOCAL_PARKING_ROUNDED, listing.get("parking")),
            _amenity_pill("Storage", ft.Icons.INVENTORY_2_OUTLINED, listing.get("storage")),
            _amenity_pill("Balcony", ft.Icons.BALCONY_OUTLINED, listing.get("balcony")),
        ],
    )

    lat = listing.get("latitude")
    lon = listing.get("longitude")
    coords = f"{lat}, {lon}" if lat is not None and lon is not None else "—"
    geo_display = f"{listing.get('geo_precision') or '—'} ({coords})"

    left_panel = ft.Container(
        col={"xs": 12, "md": 6},
        bgcolor=BG_INPUT,
        border=ft.Border.all(1, BORDER_SUBTLE),
        border_radius=ft.BorderRadius.all(RADIUS_LG),
        padding=ft.Padding.all(14),
        content=ft.Column(
            spacing=8,
            controls=[
                ft.Text("LOCATION & SOURCE", size=11, weight=ft.FontWeight.W_600, color=TEXT_MUTED),
                _kv_row("District", listing.get("district")),
                _kv_row("Neighborhood", listing.get("neighborhood")),
                _kv_row("Raw Neighborhood", listing.get("neighborhood_raw")),
                _kv_row("Geo Precision", geo_display),
                _kv_row("Source URL", source_url, mono=True),
            ],
        ),
    )

    currency_unit = f"{listing.get('price_currency') or '—'} → {listing.get('price_unit') or '—'}"
    collected_str = format_timestamp(listing.get("collected_at"))
    last_seen_str = format_timestamp(listing.get("last_seen_at"))
    published_str = format_timestamp(listing.get("published_at")) if listing.get("published_at") else (listing.get("published_at_raw") or "—")

    right_panel = ft.Container(
        col={"xs": 12, "md": 6},
        bgcolor=BG_INPUT,
        border=ft.Border.all(1, BORDER_SUBTLE),
        border_radius=ft.BorderRadius.all(RADIUS_LG),
        padding=ft.Padding.all(14),
        content=ft.Column(
            spacing=8,
            controls=[
                ft.Text("PRICING & AUDIT METADATA", size=11, weight=ft.FontWeight.W_600, color=TEXT_MUTED),
                _kv_row("Price (Raw)", listing.get("price_raw")),
                _kv_row("Currency / Unit", currency_unit),
                _kv_row("Area (Raw)", listing.get("area_raw")),
                _kv_row("Published At", published_str, mono=True),
                _kv_row("Collected / Seen", f"{collected_str} / {last_seen_str}", mono=True),
            ],
        ),
    )

    desc_box = ft.Container(
        bgcolor=BG_INPUT,
        border=ft.Border.all(1, BORDER_SUBTLE),
        border_radius=ft.BorderRadius.all(RADIUS_LG),
        padding=ft.Padding.all(14),
        content=ft.Column(
            spacing=6,
            controls=[
                ft.Text("DESCRIPTION (PII-SANITIZED)", size=11, weight=ft.FontWeight.W_600, color=TEXT_MUTED),
                ft.Text(
                    listing.get("description") or "No description recorded.",
                    size=12,
                    color=TEXT_SECONDARY,
                    selectable=True,
                ),
            ],
        ),
    )

    # Seller Contact Box (on-demand authenticated Divar phone lookup)
    initial_phone = listing.get("contact_phone")
    initial_cstatus = listing.get("contact_status")
    initial_cfetched = format_timestamp(listing.get("contact_fetched_at"), fallback="—")

    contact_phone_text = ft.Text(
        str(initial_phone) if initial_phone else "Not collected yet",
        size=15 if initial_phone else 13,
        weight=ft.FontWeight.BOLD if initial_phone else ft.FontWeight.W_500,
        font_family=FONT_MONO if initial_phone else None,
        color=ACCENT_CYAN if initial_phone else TEXT_SECONDARY,
        selectable=True,
    )
    contact_meta_text = ft.Text(
        (
            f"Status: {initial_cstatus or 'fetched'} · Fetched: {initial_cfetched}"
            if initial_phone or initial_cstatus
            else "Requires an active Divar Account session. Respects daily safety quota."
        ),
        size=11,
        color=TEXT_MUTED,
    )

    fetch_contact_btn = secondary_button(
        "Refresh Phone" if initial_phone else "Fetch Phone Number",
        icon=ft.Icons.CALL_ROUNDED,
        disabled=(api is None or not bool(lid)),
    )

    async def _do_fetch_contact(_e: ft.ControlEvent) -> None:
        if api is None or not lid:
            return
        default_lbl = "Refresh Phone" if listing.get("contact_phone") else "Fetch Phone Number"
        set_button_loading(fetch_contact_btn, True, default_lbl, "Fetching...")
        if hasattr(page, "update"):
            page.update()
        try:
            res = await api.fetch_listing_contact(
                lid,
                force_refresh=bool(listing.get("contact_phone")),
            )
            phone_val = res.get("contact_phone")
            c_status = str(res.get("contact_status") or "unknown")
            remaining = res.get("daily_quota_remaining")
            limit = res.get("daily_quota_limit")
            if phone_val:
                listing["contact_phone"] = phone_val
                contact_phone_text.value = str(phone_val)
                contact_phone_text.size = 15
                contact_phone_text.weight = ft.FontWeight.BOLD
                contact_phone_text.font_family = FONT_MONO
                contact_phone_text.color = ACCENT_CYAN
            else:
                contact_phone_text.value = f"Unavailable ({c_status})"
                contact_phone_text.color = COLOR_WARNING
            contact_meta_text.value = (
                f"{res.get('message') or c_status} · Daily quota left: {remaining}/{limit}"
            )
            show_toast(page, str(res.get("message") or "Contact lookup finished."), is_error=not bool(res.get("ok")))
            if on_contact_updated is not None:
                on_contact_updated()
        except ApiClientError as exc:
            contact_meta_text.value = str(exc)
            show_toast(page, str(exc), is_error=True)
        finally:
            final_lbl = "Refresh Phone" if listing.get("contact_phone") else "Fetch Phone Number"
            set_button_loading(fetch_contact_btn, False, final_lbl)
            if hasattr(page, "update"):
                page.update()

    fetch_contact_btn.on_click = _do_fetch_contact

    contact_box = ft.Container(
        bgcolor=BG_ELEVATED,
        border=ft.Border.all(
            1,
            ft.Colors.with_opacity(0.35, ACCENT_CYAN) if initial_phone else BORDER_SUBTLE,
        ),
        border_radius=ft.BorderRadius.all(RADIUS_LG),
        padding=ft.Padding.all(14),
        content=ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=12,
            controls=[
                ft.Column(
                    spacing=4,
                    expand=True,
                    controls=[
                        ft.Text(
                            "SELLER CONTACT (DIVAR ACCOUNT)",
                            size=11,
                            weight=ft.FontWeight.W_600,
                            color=TEXT_MUTED,
                        ),
                        contact_phone_text,
                        contact_meta_text,
                    ],
                ),
                fetch_contact_btn,
            ],
        ),
    )

    snap_controls: list[ft.Control] = []
    for snap in snapshots[:15]:
        delta = snap.get("price_delta")
        changed = snap.get("changed_fields") or []
        obs_str = format_timestamp(snap.get("observed_at"))
        delta_chip = (
            build_tag_chip(
                f"{delta:+,} Toman",
                color=COLOR_WARNING if delta > 0 else COLOR_INFO,
                mono=True,
            )
            if delta is not None and delta != 0
            else None
        )
        field_chips = (
            [build_tag_chip(str(cf), color=ACCENT_CYAN, mono=True) for cf in changed]
            if changed
            else [build_tag_chip("initial observation", color=COLOR_SUCCESS)]
        )
        snap_controls.append(
            ft.Container(
                bgcolor=BG_ELEVATED,
                border=ft.Border.all(1, BORDER_SUBTLE),
                border_radius=ft.BorderRadius.all(RADIUS_MD),
                padding=ft.Padding.symmetric(horizontal=12, vertical=10),
                content=ft.Column(
                    spacing=6,
                    controls=[
                        ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            wrap=True,
                            controls=[
                                ft.Row(
                                    spacing=8,
                                    controls=[
                                        ft.Icon(ft.Icons.HISTORY_ROUNDED, size=14, color=TEXT_MUTED),
                                        ft.Text(obs_str, size=12, font_family=FONT_MONO, color=TEXT_SECONDARY),
                                        ft.Text(format_toman(snap.get("price_amount")), size=12, weight=ft.FontWeight.W_600, color=TEXT_PRIMARY),
                                    ],
                                ),
                                *([delta_chip] if delta_chip is not None else []),
                            ],
                        ),
                        ft.Row(wrap=True, spacing=6, run_spacing=4, controls=field_chips),
                    ],
                ),
            )
        )

    dialog_title = ft.Column(
        spacing=8,
        controls=[
            ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.START,
                spacing=12,
                controls=[
                    ft.Text(
                        str(listing.get("title") or f"Listing {lid}"),
                        size=16,
                        weight=ft.FontWeight.BOLD,
                        color=TEXT_PRIMARY,
                        max_lines=2,
                        overflow=ft.TextOverflow.ELLIPSIS,
                        expand=True,
                    ),
                    ft.Row(
                        spacing=8,
                        controls=[
                            build_status_badge("valid" if is_valid else "rejected"),
                            build_tag_chip(f"Score {score_val:.2f}", color=score_color, mono=True),
                        ],
                    ),
                ],
            ),
            ft.Row(
                spacing=8,
                controls=[
                    build_tag_chip(f"ID: {lid or '—'}", color=TEXT_SECONDARY, mono=True),
                    *(
                        [build_tag_chip(str(listing.get("district")), color=COLOR_INFO)]
                        if listing.get("district")
                        else []
                    ),
                ],
            ),
        ],
    )

    dialog = ft.AlertDialog(
        modal=True,
        bgcolor=BG_SURFACE,
        shape=ft.RoundedRectangleBorder(radius=RADIUS_XL),
        title=dialog_title,
        content=ft.Container(
            width=820,
            height=540,
            content=ft.Column(
                scroll=ft.ScrollMode.AUTO,
                spacing=14,
                controls=[
                    hero_strip,
                    contact_box,
                    flags_section,
                    amenities_row,
                    ft.ResponsiveRow(spacing=12, run_spacing=12, controls=[left_panel, right_panel]),
                    desc_box,
                    ft.Column(
                        spacing=8,
                        controls=[
                            ft.Text(
                                f"HISTORICAL SNAPSHOTS ({len(snapshots)})",
                                size=11,
                                weight=ft.FontWeight.W_600,
                                color=TEXT_MUTED,
                            ),
                            *(
                                snap_controls
                                or [
                                    ft.Text(
                                        "No historical snapshots recorded.",
                                        size=12,
                                        color=TEXT_MUTED,
                                    )
                                ]
                            ),
                        ],
                    ),
                ],
            ),
        ),
        actions_padding=ft.Padding.only(left=24, right=24, bottom=18, top=8),
        actions=[
            secondary_button("Close", on_click=lambda _e: page.pop_dialog()),
            primary_button(
                "Open Ad on Divar",
                icon=ft.Icons.OPEN_IN_NEW_ROUNDED,
                url=source_url or None,
                disabled=not bool(source_url),
            ),
        ],
    )
    page.show_dialog(dialog)
