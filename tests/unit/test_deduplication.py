"""Unit tests for content-fingerprint duplicate detection."""

from backend.app.crawler.pipelines.dedup import compute_content_fingerprint
from backend.app.crawler.pipelines.quality import evaluate_listing_quality


def test_content_fingerprint_matches_identical_listings() -> None:
    fp1 = compute_content_fingerprint(
        neighborhood="نیاوران",
        area_sqm=145.0,
        bedrooms=3,
        construction_year=1402,
        floor_number=4,
        price_amount=29_000_000_000,
    )
    fp2 = compute_content_fingerprint(
        neighborhood="نیاوران",
        area_sqm=145.0,
        bedrooms=3,
        construction_year=1402,
        floor_number=4,
        price_amount=29_000_000_000,
    )
    fp_diff = compute_content_fingerprint(
        neighborhood="ونک",
        area_sqm=145.0,
        bedrooms=3,
        construction_year=1402,
        floor_number=4,
        price_amount=29_000_000_000,
    )
    assert fp1 is not None and fp1 == fp2
    assert fp_diff != fp1


def test_incomplete_listing_fingerprint_returns_none() -> None:
    assert (
        compute_content_fingerprint(
            neighborhood="پونک",
            area_sqm=105.0,
            bedrooms=2,
            construction_year=1400,
            floor_number=3,
            price_amount=None,
        )
        is None
    )


def test_duplicate_flag_marks_listing_non_valid() -> None:
    res = evaluate_listing_quality(
        initial_flags=[],
        price_amount=29_000_000_000,
        price_per_sqm=200_000_000,
        area_sqm=145.0,
        district="منطقه 1",
        neighborhood="نیاوران",
        bedrooms=3,
        construction_year=1402,
        floor_number=4,
        is_duplicate=True,
    )
    assert "duplicate_listing" in res.quality_flags
    assert res.is_valid is False
