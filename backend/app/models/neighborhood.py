"""ORM model for Tehran neighborhoods and municipal districts."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import DateTime, Float, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.base import BIGINT_PK, Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Neighborhood(Base):
    """Canonical neighborhood reference table linking Divar slugs to Tehran districts."""

    __tablename__ = "neighborhoods"
    __table_args__ = (
        UniqueConstraint("city", "slug", name="uq_neighborhood_city_slug"),
        Index("ix_neighborhoods_district_name", "district", "normalized_name"),
    )

    id: Mapped[int] = mapped_column(BIGINT_PK, primary_key=True, autoincrement=True)
    country: Mapped[str] = mapped_column(String(60), nullable=False, default="IR")
    province: Mapped[str] = mapped_column(String(80), nullable=False, default="تهران")
    city: Mapped[str] = mapped_column(String(80), nullable=False, default="تهران", index=True)
    district: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    district_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    original_name: Mapped[str] = mapped_column(String(160), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    second_slug: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    divar_place_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
