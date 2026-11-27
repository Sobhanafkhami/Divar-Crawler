"""Strict currency normalization (Toman vs Rial) and price validation."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from backend.app.utils.persian_text import normalize_persian_text

_SCALE_PATTERNS: tuple[tuple[str, int], ...] = (
    ("میلیارد", 1_000_000_000),
    ("میلیون", 1_000_000),
    ("ملیون", 1_000_000),
    ("هزار", 1_000),
)

_NEGOTIABLE_MARKERS = ("توافقی", "تماس", "نامشخص", "پیشنهادی")
_NUMBER_RE = re.compile(r"(\d+(?:[.,]\d+)?)")


@dataclass
class NormalizedPrice:
    """Result of strict price normalization keeping raw and normalized separate."""

    price_raw: Optional[str]
    price_amount: Optional[int]
    price_currency: Optional[str]
    price_unit: Optional[str]
    price_per_sqm_raw: Optional[str]
    price_per_sqm: Optional[int]
    price_type: str
    flags: list[str] = field(default_factory=list)


def _extract_numeric_value(norm_text: str) -> Optional[float]:
    """Parse numeric value with optional Persian scale words (میلیارد/میلیون/هزار)."""
    # Strip thousands commas like 20,000,000,000 -> 20000000000
    # Be careful: a decimal like 14.7 has a dot, thousands use comma after Persian char normalization
    compact = re.sub(r"(?<=\d),(?=\d{3}\b)", "", norm_text)
    compact = compact.replace(",", "")
    m = _NUMBER_RE.search(compact)
    if not m:
        return None
    try:
        base = float(m.group(1))
    except ValueError:
        return None

    multiplier = 1
    for word, factor in _SCALE_PATTERNS:
        if word in compact:
            multiplier = factor
            break
    return base * multiplier


def _detect_currency(norm_text: str) -> Optional[str]:
    if "ریال" in norm_text:
        return "RIAL"
    if "تومان" in norm_text or "تومن" in norm_text:
        return "TOMAN"
    return None


def parse_price_string(
    raw_price: Optional[str],
    *,
    raw_price_per_sqm: Optional[str] = None,
    area_sqm: Optional[float] = None,
) -> NormalizedPrice:
    """Normalize a raw price string into canonical Toman without silent unit guessing."""
    flags: list[str] = []
    if not raw_price or not raw_price.strip():
        return NormalizedPrice(
            price_raw=raw_price,
            price_amount=None,
            price_currency=None,
            price_unit=None,
            price_per_sqm_raw=raw_price_per_sqm,
            price_per_sqm=None,
            price_type="unknown",
            flags=["missing_price"],
        )

    norm = normalize_persian_text(raw_price)
    if any(marker in norm for marker in _NEGOTIABLE_MARKERS):
        return NormalizedPrice(
            price_raw=raw_price,
            price_amount=None,
            price_currency=None,
            price_unit=None,
            price_per_sqm_raw=raw_price_per_sqm,
            price_per_sqm=None,
            price_type="negotiable",
            flags=["missing_price"],
        )

    currency = _detect_currency(norm)
    numeric = _extract_numeric_value(norm)

    if numeric is None:
        return NormalizedPrice(
            price_raw=raw_price,
            price_amount=None,
            price_currency=currency,
            price_unit=None,
            price_per_sqm_raw=raw_price_per_sqm,
            price_per_sqm=None,
            price_type="unknown",
            flags=["missing_price"],
        )

    if currency is None:
        # Critical rule: never silently convert ambiguous prices lacking a unit
        return NormalizedPrice(
            price_raw=raw_price,
            price_amount=None,
            price_currency="UNKNOWN",
            price_unit=None,
            price_per_sqm_raw=raw_price_per_sqm,
            price_per_sqm=None,
            price_type="unknown",
            flags=["ambiguous_currency"],
        )

    if numeric <= 0:
        return NormalizedPrice(
            price_raw=raw_price,
            price_amount=None,
            price_currency=currency,
            price_unit="TOMAN",
            price_per_sqm_raw=raw_price_per_sqm,
            price_per_sqm=None,
            price_type="sale",
            flags=["invalid_price"],
        )

    toman_amount = int(round(numeric / 10.0)) if currency == "RIAL" else int(round(numeric))

    computed_ppsqm: Optional[int] = None
    if area_sqm is not None and area_sqm > 0:
        computed_ppsqm = int(round(toman_amount / area_sqm))

    # Cross-check displayed price_per_sqm_raw when available with explicit unit
    if raw_price_per_sqm and computed_ppsqm:
        norm_ppsqm = normalize_persian_text(raw_price_per_sqm)
        ppsqm_curr = _detect_currency(norm_ppsqm)
        ppsqm_num = _extract_numeric_value(norm_ppsqm)
        if ppsqm_curr and ppsqm_num and ppsqm_num > 0:
            disp_toman = (
                int(round(ppsqm_num / 10.0))
                if ppsqm_curr == "RIAL"
                else int(round(ppsqm_num))
            )
            if disp_toman > 0:
                rel_diff = abs(computed_ppsqm - disp_toman) / disp_toman
                if rel_diff > 0.10:
                    flags.append("price_per_sqm_mismatch")

    return NormalizedPrice(
        price_raw=raw_price,
        price_amount=toman_amount,
        price_currency=currency,
        price_unit="TOMAN",
        price_per_sqm_raw=raw_price_per_sqm,
        price_per_sqm=computed_ppsqm,
        price_type="sale",
        flags=flags,
    )
