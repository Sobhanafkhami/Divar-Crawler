"""Description sanitization removing personal phone numbers and contact details."""

from __future__ import annotations

import re
from typing import Optional

from backend.app.utils.persian_text import normalize_digits, normalize_persian_text

# Matches Iranian mobile numbers (09xxxxxxxxx, +989xxxxxxxxx, 00989xxxxxxxxx)
# and common landline patterns (021xxxxxxxx, 026xxxxxxxx) even with spaces or hyphens.
_PHONE_RE = re.compile(
    r"(?:(?:\+|00)?98[\s\-]?)?(?:0?9\d{2}|02[1-9])(?:[\s\-]?\d){7,8}\b"
)


def sanitize_description(raw_description: Optional[str]) -> tuple[Optional[str], Optional[int], Optional[str]]:
    """Strip personal phone numbers from description and compute normalized text/length."""
    if raw_description is None:
        return None, None, None

    cleaned_digits = normalize_digits(raw_description)
    redacted = _PHONE_RE.sub("[REDACTED_PHONE]", cleaned_digits).strip()
    if not redacted:
        return None, 0, None

    normalized = normalize_persian_text(redacted, preserve_newlines=True)
    return redacted, len(normalized), normalized
