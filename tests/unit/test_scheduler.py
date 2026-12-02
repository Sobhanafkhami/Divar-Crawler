"""Unit tests for 24/7 auto-scheduler timing calculations and compliance validation."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from backend.app.core.exceptions import CompliancePolicyError
from backend.app.crawler.scheduler.auto_scheduler import (
    build_crawl_config_from_dict,
    compute_next_run_at,
    ensure_utc,
    format_in_timezone,
    normalize_daily_hours,
)


def test_interval_schedule_next_run_and_min_floor() -> None:
    now = datetime(2026, 12, 2, 10, 0, 0, tzinfo=timezone.utc)

    assert (
        compute_next_run_at(
            enabled=False,
            schedule_type="interval",
            interval_minutes=120,
            daily_hours=[],
            now_utc=now,
        )
        is None
    )

    nxt = compute_next_run_at(
        enabled=True,
        schedule_type="interval",
        interval_minutes=120,
        daily_hours=[],
        now_utc=now,
    )
    assert nxt == now + timedelta(minutes=120)

    with pytest.raises(ValueError, match="10"):
        compute_next_run_at(
            enabled=True,
            schedule_type="interval",
            interval_minutes=5,
            daily_hours=[],
            now_utc=now,
        )


def test_daily_hours_tehran_same_day_and_rollover() -> None:
    # 10:00 UTC == 13:30 Asia/Tehran (+03:30)
    now_utc = datetime(2026, 12, 2, 10, 0, 0, tzinfo=timezone.utc)
    nxt = compute_next_run_at(
        enabled=True,
        schedule_type="daily_hours",
        interval_minutes=120,
        daily_hours=["08:00", "14:00", "20:00"],
        tz_name="Asia/Tehran",
        now_utc=now_utc,
    )
    assert nxt is not None
    assert format_in_timezone(nxt, "Asia/Tehran") == "2026-12-02T14:00:00+03:30"

    # Exactly 14:00 Asia/Tehran (10:30 UTC) advances strictly to 20:00 Asia/Tehran
    exact_1400_utc = datetime(2026, 12, 2, 10, 30, 0, tzinfo=timezone.utc)
    nxt_exact = compute_next_run_at(
        enabled=True,
        schedule_type="daily_hours",
        interval_minutes=120,
        daily_hours=["08:00", "14:00", "20:00"],
        tz_name="Asia/Tehran",
        now_utc=exact_1400_utc,
    )
    assert format_in_timezone(nxt_exact, "Asia/Tehran") == "2026-12-02T20:00:00+03:30"

    # 20:00 UTC == 23:30 Asia/Tehran -> rolls over to 08:00 next day in Tehran
    late_utc = datetime(2026, 12, 2, 20, 0, 0, tzinfo=timezone.utc)
    nxt_tomorrow = compute_next_run_at(
        enabled=True,
        schedule_type="daily_hours",
        interval_minutes=120,
        daily_hours=["08:00", "14:00", "20:00"],
        tz_name="Asia/Tehran",
        now_utc=late_utc,
    )
    assert format_in_timezone(nxt_tomorrow, "Asia/Tehran") == "2026-12-03T08:00:00+03:30"


def test_normalize_daily_hours_and_validation() -> None:
    assert normalize_daily_hours(["18:00", "8:05", "08:05", "00:00"]) == [
        "00:00",
        "08:05",
        "18:00",
    ]
    with pytest.raises(ValueError):
        normalize_daily_hours(["25:00"])
    with pytest.raises(ValueError):
        normalize_daily_hours(["bad"])


def test_build_crawl_config_enforces_compliance_floor() -> None:
    cfg = build_crawl_config_from_dict(
        {"adapter": "divar_fixture", "limit": 20, "request_delay_sec": 3.0}
    )
    assert cfg.mode == "incremental"
    assert cfg.request_delay_sec == 3.0

    with pytest.raises(CompliancePolicyError):
        build_crawl_config_from_dict({"adapter": "divar_public_ssr", "request_delay_sec": 1.0})


def test_ensure_utc_handles_naive_and_aware() -> None:
    naive = datetime(2026, 12, 2, 12, 0, 0)
    aware = ensure_utc(naive)
    assert aware is not None
    assert aware.tzinfo == timezone.utc
    assert ensure_utc(None) is None
