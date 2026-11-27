"""Area, construction year, and floor normalization pipeline stages."""

from __future__ import annotations

import re
from typing import Optional

from backend.app.utils.persian_text import normalize_persian_text

_FLOAT_RE = re.compile(r"(\d+(?:\.\d+)?)")
_FLOOR_PAIR_RE = re.compile(r"(-?\d+|همکف|زیرهمکف)\s*(?:از|/)\s*(\d+)")


def parse_area(
    raw_area: Optional[str],
    *,
    min_sqm: float = 15.0,
    max_sqm: float = 2000.0,
) -> tuple[Optional[float], list[str]]:
    """Normalize area string to square meters and validate domain bounds."""
    if not raw_area:
        return None, ["invalid_area"]
    norm = normalize_persian_text(raw_area).replace(",", "")
    m = _FLOAT_RE.search(norm)
    if not m:
        return None, ["invalid_area"]
    try:
        area = float(m.group(1))
    except ValueError:
        return None, ["invalid_area"]
    if area < min_sqm or area > max_sqm:
        return area, ["invalid_area"]
    return area, []


def parse_construction_year(
    raw_year: Optional[str],
    *,
    min_year: int = 1300,
    max_year: int = 1410,
) -> Optional[int]:
    """Parse Jalali construction year without fabricating open-ended ranges like 'قبل از ۱۳۷۰'."""
    if not raw_year:
        return None
    norm = normalize_persian_text(raw_year)
    if "قبل از" in norm or "قدیمی" in norm:
        return None
    m = re.search(r"\b(1[34]\d{2})\b", norm)
    if not m:
        return None
    year = int(m.group(1))
    if min_year <= year <= max_year:
        return year
    return None


def _parse_single_floor_token(token: str) -> Optional[int]:
    t = token.strip()
    if "زیرهمکف" in t or "زیر همکف" in t:
        return -1
    if "همکف" in t:
        return 0
    m = re.search(r"-?\d+", t)
    if m:
        val = int(m.group(0))
        if -5 <= val <= 120:
            return val
    return None


def parse_floor(raw_floor: Optional[str]) -> tuple[Optional[int], Optional[int]]:
    """Parse floor_number and optional total_floors (e.g. '۳ از ۵' -> (3, 5))."""
    if not raw_floor:
        return None, None
    norm = normalize_persian_text(raw_floor)
    if not norm:
        return None, None

    pair = _FLOOR_PAIR_RE.search(norm)
    if pair:
        floor_num = _parse_single_floor_token(pair.group(1))
        total_floors = int(pair.group(2))
        if total_floors < 1 or total_floors > 120:
            total_floors = None
        return floor_num, total_floors

    return _parse_single_floor_token(norm), None
