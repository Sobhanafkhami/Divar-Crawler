"""Statistics aggregation service feeding Dashboard KPIs and charts."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models.collection_job import CollectionJob
from backend.app.models.listing import Listing


class StatisticsService:
    """Computes aggregated KPIs, time series, histograms, and district distributions."""

    async def get_dashboard_statistics(
        self, session: AsyncSession, active_worker_status: Optional[str] = None
    ) -> dict:
        listings = list((await session.execute(select(Listing))).scalars().all())
        jobs_count = int(
            (await session.execute(select(func.count()).select_from(CollectionJob))).scalar_one()
            or 0
        )
        latest_job = (
            await session.execute(
                select(CollectionJob).order_by(CollectionJob.start_time.desc()).limit(1)
            )
        ).scalar_one_or_none()

        total_listings = len(listings)
        valid_listings = sum(1 for l in listings if l.is_valid)
        rejected_listings = total_listings - valid_listings

        valid_ppsqm = [
            int(l.price_per_sqm)
            for l in listings
            if l.is_valid and l.price_per_sqm is not None and l.price_per_sqm > 0
        ]
        avg_ppsqm = int(round(sum(valid_ppsqm) / len(valid_ppsqm))) if valid_ppsqm else None

        valid_prices = [
            int(l.price_amount)
            for l in listings
            if l.is_valid and l.price_amount is not None and l.price_amount > 0
        ]
        avg_price = int(round(sum(valid_prices) / len(valid_prices))) if valid_prices else None

        covered_neighborhoods = len(
            {l.neighborhood for l in listings if l.neighborhood}
        )

        latest_collection_time: Optional[datetime] = None
        if listings:
            latest_collection_time = max(l.last_seen_at for l in listings if l.last_seen_at)
        elif latest_job:
            latest_collection_time = latest_job.start_time

        active_status = active_worker_status or (latest_job.status if latest_job else "idle")

        # 1. Listings collected over time (grouped by UTC date)
        by_date: Counter[str] = Counter()
        for l in listings:
            if l.collected_at:
                by_date[l.collected_at.strftime("%Y-%m-%d")] += 1
        listings_over_time = [
            {"date": d, "count": by_date[d]} for d in sorted(by_date.keys())
        ]

        # 2. Price distribution (Billion Toman buckets for valid sale listings)
        price_buckets = [
            ("< 5B", 0, 5_000_000_000),
            ("5B - 10B", 5_000_000_000, 10_000_000_000),
            ("10B - 20B", 10_000_000_000, 20_000_000_000),
            ("20B - 40B", 20_000_000_000, 40_000_000_000),
            ("> 40B", 40_000_000_000, None),
        ]
        price_distribution = []
        for label, lo, hi in price_buckets:
            if hi is None:
                cnt = sum(1 for p in valid_prices if p >= lo)
            else:
                cnt = sum(1 for p in valid_prices if lo <= p < hi)
            price_distribution.append({"bucket": label, "count": cnt})

        # 3. Listings by district
        district_counts: Counter[str] = Counter()
        district_ppsqm: dict[str, list[int]] = defaultdict(list)
        for l in listings:
            d_label = l.district or "نامشخص"
            district_counts[d_label] += 1
            if l.is_valid and l.price_per_sqm:
                district_ppsqm[d_label].append(int(l.price_per_sqm))

        listings_by_district = [
            {
                "district": dist,
                "count": cnt,
                "avg_price_per_sqm": (
                    int(round(sum(district_ppsqm[dist]) / len(district_ppsqm[dist])))
                    if district_ppsqm[dist]
                    else None
                ),
            }
            for dist, cnt in district_counts.most_common(25)
        ]

        # 4. Data quality distribution
        quality_counts: Counter[str] = Counter()
        for l in listings:
            if l.is_valid and not l.quality_flags:
                quality_counts["clean_valid"] += 1
            elif l.is_valid:
                quality_counts["valid_with_warnings"] += 1
            else:
                quality_counts["rejected_flagged"] += 1

        data_quality_distribution = [
            {"category": "Valid (Clean)", "count": quality_counts["clean_valid"]},
            {"category": "Valid (Warnings)", "count": quality_counts["valid_with_warnings"]},
            {"category": "Rejected / Flagged", "count": quality_counts["rejected_flagged"]},
        ]

        return {
            "total_listings": total_listings,
            "valid_listings": valid_listings,
            "rejected_listings": rejected_listings,
            "collection_jobs_count": jobs_count,
            "active_status": active_status,
            "latest_collection_time": latest_collection_time,
            "average_price_amount": avg_price,
            "average_price_per_sqm": avg_ppsqm,
            "covered_neighborhoods_count": covered_neighborhoods,
            "listings_over_time": listings_over_time,
            "price_distribution": price_distribution,
            "listings_by_district": listings_by_district,
            "data_quality_distribution": data_quality_distribution,
        }
