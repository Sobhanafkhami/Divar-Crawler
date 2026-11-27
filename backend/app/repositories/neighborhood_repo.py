"""Neighborhood reference repository with listing coverage aggregates."""

from __future__ import annotations

from typing import Optional

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models.listing import Listing
from backend.app.models.neighborhood import Neighborhood


class NeighborhoodRepository:
    """Queries Tehran neighborhoods and associated collected statistics."""

    async def list_all(self, session: AsyncSession) -> list[Neighborhood]:
        stmt = select(Neighborhood).order_by(
            Neighborhood.district_number.asc().nullslast(),
            Neighborhood.normalized_name.asc(),
        )
        return list((await session.execute(stmt)).scalars().all())

    async def query_with_stats(
        self,
        session: AsyncSession,
        *,
        district: Optional[str] = None,
        search: Optional[str] = None,
        only_with_listings: bool = False,
    ) -> list[dict]:
        conditions = []
        if district:
            conditions.append(Neighborhood.district == district)
        if search:
            like = f"%{search.strip()}%"
            conditions.append(
                (Neighborhood.normalized_name.ilike(like))
                | (Neighborhood.original_name.ilike(like))
                | (Neighborhood.slug.ilike(like))
            )

        agg_sub = (
            select(
                Listing.neighborhood_id.label("nb_id"),
                func.count(Listing.id).label("listing_count"),
                func.avg(Listing.price_per_sqm).label("avg_price_per_sqm"),
            )
            .where(Listing.neighborhood_id.is_not(None))
            .group_by(Listing.neighborhood_id)
            .subquery()
        )

        stmt = (
            select(
                Neighborhood,
                func.coalesce(agg_sub.c.listing_count, 0).label("listing_count"),
                agg_sub.c.avg_price_per_sqm,
            )
            .outerjoin(agg_sub, Neighborhood.id == agg_sub.c.nb_id)
            .order_by(
                func.coalesce(agg_sub.c.listing_count, 0).desc(),
                Neighborhood.district_number.asc().nullslast(),
                Neighborhood.normalized_name.asc(),
            )
        )
        if conditions:
            stmt = stmt.where(and_(*conditions))
        if only_with_listings:
            stmt = stmt.where(func.coalesce(agg_sub.c.listing_count, 0) > 0)

        rows = (await session.execute(stmt)).all()
        result: list[dict] = []
        for nb, cnt, avg_ppsqm in rows:
            result.append(
                {
                    "id": nb.id,
                    "city": nb.city,
                    "district": nb.district,
                    "district_number": nb.district_number,
                    "original_name": nb.original_name,
                    "normalized_name": nb.normalized_name,
                    "slug": nb.slug,
                    "listing_count": int(cnt or 0),
                    "avg_price_per_sqm": int(round(avg_ppsqm)) if avg_ppsqm is not None else None,
                }
            )
        return result
