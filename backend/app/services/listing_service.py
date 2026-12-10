"""Listing retrieval and detail service."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.exceptions import ResourceNotFoundError
from backend.app.repositories.listing_repo import ListingRepository
from backend.app.repositories.snapshot_repo import SnapshotRepository


class ListingService:
    """Service layer for querying listings and their historical snapshot timelines."""

    def __init__(self) -> None:
        self.listing_repo = ListingRepository()
        self.snapshot_repo = SnapshotRepository()

    async def list_listings(
        self,
        session: AsyncSession,
        *,
        search: Optional[str] = None,
        district: Optional[str] = None,
        neighborhood: Optional[str] = None,
        property_type: Optional[str] = None,
        min_price: Optional[int] = None,
        max_price: Optional[int] = None,
        min_area: Optional[float] = None,
        max_area: Optional[float] = None,
        bedrooms: Optional[int] = None,
        min_year: Optional[int] = None,
        max_year: Optional[int] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        is_valid: Optional[bool] = None,
        has_phone: Optional[bool] = None,
        min_quality_score: Optional[float] = None,
        quality_flag: Optional[str] = None,
        page: int = 1,
        page_size: int = 25,
        sort_by: str = "collected_at",
        sort_order: str = "desc",
    ) -> dict:
        items, total = await self.listing_repo.query_listings(
            session,
            search=search,
            district=district,
            neighborhood=neighborhood,
            property_type=property_type,
            min_price=min_price,
            max_price=max_price,
            min_area=min_area,
            max_area=max_area,
            bedrooms=bedrooms,
            min_year=min_year,
            max_year=max_year,
            date_from=date_from,
            date_to=date_to,
            is_valid=is_valid,
            has_phone=has_phone,
            min_quality_score=min_quality_score,
            quality_flag=quality_flag,
            page=page,
            page_size=page_size,
            sort_by=sort_by,
            sort_order=sort_order,
        )
        return {
            "items": items,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": max(1, (total + page_size - 1) // page_size),
        }

    async def get_listing_detail(
        self, session: AsyncSession, listing_id: str, source: str = "divar"
    ) -> dict:
        listing = await self.listing_repo.get_by_listing_id(session, listing_id, source=source)
        if listing is None:
            raise ResourceNotFoundError(f"Listing '{listing_id}' not found.")
        snapshots = await self.snapshot_repo.list_for_listing(session, listing_id, source=source)
        return {"listing": listing, "snapshots": snapshots}
