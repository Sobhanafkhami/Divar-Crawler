"""Data quality analysis, batch IQR outlier flagging, and report generation service."""

from __future__ import annotations

from collections import Counter
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import Settings, get_settings
from backend.app.crawler.pipelines.quality import (
    compute_iqr_bounds,
    evaluate_listing_quality,
)
from backend.app.models.data_quality_report import DataQualityReport
from backend.app.models.listing import Listing
from backend.app.repositories.quality_repo import QualityRepository


class QualityService:
    """Computes live data quality summaries, runs batch IQR checks, and stores reports."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        self.repo = QualityRepository()

    async def apply_batch_iqr_outliers(self, session: AsyncSession) -> int:
        """Apply conservative IQR outlier detection across non-duplicate priced listings."""
        stmt = select(Listing).where(
            Listing.price_per_sqm.is_not(None),
            Listing.is_duplicate.is_(False),
        )
        rows = list((await session.execute(stmt)).scalars().all())
        bounds = compute_iqr_bounds(
            [int(r.price_per_sqm) for r in rows if r.price_per_sqm is not None],
            multiplier=self.settings.IQR_MULTIPLIER,
        )
        if bounds is None:
            return 0

        low, high = bounds
        flagged_count = 0
        for row in rows:
            ppsqm = row.price_per_sqm
            if ppsqm is None:
                continue
            if ppsqm < low or ppsqm > high:
                if "suspicious_price" not in (row.quality_flags or []):
                    flags = list(row.quality_flags or [])
                    flags.append("suspicious_price")
                    eval_res = evaluate_listing_quality(
                        initial_flags=flags,
                        price_amount=row.price_amount,
                        price_per_sqm=row.price_per_sqm,
                        area_sqm=row.area_sqm,
                        district=row.district,
                        neighborhood=row.neighborhood,
                        bedrooms=row.bedrooms,
                        construction_year=row.construction_year,
                        floor_number=row.floor_number,
                        is_duplicate=row.is_duplicate,
                        settings=self.settings,
                    )
                    row.quality_flags = eval_res.quality_flags
                    row.quality_score = eval_res.quality_score
                    row.is_valid = eval_res.is_valid
                    row.is_outlier = True
                    flagged_count += 1
        if flagged_count > 0:
            await session.commit()
        return flagged_count

    async def compute_live_summary(self, session: AsyncSession) -> dict:
        """Compute live quality metrics directly from persisted listings."""
        rows = list((await session.execute(select(Listing))).scalars().all())
        total = len(rows)
        valid = sum(1 for r in rows if r.is_valid)
        rejected = total - valid

        flag_counts: Counter[str] = Counter()
        scores: list[float] = []
        for r in rows:
            scores.append(float(r.quality_score))
            for f in r.quality_flags or []:
                flag_counts[f] += 1

        avg_score = round(sum(scores) / total, 3) if total > 0 else 0.0
        return {
            "total_records": total,
            "valid_records": valid,
            "rejected_records": rejected,
            "missing_price_count": flag_counts["missing_price"],
            "invalid_price_count": flag_counts["invalid_price"],
            "ambiguous_currency_count": flag_counts["ambiguous_currency"],
            "invalid_area_count": flag_counts["invalid_area"],
            "duplicate_listing_count": flag_counts["duplicate_listing"],
            "suspicious_price_count": flag_counts["suspicious_price"],
            "incomplete_location_count": flag_counts["incomplete_location"],
            "incomplete_characteristics_count": flag_counts["incomplete_characteristics"],
            "price_per_sqm_mismatch_count": flag_counts["price_per_sqm_mismatch"],
            "average_quality_score": avg_score,
            "flag_breakdown": dict(flag_counts),
        }

    async def generate_and_save_report(
        self, session: AsyncSession, job_id: Optional[str] = None
    ) -> DataQualityReport:
        """Run IQR outlier pass, compute quality metrics, and persist a DataQualityReport."""
        iqr_flagged = await self.apply_batch_iqr_outliers(session)
        summary = await self.compute_live_summary(session)
        report = DataQualityReport(
            job_id=job_id,
            total_records=summary["total_records"],
            valid_records=summary["valid_records"],
            rejected_records=summary["rejected_records"],
            missing_price_count=summary["missing_price_count"],
            invalid_price_count=summary["invalid_price_count"],
            ambiguous_currency_count=summary["ambiguous_currency_count"],
            invalid_area_count=summary["invalid_area_count"],
            duplicate_listing_count=summary["duplicate_listing_count"],
            suspicious_price_count=summary["suspicious_price_count"],
            incomplete_location_count=summary["incomplete_location_count"],
            incomplete_characteristics_count=summary["incomplete_characteristics_count"],
            average_quality_score=summary["average_quality_score"],
            thresholds_json=self.settings.quality_thresholds_dict(),
            summary_json={
                "iqr_newly_flagged": iqr_flagged,
                "flag_breakdown": summary["flag_breakdown"],
            },
        )
        return await self.repo.save_report(session, report)
