"""ORM model for background collection jobs and progress metrics."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.base import BIGINT_PK, Base

JSON_TYPE = JSON().with_variant(JSONB(), "postgresql")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CollectionJob(Base):
    """Tracks crawler job execution, lifecycle state, and verified record counters."""

    __tablename__ = "collection_jobs"

    id: Mapped[int] = mapped_column(BIGINT_PK, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    source: Mapped[str] = mapped_column(
        String(50),
        ForeignKey("sources.code", ondelete="RESTRICT"),
        nullable=False,
        default="divar",
    )
    adapter: Mapped[str] = mapped_column(String(64), nullable=False, default="divar_public_ssr")
    mode: Mapped[str] = mapped_column(String(32), nullable=False, default="incremental")
    category: Mapped[str] = mapped_column(String(64), nullable=False, default="apartment_sell")
    config_json: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE, nullable=False, default=dict)

    start_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, index=True
    )
    end_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending", index=True)
    stop_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    pages_fetched: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    records_discovered: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    records_processed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    records_saved: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    records_updated: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    records_rejected: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    progress_percent: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
