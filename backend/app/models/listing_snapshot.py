"""ORM model for append-only historical listing snapshots."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database.base import BIGINT_PK, Base

if TYPE_CHECKING:
    from backend.app.models.listing import Listing

JSON_TYPE = JSON().with_variant(JSONB(), "postgresql")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ListingSnapshot(Base):
    """Preserves immutable point-in-time observations of each listing across runs."""

    __tablename__ = "listing_snapshots"
    __table_args__ = (
        Index("ix_snapshots_source_listing_observed", "source", "listing_id", "observed_at"),
    )

    id: Mapped[int] = mapped_column(BIGINT_PK, primary_key=True, autoincrement=True)
    listing_pk: Mapped[int] = mapped_column(
        BIGINT_PK,
        ForeignKey("listings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source: Mapped[str] = mapped_column(String(50), nullable=False)
    listing_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    job_id: Mapped[Optional[str]] = mapped_column(
        String(64),
        ForeignKey("collection_jobs.job_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, index=True
    )
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Tracked snapshot fields
    price_raw: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    price_amount: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    price_per_sqm: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    area_sqm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    bedrooms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    construction_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    floor_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    total_floors: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    elevator: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    parking: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    storage: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    balcony: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)

    # Diff tracking against prior snapshot
    price_changed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    price_delta: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    attributes_changed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    changed_fields: Mapped[list[str]] = mapped_column(JSON_TYPE, nullable=False, default=list)
    quality_flags: Mapped[list[str]] = mapped_column(JSON_TYPE, nullable=False, default=list)
    quality_score: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)

    listing: Mapped["Listing"] = relationship("Listing", back_populates="snapshots")
