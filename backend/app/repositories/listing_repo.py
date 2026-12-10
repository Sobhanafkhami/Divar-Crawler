"""Listing repository handling transaction-safe upserts, filtering, and deduplication."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.crawler.pipelines.processor import ProcessedListing
from backend.app.crawler.pipelines.quality import evaluate_listing_quality
from backend.app.models.listing import Listing
from backend.app.repositories.snapshot_repo import SnapshotRepository


class ListingRepository:
    """Repository for CRUD, querying, deduplication, and snapshot-tracked upserts."""

    def __init__(self) -> None:
        self._snapshots = SnapshotRepository()

    async def find_duplicate_target(
        self,
        session: AsyncSession,
        source: str,
        listing_id: str,
        fingerprint: Optional[str],
    ) -> Optional[str]:
        if not fingerprint:
            return None
        stmt = (
            select(Listing.listing_id)
            .where(
                Listing.source == source,
                Listing.content_fingerprint == fingerprint,
                Listing.listing_id != listing_id,
                Listing.is_duplicate.is_(False),
            )
            .order_by(Listing.collected_at.asc())
            .limit(1)
        )
        return (await session.execute(stmt)).scalar_one_or_none()

    async def get_known_listing_ids(
        self, session: AsyncSession, source: str = "divar"
    ) -> set[str]:
        stmt = select(Listing.listing_id).where(Listing.source == source)
        rows = (await session.execute(stmt)).scalars().all()
        return set(rows)

    async def upsert_with_snapshot(
        self,
        session: AsyncSession,
        processed: ProcessedListing,
        job_id: Optional[str],
    ) -> tuple[Listing, str]:
        """Insert or update listing and append an immutable historical snapshot."""
        stmt = select(Listing).where(
            Listing.source == processed.source,
            Listing.listing_id == processed.listing_id,
        )
        existing = (await session.execute(stmt)).scalar_one_or_none()

        if existing is None:
            # Re-check near-duplicate against DB rows
            dup_target = await self.find_duplicate_target(
                session,
                processed.source,
                processed.listing_id,
                processed.content_fingerprint,
            )
            if dup_target and not processed.is_duplicate:
                qual = evaluate_listing_quality(
                    initial_flags=processed.quality_flags,
                    price_amount=processed.price_amount,
                    price_per_sqm=processed.price_per_sqm,
                    area_sqm=processed.area_sqm,
                    district=processed.district,
                    neighborhood=processed.neighborhood,
                    bedrooms=processed.bedrooms,
                    construction_year=processed.construction_year,
                    floor_number=processed.floor_number,
                    is_duplicate=True,
                )
                processed.is_duplicate = True
                processed.duplicate_of_listing_id = dup_target
                processed.quality_flags = qual.quality_flags
                processed.quality_score = qual.quality_score
                processed.is_valid = qual.is_valid
                processed.is_outlier = qual.is_outlier

            listing = Listing(
                listing_id=processed.listing_id,
                source=processed.source,
                source_url=processed.source_url,
                category=processed.category,
                title=processed.title,
                published_at_raw=processed.published_at_raw,
                published_at=processed.published_at,
                collected_at=processed.observed_at,
                last_seen_at=processed.observed_at,
                country=processed.country,
                province=processed.province,
                city=processed.city,
                district=processed.district,
                district_number=processed.district_number,
                neighborhood_raw=processed.neighborhood_raw,
                neighborhood=processed.neighborhood,
                neighborhood_id=processed.neighborhood_id,
                latitude=processed.latitude,
                longitude=processed.longitude,
                geo_precision=processed.geo_precision,
                geo_radius_m=processed.geo_radius_m,
                property_type=processed.property_type,
                area_raw=processed.area_raw,
                area_sqm=processed.area_sqm,
                bedrooms_raw=processed.bedrooms_raw,
                bedrooms=processed.bedrooms,
                construction_year_raw=processed.construction_year_raw,
                construction_year=processed.construction_year,
                floor_raw=processed.floor_raw,
                floor_number=processed.floor_number,
                total_floors=processed.total_floors,
                elevator=processed.elevator,
                parking=processed.parking,
                storage=processed.storage,
                balcony=processed.balcony,
                price_raw=processed.price_raw,
                price_amount=processed.price_amount,
                price_currency=processed.price_currency,
                price_unit=processed.price_unit,
                price_per_sqm_raw=processed.price_per_sqm_raw,
                price_per_sqm=processed.price_per_sqm,
                price_type=processed.price_type,
                description=processed.description,
                description_length=processed.description_length,
                normalized_description=processed.normalized_description,
                quality_flags=processed.quality_flags,
                quality_score=processed.quality_score,
                is_valid=processed.is_valid,
                is_outlier=processed.is_outlier,
                is_duplicate=processed.is_duplicate,
                duplicate_of_listing_id=processed.duplicate_of_listing_id,
                content_fingerprint=processed.content_fingerprint,
                observation_count=1,
                last_job_id=job_id,
                raw_payload=processed.raw_payload,
            )
            session.add(listing)
            await session.flush()
            await self._snapshots.create_initial_snapshot(session, listing, processed, job_id)
            await session.commit()
            outcome = "saved" if processed.is_valid else "rejected"
            return listing, outcome

        # Existing listing re-observed: preserve collected_at and append snapshot
        await self._snapshots.create_observation_snapshot(
            session, existing, processed, job_id
        )

        existing.source_url = processed.source_url
        existing.title = processed.title or existing.title
        existing.published_at_raw = processed.published_at_raw or existing.published_at_raw
        existing.published_at = processed.published_at or existing.published_at
        existing.last_seen_at = processed.observed_at
        existing.district = processed.district
        existing.district_number = processed.district_number
        existing.neighborhood_raw = processed.neighborhood_raw
        existing.neighborhood = processed.neighborhood
        existing.neighborhood_id = processed.neighborhood_id
        existing.latitude = processed.latitude
        existing.longitude = processed.longitude
        existing.geo_precision = processed.geo_precision
        existing.geo_radius_m = processed.geo_radius_m
        existing.area_raw = processed.area_raw
        existing.area_sqm = processed.area_sqm
        existing.bedrooms_raw = processed.bedrooms_raw
        existing.bedrooms = processed.bedrooms
        existing.construction_year_raw = processed.construction_year_raw
        existing.construction_year = processed.construction_year
        existing.floor_raw = processed.floor_raw
        existing.floor_number = processed.floor_number
        existing.total_floors = processed.total_floors
        existing.elevator = processed.elevator
        existing.parking = processed.parking
        existing.storage = processed.storage
        existing.balcony = processed.balcony
        existing.price_raw = processed.price_raw
        existing.price_amount = processed.price_amount
        existing.price_currency = processed.price_currency
        existing.price_unit = processed.price_unit
        existing.price_per_sqm_raw = processed.price_per_sqm_raw
        existing.price_per_sqm = processed.price_per_sqm
        existing.price_type = processed.price_type
        existing.description = processed.description
        existing.description_length = processed.description_length
        existing.normalized_description = processed.normalized_description
        existing.quality_flags = processed.quality_flags
        existing.quality_score = processed.quality_score
        existing.is_valid = processed.is_valid
        existing.is_outlier = processed.is_outlier
        existing.content_fingerprint = processed.content_fingerprint
        existing.observation_count = (existing.observation_count or 1) + 1
        existing.last_job_id = job_id
        existing.raw_payload = processed.raw_payload

        await session.commit()
        return existing, "updated"

    async def get_by_listing_id(
        self, session: AsyncSession, listing_id: str, source: str = "divar"
    ) -> Optional[Listing]:
        stmt = select(Listing).where(
            Listing.source == source,
            Listing.listing_id == listing_id,
        )
        return (await session.execute(stmt)).scalar_one_or_none()

    async def update_contact_info(
        self,
        session: AsyncSession,
        listing_id: str,
        *,
        source: str = "divar",
        contact_phone: Optional[str],
        contact_status: str,
        fetched_at: datetime,
    ) -> Optional[Listing]:
        """Persist authenticated contact phone/status onto an existing listing."""
        listing = await self.get_by_listing_id(session, listing_id, source=source)
        if listing is None:
            return None
        if contact_phone:
            listing.contact_phone = contact_phone
        listing.contact_status = contact_status
        listing.contact_fetched_at = fetched_at
        await session.commit()
        await session.refresh(listing)
        return listing

    async def query_listings(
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
    ) -> tuple[list[Listing], int]:
        conditions = []
        if search:
            like = f"%{search.strip()}%"
            conditions.append(
                (Listing.title.ilike(like))
                | (Listing.neighborhood.ilike(like))
                | (Listing.listing_id.ilike(like))
                | (Listing.contact_phone.ilike(like))
            )
        if district:
            conditions.append(Listing.district == district)
        if neighborhood:
            conditions.append(
                (Listing.neighborhood == neighborhood)
                | (Listing.neighborhood.ilike(f"%{neighborhood}%"))
            )
        if property_type:
            conditions.append(Listing.property_type == property_type)
        if min_price is not None:
            conditions.append(Listing.price_amount >= min_price)
        if max_price is not None:
            conditions.append(Listing.price_amount <= max_price)
        if min_area is not None:
            conditions.append(Listing.area_sqm >= min_area)
        if max_area is not None:
            conditions.append(Listing.area_sqm <= max_area)
        if bedrooms is not None:
            conditions.append(Listing.bedrooms == bedrooms)
        if min_year is not None:
            conditions.append(Listing.construction_year >= min_year)
        if max_year is not None:
            conditions.append(Listing.construction_year <= max_year)
        if date_from is not None:
            conditions.append(Listing.collected_at >= date_from)
        if date_to is not None:
            conditions.append(Listing.collected_at <= date_to)
        if is_valid is not None:
            conditions.append(Listing.is_valid.is_(is_valid))
        if has_phone is True:
            conditions.append(Listing.contact_phone.is_not(None))
            conditions.append(Listing.contact_phone != "")
        elif has_phone is False:
            conditions.append((Listing.contact_phone.is_(None)) | (Listing.contact_phone == ""))
        if min_quality_score is not None:
            conditions.append(Listing.quality_score >= min_quality_score)

        stmt = select(Listing)
        if conditions:
            stmt = stmt.where(and_(*conditions))

        sort_columns = {
            "collected_at": Listing.collected_at,
            "last_seen_at": Listing.last_seen_at,
            "price_amount": Listing.price_amount,
            "area_sqm": Listing.area_sqm,
            "quality_score": Listing.quality_score,
            "published_at": Listing.published_at,
        }
        col = sort_columns.get(sort_by, Listing.collected_at)
        stmt = stmt.order_by(col.asc() if sort_order.lower() == "asc" else col.desc(), Listing.id.desc())

        if quality_flag:
            # Portable JSON array containment check across PostgreSQL JSONB and SQLite JSON
            all_rows = list((await session.execute(stmt)).scalars().all())
            filtered = [r for r in all_rows if quality_flag in (r.quality_flags or [])]
            total = len(filtered)
            start = (page - 1) * page_size
            return filtered[start : start + page_size], total

        count_stmt = select(func.count()).select_from(Listing)
        if conditions:
            count_stmt = count_stmt.where(and_(*conditions))
        total = int((await session.execute(count_stmt)).scalar_one() or 0)

        paged = stmt.offset((page - 1) * page_size).limit(page_size)
        rows = list((await session.execute(paged)).scalars().all())
        return rows, total

    async def query_contact_queue_candidates(
        self,
        session: AsyncSession,
        *,
        source: str = "divar",
        search: Optional[str] = None,
        district: Optional[str] = None,
        neighborhood: Optional[str] = None,
        min_price: Optional[int] = None,
        max_price: Optional[int] = None,
        min_area: Optional[float] = None,
        max_area: Optional[float] = None,
        bedrooms: Optional[int] = None,
        is_valid: Optional[bool] = None,
        skip_unavailable: bool = True,
        limit: int = 25,
    ) -> tuple[list[Listing], int]:
        """Return newest listings without a saved contact_phone matching optional filters."""
        conditions = [
            Listing.source == source,
            (Listing.contact_phone.is_(None)) | (Listing.contact_phone == ""),
        ]
        if skip_unavailable:
            conditions.append(
                (Listing.contact_status.is_(None))
                | (Listing.contact_status.notin_(["chat_only", "hidden", "not_found", "unavailable"]))
            )
        if search:
            like = f"%{search.strip()}%"
            conditions.append(
                (Listing.title.ilike(like))
                | (Listing.neighborhood.ilike(like))
                | (Listing.listing_id.ilike(like))
            )
        if district:
            conditions.append(Listing.district == district)
        if neighborhood:
            conditions.append(
                (Listing.neighborhood == neighborhood)
                | (Listing.neighborhood.ilike(f"%{neighborhood}%"))
            )
        if min_price is not None:
            conditions.append(Listing.price_amount >= min_price)
        if max_price is not None:
            conditions.append(Listing.price_amount <= max_price)
        if min_area is not None:
            conditions.append(Listing.area_sqm >= min_area)
        if max_area is not None:
            conditions.append(Listing.area_sqm <= max_area)
        if bedrooms is not None:
            conditions.append(Listing.bedrooms == bedrooms)
        if is_valid is not None:
            conditions.append(Listing.is_valid.is_(is_valid))

        where_clause = and_(*conditions)
        total = int(
            (await session.execute(select(func.count()).select_from(Listing).where(where_clause))).scalar_one()
            or 0
        )
        stmt = (
            select(Listing)
            .where(where_clause)
            .order_by(Listing.collected_at.desc(), Listing.id.desc())
            .limit(max(1, int(limit)))
        )
        rows = list((await session.execute(stmt)).scalars().all())
        return rows, total
