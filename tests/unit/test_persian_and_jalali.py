"""Unit tests for Persian character normalization, digits, and Jalali date parsing."""

from datetime import datetime, timezone

from backend.app.utils.jalali import jalali_to_gregorian, parse_divar_published_at
from backend.app.utils.persian_text import (
    normalize_digits,
    normalize_neighborhood_key,
    normalize_persian_text,
)


def test_jalali_to_gregorian_verified_dates() -> None:
    assert jalali_to_gregorian(1405, 9, 6) == (2026, 11, 27)
    assert jalali_to_gregorian(1405, 8, 17) == (2026, 11, 8)
    assert jalali_to_gregorian(1403, 1, 1) == (2024, 3, 20)


def test_parse_divar_published_at_utc() -> None:
    raw = "انتشار آگهی: ۱۷ آبان ۱۴۰۵، ۱۶:۲۳\nآخرین نردبان: ۶ آذر ۱۴۰۵، ۱۵:۲۲"
    parsed = parse_divar_published_at(raw)
    assert parsed is not None
    # 16:23 IRST (+03:30) == 12:53 UTC on 2026-11-08
    assert parsed == datetime(2026, 11, 8, 12, 53, tzinfo=timezone.utc)


def test_parse_divar_published_at_missing_returns_none() -> None:
    assert parse_divar_published_at("۲ هفته پیش در تهران") is None
    assert parse_divar_published_at(None) is None


def test_persian_and_arabic_normalization() -> None:
    assert normalize_digits("۱۲۳٤٥٦") == "123456"
    raw = "\u200fيوسف\u200cآباد ، كاشاني\u200e"
    assert normalize_persian_text(raw) == "یوسف\u200cآباد , کاشانی"
    assert normalize_neighborhood_key("گیشا (کوی نصر)") == "گیشا"
    assert normalize_neighborhood_key("سعادت‌آباد") == "سعادت آباد"
