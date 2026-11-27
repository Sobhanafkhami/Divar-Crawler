"""Pydantic schemas for dashboard statistics and aggregations."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class TimeSeriesPoint(BaseModel):
    date: str
    count: int


class HistogramBucket(BaseModel):
    bucket: str
    count: int


class DistrictStat(BaseModel):
    district: str
    count: int
    avg_price_per_sqm: Optional[int] = None


class QualityDistributionItem(BaseModel):
    category: str
    count: int


class StatisticsResponse(BaseModel):
    total_listings: int
    valid_listings: int
    rejected_listings: int
    collection_jobs_count: int
    active_status: str
    latest_collection_time: Optional[datetime] = None
    average_price_amount: Optional[int] = None
    average_price_per_sqm: Optional[int] = None
    covered_neighborhoods_count: int
    listings_over_time: list[TimeSeriesPoint]
    price_distribution: list[HistogramBucket]
    listings_by_district: list[DistrictStat]
    data_quality_distribution: list[QualityDistributionItem]
