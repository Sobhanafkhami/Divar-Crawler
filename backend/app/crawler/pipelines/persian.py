"""Persian character, numeral, and room-count normalization pipeline stage."""

from __future__ import annotations

import re
from typing import Optional

from backend.app.utils.persian_text import (
    normalize_digits,
    normalize_neighborhood_key,
    normalize_persian_text,
)

__all__ = [
    "normalize_digits",
    "normalize_neighborhood_key",
    "normalize_persian_text",
    "parse_bedrooms",
]

_PERSIAN_ROOM_WORDS: dict[str, int] = {
    "بدون اتاق": 0,
    "بدون خواب": 0,
    "صفر": 0,
    "یک": 1,
    "تک": 1,
    "دو": 2,
    "سه": 3,
    "چهار": 4,
    "پنج": 5,
    "شش": 6,
}


def parse_bedrooms(raw: Optional[str]) -> Optional[int]:
    """Parse Persian/Arabic bedroom count or word without inferring missing values."""
    if not raw:
        return None
    norm = normalize_persian_text(raw)
    if not norm:
        return None
    if norm in _PERSIAN_ROOM_WORDS:
        return _PERSIAN_ROOM_WORDS[norm]

    # Do not fabricate exact integer for open-ended phrases like 'بیشتر از ۴'
    if "بیشتر" in norm or "+" in norm:
        return None

    m = re.search(r"\b(\d{1,2})\b", norm)
    if m:
        val = int(m.group(1))
        if 0 <= val <= 20:
            return val

    for word, count in _PERSIAN_ROOM_WORDS.items():
        if word in norm:
            return count
    return None
