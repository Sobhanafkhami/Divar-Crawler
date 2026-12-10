"""Listings query and historical snapshot detail REST endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.deps import get_divar_auth_service
from backend.app.core.security import verify_api_key
from backend.app.database.session import get_db
from backend.app.schemas.divar_auth import ListingContactFetchResponse
from backend.app.schemas.listing import ListingDetailResponse, ListingListResponse
from backend.app.services.divar_auth_service import DivarAuthService
from backend.app.services.listing_service import ListingService

router = APIRouter(
    prefix="/listings",
    tags=["Listings"],
    dependencies=[Depends(verify_api_key)],
)


@router.get("", response_model=ListingListResponse)
async def list_listings(
    search: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    neighborhood: Optional[str] = Query(default=None),
    property_type: Optional[str] = Query(default=None),
    min_price: Optional[int] = Query(default=None, ge=0),
    max_price: Optional[int] = Query(default=None, ge=0),
    min_area: Optional[float] = Query(default=None, ge=0),
    max_area: Optional[float] = Query(default=None, ge=0),
    bedrooms: Optional[int] = Query(default=None, ge=0),
    min_year: Optional[int] = Query(default=None, ge=1300),
    max_year: Optional[int] = Query(default=None, le=1450),
    date_from: Optional[datetime] = Query(default=None),
    date_to: Optional[datetime] = Query(default=None),
    is_valid: Optional[bool] = Query(default=None),
    has_phone: Optional[bool] = Query(default=None),
    min_quality_score: Optional[float] = Query(default=None, ge=0.0, le=1.0),
    quality_flag: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    sort_by: str = Query(default="collected_at"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    db: AsyncSession = Depends(get_db),
) -> ListingListResponse:
    res = await ListingService().list_listings(
        db,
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
    return ListingListResponse(**res)


@router.get("/{listing_id}", response_model=ListingDetailResponse)
async def get_listing_detail(
    listing_id: str,
    source: str = Query(default="divar"),
    db: AsyncSession = Depends(get_db),
) -> ListingDetailResponse:
    res = await ListingService().get_listing_detail(db, listing_id, source=source)
    return ListingDetailResponse(**res)


@router.post("/{listing_id}/fetch-contact", response_model=ListingContactFetchResponse)
async def fetch_listing_contact(
    listing_id: str,
    source: str = Query(default="divar"),
    force_refresh: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
    auth_service: DivarAuthService = Depends(get_divar_auth_service),
) -> ListingContactFetchResponse:
    res = await auth_service.fetch_contact_for_listing(
        db,
        listing_id,
        source=source,
        force_refresh=force_refresh,
    )
    return ListingContactFetchResponse(**res)
