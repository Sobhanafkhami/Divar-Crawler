"""ORM model for persisted dataset quality evaluation reports."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.base import BIGINT_PK, Base

JSON_TYPE = JSON().with_variant(JSONB(), "postgresql")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DataQualityReport(Base):
    """Stores aggregated data quality metrics per collection job or full dataset audit."""

    __tablename__ = "data_quality_reports"

    id: Mapped[int] = mapped_column(BIGINT_PK, primary_key=True, autoincrement=True)
    job_id: Mapped[Optional[str]] = mapped_column(
        String(64),
        ForeignKey("collection_jobs.job_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, index=True
    )
    total_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    valid_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rejected_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    missing_price_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    invalid_price_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ambiguous_currency_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    invalid_area_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_listing_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    suspicious_price_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    incomplete_location_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    incomplete_characteristics_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )

    average_quality_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    thresholds_json: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE, nullable=False, default=dict)
    summary_json: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE, nullable=False, default=dict)
