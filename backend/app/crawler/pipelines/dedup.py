"""Content-fingerprint deduplication helper."""

from __future__ import annotations

import hashlib
from typing import Optional


def compute_content_fingerprint(
    *,
    neighborhood: Optional[str],
    area_sqm: Optional[float],
    bedrooms: Optional[int],
    construction_year: Optional[int],
    floor_number: Optional[int],
    price_amount: Optional[int],
) -> Optional[str]:
    """Build deterministic SHA-256 fingerprint for near-duplicate property detection.

    Returns None when key discriminating attributes are missing so unrelated
    incomplete listings are never falsely flagged as duplicates.
    """
    if not neighborhood or area_sqm is None or price_amount is None:
        return None
    parts = [
        neighborhood.strip(),
        f"{area_sqm:.1f}",
        str(bedrooms if bedrooms is not None else "?"),
        str(construction_year if construction_year is not None else "?"),
        str(floor_number if floor_number is not None else "?"),
        str(price_amount),
    ]
    payload = "|".join(parts).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()
