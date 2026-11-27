"""Unit tests for area, floor, construction year, room words, PII sanitizer, and location."""

from backend.app.crawler.pipelines.area import (
    parse_area,
    parse_construction_year,
    parse_floor,
)
from backend.app.crawler.pipelines.location import LocationResolver
from backend.app.crawler.pipelines.persian import parse_bedrooms
from backend.app.crawler.pipelines.sanitizer import sanitize_description


def test_area_floor_and_year_parsing() -> None:
    area, flags = parse_area("۱۱۶ متر")
    assert area == 116.0
    assert flags == []

    bad_area, bad_flags = parse_area("۵")
    assert bad_area == 5.0
    assert "invalid_area" in bad_flags

    assert parse_construction_year("۱۴۰۲") == 1402
    assert parse_construction_year("قبل از ۱۳۷۰") is None  # never fabricate exact year

    assert parse_floor("۳ از ۵") == (3, 5)
    assert parse_floor("همکف") == (0, None)
    assert parse_floor("زیرهمکف") == (-1, None)
    assert parse_floor("۴") == (4, None)


def test_persian_bedroom_words() -> None:
    assert parse_bedrooms("دو") == 2
    assert parse_bedrooms("سه") == 3
    assert parse_bedrooms("بدون اتاق") == 0
    assert parse_bedrooms("بیشتر از ۴") is None


def test_location_resolver_preserves_raw_and_maps_verified_district() -> None:
    resolver = LocationResolver()
    loc1 = resolver.resolve(
        city="تهران", neighborhood_raw="يوسف‌آباد", neighborhood_slug="yousef-abad"
    )
    assert loc1.district == "منطقه 6"
    assert loc1.district_number == 6
    assert loc1.neighborhood == "یوسف\u200cآباد"
    assert loc1.neighborhood_raw == "يوسف‌آباد"

    loc_unknown = resolver.resolve(
        city="تهران", neighborhood_raw="محله نمونه ناشناخته", neighborhood_slug="unknown-x"
    )
    assert loc_unknown.district is None
    assert loc_unknown.district_number is None
    assert loc_unknown.neighborhood == "محله نمونه ناشناخته"

    loc_rey = resolver.resolve(
        city="تهران", neighborhood_raw="عباس‌آباد (شهرری)", neighborhood_slug=None
    )
    assert loc_rey.district == "منطقه 20"
    assert loc_rey.district_number == 20

    loc_golestan = resolver.resolve(
        city="تهران", neighborhood_raw="گلستان (شهرک راه آهن)", neighborhood_slug=None
    )
    assert loc_golestan.district == "منطقه 22"
    assert loc_golestan.district_number == 22


def test_description_pii_redaction() -> None:
    text, length, norm = sanitize_description(
        "واحد شیک، تماس ۰۹۱۲۱۲۳۴۵۶۷ یا 02188776655"
    )
    assert text is not None
    assert "09121234567" not in text
    assert "02188776655" not in text
    assert "[REDACTED_PHONE]" in text
    assert length == len(norm or "")
