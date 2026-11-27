"""Pydantic schemas for data quality metrics and persisted reports."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel

from backend.app.schemas.common import ORMModel
from backend.app.schemas.listing import ListingSummaryRead


class DataQualityReportRead(ORMModel):
    id: int
    job_id: Optional[str] = None
    generated_at: datetime
    total_records: int
    valid_records: int
    rejected_records: int
    missing_price_count: int
    invalid_price_count: int
    ambiguous_currency_count: int
    invalid_area_count: int
    duplicate_listing_count: int
    suspicious_price_count: int
    incomplete_location_count: int
    incomplete_characteristics_count: int
    average_quality_score: float
    thresholds_json: dict[str, Any]
    summary_json: dict[str, Any]


class DataQualitySummary(BaseModel):
    total_records: int
    valid_records: int
    rejected_records: int
    missing_price_count: int
    invalid_price_count: int
    ambiguous_currency_count: int
    invalid_area_count: int
    duplicate_listing_count: int
    suspicious_price_count: int
    incomplete_location_count: int
    incomplete_characteristics_count: int
    price_per_sqm_mismatch_count: int
    average_quality_score: float
    flag_breakdown: dict[str, int]


class DataQualityResponse(BaseModel):
    live_summary: DataQualitySummary
    latest_report: Optional[DataQualityReportRead] = None
    flagged_listings: list[ListingSummaryRead]
    flagged_total: int
