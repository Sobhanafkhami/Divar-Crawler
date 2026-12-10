"""ORM model for normalized and raw real estate property listings."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Optional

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
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database.base import BIGINT_PK, Base

if TYPE_CHECKING:
    from backend.app.models.listing_snapshot import ListingSnapshot

JSON_TYPE = JSON().with_variant(JSONB(), "postgresql")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Listing(Base):
    """Stores both raw and normalized attributes for each unique source listing."""

    __tablename__ = "listings"
    __table_args__ = (
        UniqueConstraint("source", "listing_id", name="uq_listings_source_listing_id"),
        Index("ix_listings_district_neighborhood", "district", "neighborhood"),
        Index("ix_listings_price_area", "price_amount", "area_sqm"),
        Index("ix_listings_collected_last_seen", "collected_at", "last_seen_at"),
        Index("ix_listings_valid_quality", "is_valid", "quality_score"),
        Index("ix_listings_category_city", "category", "city"),
    )

    id: Mapped[int] = mapped_column(BIGINT_PK, primary_key=True, autoincrement=True)

    # A. Listing Identification
    listing_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    source: Mapped[str] = mapped_column(
        String(50),
        ForeignKey("sources.code", ondelete="RESTRICT"),
        nullable=False,
        default="divar",
        index=True,
    )
    source_url: Mapped[str] = mapped_column(String(512), nullable=False)
    category: Mapped[str] = mapped_column(
        String(64), nullable=False, default="apartment_sell", index=True
    )
    title: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    published_at_raw: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    published_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    collected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, index=True
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, index=True
    )

    # B. Geographic Information
    country: Mapped[str] = mapped_column(String(60), nullable=False, default="IR")
    province: Mapped[str] = mapped_column(String(80), nullable=False, default="تهران")
    city: Mapped[str] = mapped_column(String(80), nullable=False, default="تهران", index=True)
    district: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    district_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    neighborhood_raw: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    neighborhood: Mapped[Optional[str]] = mapped_column(String(160), nullable=True, index=True)
    neighborhood_id: Mapped[Optional[int]] = mapped_column(
        BIGINT_PK,
        ForeignKey("neighborhoods.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    geo_precision: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    geo_radius_m: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # C. Property Characteristics (nullable, never inferred)
    property_type: Mapped[str] = mapped_column(String(64), nullable=False, default="apartment")
    area_raw: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    area_sqm: Mapped[Optional[float]] = mapped_column(Float, nullable=True, index=True)
    bedrooms_raw: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    bedrooms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    construction_year_raw: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    construction_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    floor_raw: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    floor_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    total_floors: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    elevator: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    parking: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    storage: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    balcony: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)

    # D. Pricing Information (raw and normalized strictly separate)
    price_raw: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    price_amount: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True, index=True)
    price_currency: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    price_unit: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    price_per_sqm_raw: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    price_per_sqm: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True, index=True)
    price_type: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)

    # E. Listing Description (sanitized against PII)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    description_length: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    normalized_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # F. Authenticated Seller Contact (opt-in, strictly rate-limited & count-capped)
    contact_phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)
    contact_status: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    contact_fetched_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Quality, Deduplication & Tracking
    quality_flags: Mapped[list[str]] = mapped_column(JSON_TYPE, nullable=False, default=list)
    quality_score: Mapped[float] = mapped_column(Float, nullable=False, default=1.0, index=True)
    is_valid: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    is_outlier: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    is_duplicate: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    duplicate_of_listing_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    content_fingerprint: Mapped[Optional[str]] = mapped_column(
        String(64), nullable=True, index=True
    )
    observation_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    last_job_id: Mapped[Optional[str]] = mapped_column(
        String(64),
        ForeignKey("collection_jobs.job_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    raw_payload: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON_TYPE, nullable=True)

    snapshots: Mapped[list["ListingSnapshot"]] = relationship(
        "ListingSnapshot",
        back_populates="listing",
        cascade="all, delete-orphan",
        order_by="ListingSnapshot.observed_at.desc()",
    )
