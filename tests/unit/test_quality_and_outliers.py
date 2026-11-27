"""Unit tests for data quality scoring and domain/IQR outlier flagging."""

from backend.app.crawler.pipelines.quality import compute_iqr_bounds, evaluate_listing_quality


def test_valid_listing_receives_perfect_score() -> None:
    res = evaluate_listing_quality(
        initial_flags=[],
        price_amount=20_000_000_000,
        price_per_sqm=200_000_000,
        area_sqm=100.0,
        district="منطقه 1",
        neighborhood="نیاوران",
        bedrooms=2,
        construction_year=1402,
        floor_number=3,
    )
    assert res.is_valid is True
    assert res.is_outlier is False
    assert res.quality_flags == []
    assert res.quality_score == 1.0


def test_extreme_price_flagged_as_suspicious_without_deletion() -> None:
    res = evaluate_listing_quality(
        initial_flags=[],
        price_amount=180_000_000_000,
        price_per_sqm=1_800_000_000,
        area_sqm=100.0,
        district="منطقه 1",
        neighborhood="الهیه",
        bedrooms=2,
        construction_year=1404,
        floor_number=6,
    )
    assert "suspicious_price" in res.quality_flags
    assert res.is_outlier is True
    assert res.is_valid is False
    assert res.quality_score < 1.0


def test_iqr_bounds_detect_extreme_values() -> None:
    vals = [100, 110, 115, 120, 125, 130, 135, 140, 150, 900]
    bounds = compute_iqr_bounds(vals, multiplier=3.0)
    assert bounds is not None
    low, high = bounds
    assert 900 > high
    assert 120 >= low and 120 <= high
