"""Data quality evaluation, configurable thresholds, and IQR outlier detection."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from backend.app.core.config import Settings, get_settings

BLOCKING_FLAGS = {
    "missing_price",
    "invalid_price",
    "ambiguous_currency",
    "invalid_area",
    "duplicate_listing",
}

PENALTY_WEIGHTS: dict[str, float] = {
    "missing_price": 0.35,
    "invalid_price": 0.40,
    "ambiguous_currency": 0.35,
    "invalid_area": 0.40,
    "duplicate_listing": 0.35,
    "suspicious_price": 0.25,
    "price_per_sqm_mismatch": 0.15,
    "incomplete_location": 0.15,
    "incomplete_characteristics": 0.10,
}


@dataclass
class QualityEvaluation:
    """Aggregated quality decision for a single processed listing."""

    quality_flags: list[str]
    quality_score: float
    is_valid: bool
    is_outlier: bool


def evaluate_listing_quality(
    *,
    initial_flags: list[str],
    price_amount: Optional[int],
    price_per_sqm: Optional[int],
    area_sqm: Optional[float],
    district: Optional[str],
    neighborhood: Optional[str],
    bedrooms: Optional[int],
    construction_year: Optional[int],
    floor_number: Optional[int],
    is_duplicate: bool = False,
    settings: Optional[Settings] = None,
) -> QualityEvaluation:
    """Score and flag a listing without silently discarding imperfect records."""
    cfg = settings or get_settings()
    flags: list[str] = list(dict.fromkeys(initial_flags))

    if price_amount is not None:
        if price_amount <= 0:
            if "invalid_price" not in flags:
                flags.append("invalid_price")
        elif (
            price_amount < cfg.MIN_VALID_PRICE_TOMAN
            or price_amount > cfg.MAX_VALID_PRICE_TOMAN
        ):
            if "suspicious_price" not in flags:
                flags.append("suspicious_price")

    if price_per_sqm is not None:
        if (
            price_per_sqm < cfg.MIN_PRICE_PER_SQM_TOMAN
            or price_per_sqm > cfg.MAX_PRICE_PER_SQM_TOMAN
        ):
            if "suspicious_price" not in flags:
                flags.append("suspicious_price")

    if area_sqm is None or area_sqm < cfg.MIN_VALID_AREA_SQM or area_sqm > cfg.MAX_VALID_AREA_SQM:
        if "invalid_area" not in flags:
            flags.append("invalid_area")

    if not neighborhood or not district:
        if "incomplete_location" not in flags:
            flags.append("incomplete_location")

    if bedrooms is None or construction_year is None or floor_number is None:
        if "incomplete_characteristics" not in flags:
            flags.append("incomplete_characteristics")

    if is_duplicate and "duplicate_listing" not in flags:
        flags.append("duplicate_listing")

    score = 1.0 - sum(PENALTY_WEIGHTS.get(flag, 0.1) for flag in flags)
    score = round(max(0.0, min(1.0, score)), 3)

    is_outlier = "suspicious_price" in flags
    has_blocking = any(flag in BLOCKING_FLAGS for flag in flags)
    # Domain-extreme suspicious prices are marked non-valid for baseline clean datasets
    # while always remaining preserved in the database with full flags.
    is_valid = (not has_blocking) and (not is_outlier)

    return QualityEvaluation(
        quality_flags=flags,
        quality_score=score,
        is_valid=is_valid,
        is_outlier=is_outlier,
    )


def compute_iqr_bounds(values: list[int], multiplier: float = 3.0) -> Optional[tuple[float, float]]:
    """Compute conservative [Q1 - k*IQR, Q3 + k*IQR] fences when sample size >= 8."""
    if len(values) < 8:
        return None
    sorted_vals = sorted(values)
    n = len(sorted_vals)
    q1 = sorted_vals[n // 4]
    q3 = sorted_vals[(3 * n) // 4]
    iqr = float(q3 - q1)
    if iqr <= 0:
        return None
    return (q1 - multiplier * iqr, q3 + multiplier * iqr)
