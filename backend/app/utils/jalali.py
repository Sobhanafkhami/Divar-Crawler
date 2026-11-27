"""Pure-Python Jalali (Shamsi) date conversion and Divar Persian timestamp parser."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Optional

from backend.app.utils.persian_text import normalize_persian_text

IRAN_TZ = timezone(timedelta(hours=3, minutes=30))

JALALI_MONTHS: dict[str, int] = {
    "فروردین": 1,
    "اردیبهشت": 2,
    "خرداد": 3,
    "تیر": 4,
    "مرداد": 5,
    "امرداد": 5,
    "شهریور": 6,
    "مهر": 7,
    "آبان": 8,
    "ابان": 8,
    "آذر": 9,
    "اذر": 9,
    "دی": 10,
    "بهمن": 11,
    "اسفند": 12,
}

_PUBLISH_TS_RE = re.compile(
    r"انتشار\s*آگهی\s*:\s*(\d{1,2})\s+([^\d\s,،]+)\s+(\d{4})(?:[,،\s]+(\d{1,2}):(\d{2}))?"
)


def jalali_to_gregorian(jy: int, jm: int, jd: int) -> tuple[int, int, int]:
    """Convert a Jalali (Shamsi) date (jy, jm, jd) to Gregorian (gy, gm, gd).

    Uses the standard 33-year-cycle / Borkowski tabular conversion algorithm.
    Verified: (1405, 9, 6) -> (2026, 11, 27).
    """
    jy += 1595
    days = (
        -355668
        + (365 * jy)
        + ((jy // 33) * 8)
        + (((jy % 33) + 3) // 4)
        + jd
        + ((jm - 1) * 31 if jm < 7 else ((jm - 7) * 30) + 186)
    )
    gy = 400 * (days // 146097)
    days %= 146097
    if days > 36524:
        days -= 1
        gy += 100 * (days // 36524)
        days %= 36524
        if days >= 365:
            days += 1
    gy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        gy += (days - 1) // 365
        days = (days - 1) % 365
    gd = days + 1
    sal_a = [
        0,
        31,
        29 if ((gy % 4 == 0 and gy % 100 != 0) or (gy % 400 == 0)) else 28,
        31,
        30,
        31,
        30,
        31,
        31,
        30,
        31,
        30,
        31,
    ]
    gm = 0
    while gm < 13 and gd > sal_a[gm]:
        gd -= sal_a[gm]
        gm += 1
    return gy, gm, gd


def parse_divar_published_at(raw_text: Optional[str]) -> Optional[datetime]:
    """Parse Divar detail timestamp text like 'انتشار آگهی: ۱۷ آبان ۱۴۰۵، ۱۶:۲۳' to UTC."""
    if not raw_text:
        return None
    normalized = normalize_persian_text(raw_text, preserve_newlines=True)
    match = _PUBLISH_TS_RE.search(normalized)
    if not match:
        return None

    day = int(match.group(1))
    month_name = match.group(2).strip()
    year = int(match.group(3))
    hour = int(match.group(4)) if match.group(4) is not None else 0
    minute = int(match.group(5)) if match.group(5) is not None else 0

    month = JALALI_MONTHS.get(month_name)
    if month is None:
        return None
    if not (1 <= month <= 12 and 1 <= day <= 31 and 1380 <= year <= 1450):
        return None
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None

    gy, gm, gd = jalali_to_gregorian(year, month, day)
    local_dt = datetime(gy, gm, gd, hour, minute, tzinfo=IRAN_TZ)
    return local_dt.astimezone(timezone.utc)
