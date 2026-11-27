"""Data quality report repository."""

from __future__ import annotations

from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models.data_quality_report import DataQualityReport


class QualityRepository:
    """Persists and retrieves DataQualityReport records."""

    async def save_report(
        self, session: AsyncSession, report: DataQualityReport
    ) -> DataQualityReport:
        session.add(report)
        await session.commit()
        await session.refresh(report)
        return report

    async def get_latest(self, session: AsyncSession) -> Optional[DataQualityReport]:
        stmt = (
            select(DataQualityReport)
            .order_by(DataQualityReport.generated_at.desc(), DataQualityReport.id.desc())
            .limit(1)
        )
        return (await session.execute(stmt)).scalar_one_or_none()
