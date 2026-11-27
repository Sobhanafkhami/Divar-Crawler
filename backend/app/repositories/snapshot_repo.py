"""Append-only snapshot repository for historical listing observations."""

from __future__ import annotations

from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.crawler.pipelines.processor import ProcessedListing
from backend.app.models.listing import Listing
from backend.app.models.listing_snapshot import ListingSnapshot

TRACKED_CHAR_FIELDS = (
    "area_sqm",
    "bedrooms",
    "construction_year",
    "floor_number",
    "total_floors",
    "elevator",
    "parking",
    "storage",
    "balcony",
)


class SnapshotRepository:
    """Handles immutable historical snapshots and attribute/price diff detection."""

    async def create_initial_snapshot(
        self,
        session: AsyncSession,
        listing: Listing,
        processed: ProcessedListing,
        job_id: Optional[str],
    ) -> ListingSnapshot:
        snap = ListingSnapshot(
            listing_pk=listing.id,
            source=listing.source,
            listing_id=listing.listing_id,
            job_id=job_id,
            observed_at=processed.observed_at,
            published_at=processed.published_at,
            price_raw=processed.price_raw,
            price_amount=processed.price_amount,
            price_per_sqm=processed.price_per_sqm,
            area_sqm=processed.area_sqm,
            bedrooms=processed.bedrooms,
            construction_year=processed.construction_year,
            floor_number=processed.floor_number,
            total_floors=processed.total_floors,
            elevator=processed.elevator,
            parking=processed.parking,
            storage=processed.storage,
            balcony=processed.balcony,
            price_changed=False,
            price_delta=None,
            attributes_changed=False,
            changed_fields=[],
            quality_flags=processed.quality_flags,
            quality_score=processed.quality_score,
        )
        session.add(snap)
        return snap

    async def create_observation_snapshot(
        self,
        session: AsyncSession,
        existing_listing: Listing,
        processed: ProcessedListing,
        job_id: Optional[str],
    ) -> ListingSnapshot:
        price_changed = existing_listing.price_amount != processed.price_amount
        price_delta: Optional[int] = None
        if (
            price_changed
            and existing_listing.price_amount is not None
            and processed.price_amount is not None
        ):
            price_delta = processed.price_amount - existing_listing.price_amount

        changed_fields: list[str] = []
        if price_changed:
            changed_fields.append("price_amount")
        for field in TRACKED_CHAR_FIELDS:
            old_val = getattr(existing_listing, field)
            new_val = getattr(processed, field)
            if old_val != new_val:
                changed_fields.append(field)

        attributes_changed = any(f != "price_amount" for f in changed_fields)

        snap = ListingSnapshot(
            listing_pk=existing_listing.id,
            source=existing_listing.source,
            listing_id=existing_listing.listing_id,
            job_id=job_id,
            observed_at=processed.observed_at,
            published_at=processed.published_at,
            price_raw=processed.price_raw,
            price_amount=processed.price_amount,
            price_per_sqm=processed.price_per_sqm,
            area_sqm=processed.area_sqm,
            bedrooms=processed.bedrooms,
            construction_year=processed.construction_year,
            floor_number=processed.floor_number,
            total_floors=processed.total_floors,
            elevator=processed.elevator,
            parking=processed.parking,
            storage=processed.storage,
            balcony=processed.balcony,
            price_changed=price_changed,
            price_delta=price_delta,
            attributes_changed=attributes_changed,
            changed_fields=changed_fields,
            quality_flags=processed.quality_flags,
            quality_score=processed.quality_score,
        )
        session.add(snap)
        return snap

    async def list_for_listing(
        self, session: AsyncSession, listing_id: str, source: str = "divar"
    ) -> list[ListingSnapshot]:
        stmt = (
            select(ListingSnapshot)
            .where(
                ListingSnapshot.source == source,
                ListingSnapshot.listing_id == listing_id,
            )
            .order_by(ListingSnapshot.observed_at.desc(), ListingSnapshot.id.desc())
        )
        return list((await session.execute(stmt)).scalars().all())
