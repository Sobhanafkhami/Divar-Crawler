"""ORM model for persisted 24/7 crawler auto-schedule configuration and runtime state."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import JSON, Boolean, DateTime, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.base import BIGINT_PK, Base

JSON_TYPE = JSON().with_variant(JSONB(), "postgresql")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _default_daily_hours() -> list[str]:
    return ["08:00", "14:00", "20:00", "02:00"]


def _default_crawl_config_json() -> dict[str, Any]:
    return {
        "adapter": "divar_public_ssr",
        "source": "divar",
        "category": "apartment_sell",
        "city": "tehran",
        "districts": [],
        "neighborhoods": [],
        "limit": 50,
        "max_pages": 5,
        "request_delay_sec": 6.0,
        "mode": "incremental",
        "stop_on_seen_threshold": 10,
        "fixture_dir": None,
    }


class CrawlerSchedule(Base):
    """Persists recurring crawler schedule settings and execution timestamps."""

    __tablename__ = "crawler_schedules"

    id: Mapped[int] = mapped_column(BIGINT_PK, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, default="default", index=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    schedule_type: Mapped[str] = mapped_column(String(32), nullable=False, default="interval")
    interval_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=120)
    daily_hours: Mapped[list[str]] = mapped_column(JSON_TYPE, nullable=False, default=_default_daily_hours)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="Asia/Tehran")
    crawl_config_json: Mapped[dict[str, Any]] = mapped_column(
        JSON_TYPE, nullable=False, default=_default_crawl_config_json
    )
    pause_on_restricted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    last_run_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    next_run_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    last_job_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    last_status: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )
