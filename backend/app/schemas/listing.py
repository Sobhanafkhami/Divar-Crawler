"""Pydantic schemas for real estate listings and historical snapshots."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field

from backend.app.schemas.common import ORMModel


class ListingSnapshotRead(ORMModel):
    """Historical point-in-time observation of a listing."""

    id: int
    listing_id: str
    job_id: Optional[str] = None
    observed_at: datetime
    published_at: Optional[datetime] = None
    price_raw: Optional[str] = None
    price_amount: Optional[int] = None
    price_per_sqm: Optional[int] = None
    area_sqm: Optional[float] = None
    bedrooms: Optional[int] = None
    construction_year: Optional[int] = None
    floor_number: Optional[int] = None
    total_floors: Optional[int] = None
    elevator: Optional[bool] = None
    parking: Optional[bool] = None
    storage: Optional[bool] = None
    balcony: Optional[bool] = None
    price_changed: bool
    price_delta: Optional[int] = None
    attributes_changed: bool
    changed_fields: list[str] = Field(default_factory=list)
    quality_flags: list[str] = Field(default_factory=list)
    quality_score: float


class ListingSummaryRead(ORMModel):
    """Listing fields displayed in explorer tables and lists."""

    listing_id: str
    source: str
    source_url: str
    category: str
    title: Optional[str] = None
    published_at: Optional[datetime] = None
    collected_at: datetime
    last_seen_at: datetime
    city: str
    district: Optional[str] = None
    district_number: Optional[int] = None
    neighborhood_raw: Optional[str] = None
    neighborhood: Optional[str] = None
    property_type: str
    area_sqm: Optional[float] = None
    bedrooms: Optional[int] = None
    construction_year: Optional[int] = None
    floor_number: Optional[int] = None
    total_floors: Optional[int] = None
    elevator: Optional[bool] = None
    parking: Optional[bool] = None
    storage: Optional[bool] = None
    balcony: Optional[bool] = None
    price_raw: Optional[str] = None
    price_amount: Optional[int] = None
    price_currency: Optional[str] = None
    price_unit: Optional[str] = None
    price_per_sqm: Optional[int] = None
    price_type: Optional[str] = None
    quality_flags: list[str] = Field(default_factory=list)
    quality_score: float
    is_valid: bool
    is_outlier: bool
    is_duplicate: bool
    observation_count: int
    contact_phone: Optional[str] = None
    contact_status: Optional[str] = None
    contact_fetched_at: Optional[datetime] = None


class ListingDetailRead(ListingSummaryRead):
    """Complete listing inspection view including raw fields, description, and geo."""

    published_at_raw: Optional[str] = None
    country: str
    province: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    geo_precision: Optional[str] = None
    geo_radius_m: Optional[int] = None
    area_raw: Optional[str] = None
    bedrooms_raw: Optional[str] = None
    construction_year_raw: Optional[str] = None
    floor_raw: Optional[str] = None
    price_per_sqm_raw: Optional[str] = None
    description: Optional[str] = None
    description_length: Optional[int] = None
    normalized_description: Optional[str] = None
    duplicate_of_listing_id: Optional[str] = None
    content_fingerprint: Optional[str] = None
    last_job_id: Optional[str] = None
    raw_payload: Optional[dict[str, Any]] = None


class ListingDetailResponse(BaseModel):
    listing: ListingDetailRead
    snapshots: list[ListingSnapshotRead]


class ListingListResponse(BaseModel):
    items: list[ListingSummaryRead]
    total: int
    page: int
    page_size: int
    total_pages: int
