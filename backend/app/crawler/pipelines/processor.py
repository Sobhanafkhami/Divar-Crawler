"""End-to-end 10-stage listing normalization and validation processor."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional

from backend.app.core.config import Settings, get_settings
from backend.app.crawler.base import RawListingRecord
from backend.app.crawler.pipelines.area import (
    parse_area,
    parse_construction_year,
    parse_floor,
)
from backend.app.crawler.pipelines.dedup import compute_content_fingerprint
from backend.app.crawler.pipelines.location import LocationResolver
from backend.app.crawler.pipelines.persian import normalize_persian_text, parse_bedrooms
from backend.app.crawler.pipelines.price import parse_price_string
from backend.app.crawler.pipelines.quality import evaluate_listing_quality
from backend.app.crawler.pipelines.sanitizer import sanitize_description


@dataclass
class ProcessedListing:
    """Normalized + validated listing ready for repository persistence."""

    listing_id: str
    source: str
    source_url: str
    category: str
    title: Optional[str]
    published_at_raw: Optional[str]
    published_at: Optional[datetime]
    observed_at: datetime

    country: str
    province: str
    city: str
    district: Optional[str]
    district_number: Optional[int]
    neighborhood_raw: Optional[str]
    neighborhood: Optional[str]
    neighborhood_id: Optional[int]
    latitude: Optional[float]
    longitude: Optional[float]
    geo_precision: Optional[str]
    geo_radius_m: Optional[int]

    property_type: str
    area_raw: Optional[str]
    area_sqm: Optional[float]
    bedrooms_raw: Optional[str]
    bedrooms: Optional[int]
    construction_year_raw: Optional[str]
    construction_year: Optional[int]
    floor_raw: Optional[str]
    floor_number: Optional[int]
    total_floors: Optional[int]
    elevator: Optional[bool]
    parking: Optional[bool]
    storage: Optional[bool]
    balcony: Optional[bool]

    price_raw: Optional[str]
    price_amount: Optional[int]
    price_currency: Optional[str]
    price_unit: Optional[str]
    price_per_sqm_raw: Optional[str]
    price_per_sqm: Optional[int]
    price_type: Optional[str]

    description: Optional[str]
    description_length: Optional[int]
    normalized_description: Optional[str]

    quality_flags: list[str]
    quality_score: float
    is_valid: bool
    is_outlier: bool
    is_duplicate: bool
    duplicate_of_listing_id: Optional[str]
    content_fingerprint: Optional[str]
    raw_payload: dict[str, Any]


class ListingProcessor:
    """Runs all 10 normalization, deduplication, and quality stages on a RawListingRecord."""

    def __init__(
        self,
        location_resolver: Optional[LocationResolver] = None,
        settings: Optional[Settings] = None,
    ) -> None:
        self.location_resolver = location_resolver or LocationResolver()
        self.settings = settings or get_settings()

    def process(
        self,
        raw: RawListingRecord,
        *,
        observed_at: Optional[datetime] = None,
        duplicate_of_listing_id: Optional[str] = None,
    ) -> ProcessedListing:
        obs_time = observed_at or datetime.now(timezone.utc)
        norm_title = normalize_persian_text(raw.title) if raw.title else None

        loc = self.location_resolver.resolve(
            city=raw.city,
            neighborhood_raw=raw.neighborhood_raw,
            neighborhood_slug=raw.neighborhood_slug,
        )

        area_sqm, area_flags = parse_area(
            raw.area_raw,
            min_sqm=self.settings.MIN_VALID_AREA_SQM,
            max_sqm=self.settings.MAX_VALID_AREA_SQM,
        )
        bedrooms = parse_bedrooms(raw.bedrooms_raw)
        construction_year = parse_construction_year(
            raw.construction_year_raw,
            min_year=self.settings.MIN_VALID_CONSTRUCTION_YEAR,
            max_year=self.settings.MAX_VALID_CONSTRUCTION_YEAR,
        )
        floor_number, total_floors = parse_floor(raw.floor_raw)

        price_res = parse_price_string(
            raw.price_raw,
            raw_price_per_sqm=raw.price_per_sqm_raw,
            area_sqm=area_sqm,
        )

        sanitized_desc, desc_len, norm_desc = sanitize_description(raw.description)

        fingerprint = compute_content_fingerprint(
            neighborhood=loc.neighborhood or loc.neighborhood_raw,
            area_sqm=area_sqm,
            bedrooms=bedrooms,
            construction_year=construction_year,
            floor_number=floor_number,
            price_amount=price_res.price_amount,
        )

        is_dup = duplicate_of_listing_id is not None and duplicate_of_listing_id != raw.listing_id
        combined_flags = area_flags + price_res.flags

        qual = evaluate_listing_quality(
            initial_flags=combined_flags,
            price_amount=price_res.price_amount,
            price_per_sqm=price_res.price_per_sqm,
            area_sqm=area_sqm,
            district=loc.district,
            neighborhood=loc.neighborhood,
            bedrooms=bedrooms,
            construction_year=construction_year,
            floor_number=floor_number,
            is_duplicate=is_dup,
            settings=self.settings,
        )

        return ProcessedListing(
            listing_id=raw.listing_id,
            source=raw.source,
            source_url=raw.source_url,
            category=raw.category,
            title=norm_title,
            published_at_raw=raw.published_at_raw,
            published_at=raw.published_at,
            observed_at=obs_time,
            country=loc.country,
            province=loc.province,
            city=loc.city,
            district=loc.district,
            district_number=loc.district_number,
            neighborhood_raw=loc.neighborhood_raw,
            neighborhood=loc.neighborhood,
            neighborhood_id=loc.neighborhood_id,
            latitude=raw.latitude,
            longitude=raw.longitude,
            geo_precision=raw.geo_precision,
            geo_radius_m=raw.geo_radius_m,
            property_type=raw.property_type,
            area_raw=raw.area_raw,
            area_sqm=area_sqm,
            bedrooms_raw=raw.bedrooms_raw,
            bedrooms=bedrooms,
            construction_year_raw=raw.construction_year_raw,
            construction_year=construction_year,
            floor_raw=raw.floor_raw,
            floor_number=floor_number,
            total_floors=total_floors,
            elevator=raw.elevator,
            parking=raw.parking,
            storage=raw.storage,
            balcony=raw.balcony,
            price_raw=price_res.price_raw,
            price_amount=price_res.price_amount,
            price_currency=price_res.price_currency,
            price_unit=price_res.price_unit,
            price_per_sqm_raw=price_res.price_per_sqm_raw,
            price_per_sqm=price_res.price_per_sqm,
            price_type=price_res.price_type,
            description=sanitized_desc,
            description_length=desc_len,
            normalized_description=norm_desc,
            quality_flags=qual.quality_flags,
            quality_score=qual.quality_score,
            is_valid=qual.is_valid,
            is_outlier=qual.is_outlier,
            is_duplicate=is_dup,
            duplicate_of_listing_id=duplicate_of_listing_id if is_dup else None,
            content_fingerprint=fingerprint,
            raw_payload=raw.raw_payload,
        )
