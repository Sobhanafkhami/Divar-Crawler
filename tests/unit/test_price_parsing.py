"""Unit tests for strict Toman/Rial price parsing and currency validation."""

from backend.app.crawler.pipelines.price import parse_price_string


def test_toman_price_with_rlm_and_persian_digits() -> None:
    res = parse_price_string(
        "\u200f۲۰,۰۰۰,۰۰۰,۰۰۰ تومان",
        raw_price_per_sqm="\u200f۲۰۰,۰۰۰,۰۰۰ تومان",
        area_sqm=100.0,
    )
    assert res.price_amount == 20_000_000_000
    assert res.price_currency == "TOMAN"
    assert res.price_unit == "TOMAN"
    assert res.price_per_sqm == 200_000_000
    assert res.price_type == "sale"
    assert res.flags == []


def test_rial_price_converts_by_dividing_by_10() -> None:
    res = parse_price_string("\u200f۹۳,۵۰۰,۰۰۰,۰۰۰ ریال", area_sqm=85.0)
    assert res.price_amount == 9_350_000_000
    assert res.price_currency == "RIAL"
    assert res.price_unit == "TOMAN"
    assert res.price_per_sqm == 110_000_000
    assert res.flags == []


def test_persian_scale_words_billion_and_million() -> None:
    res = parse_price_string("۱۴.۷ میلیارد تومان", area_sqm=98.0)
    assert res.price_amount == 14_700_000_000
    assert res.price_currency == "TOMAN"
    assert res.price_per_sqm == 150_000_000


def test_ambiguous_currency_never_silently_converted() -> None:
    res = parse_price_string("۸,۵۰۰,۰۰۰,۰۰۰", area_sqm=75.0)
    assert res.price_amount is None
    assert res.price_currency == "UNKNOWN"
    assert res.price_unit is None
    assert "ambiguous_currency" in res.flags


def test_negotiable_and_missing_prices() -> None:
    neg = parse_price_string("توافقی")
    assert neg.price_amount is None
    assert neg.price_type == "negotiable"
    assert "missing_price" in neg.flags

    empty = parse_price_string(None)
    assert empty.price_amount is None
    assert "missing_price" in empty.flags


def test_price_per_sqm_mismatch_flagged() -> None:
    res = parse_price_string(
        "۲۰,۰۰۰,۰۰۰,۰۰۰ تومان",
        raw_price_per_sqm="۱۰۰,۰۰۰,۰۰۰ تومان",
        area_sqm=100.0,
    )
    assert res.price_per_sqm == 200_000_000
    assert "price_per_sqm_mismatch" in res.flags
