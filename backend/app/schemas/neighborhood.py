"""Pydantic schemas for Tehran neighborhoods and districts."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class NeighborhoodRead(BaseModel):
    id: int
    city: str
    district: Optional[str] = None
    district_number: Optional[int] = None
    original_name: str
    normalized_name: str
    slug: str
    listing_count: int = 0
    avg_price_per_sqm: Optional[int] = None


class NeighborhoodListResponse(BaseModel):
    items: list[NeighborhoodRead]
    total: int
