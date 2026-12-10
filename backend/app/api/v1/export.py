"""Dataset export and preview REST endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.security import verify_api_key
from backend.app.database.session import get_db
from backend.app.services.export_service import ExportService

router = APIRouter(
    prefix="/export",
    tags=["Export"],
    dependencies=[Depends(verify_api_key)],
)


@router.get("/preview")
async def preview_export(
    format: str = Query(default="parquet"),
    dataset_type: str = Query(default="ml_ready"),
    date_from: Optional[datetime] = Query(default=None),
    date_to: Optional[datetime] = Query(default=None),
    district: Optional[str] = Query(default=None),
    neighborhood: Optional[str] = Query(default=None),
    property_type: Optional[str] = Query(default=None),
    min_quality_score: Optional[float] = Query(default=None, ge=0.0, le=1.0),
    min_price: Optional[int] = Query(default=None, ge=0),
    max_price: Optional[int] = Query(default=None, ge=0),
    quality_flag: Optional[str] = Query(default=None),
    include_raw: bool = Query(default=False),
    include_contacts: bool = Query(default=False),
    include_description: bool = Query(default=False),
    exclude_outliers: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
) -> dict:
    return await ExportService().preview_export(
        db,
        format=format.lower(),
        dataset_type=dataset_type.lower(),
        date_from=date_from,
        date_to=date_to,
        district=district,
        neighborhood=neighborhood,
        property_type=property_type,
        min_quality_score=min_quality_score,
        min_price=min_price,
        max_price=max_price,
        quality_flag=quality_flag,
        include_raw=include_raw,
        include_contacts=include_contacts,
        include_description=include_description,
        exclude_outliers=exclude_outliers,
    )


@router.get("")
async def export_dataset(
    format: str = Query(default="csv"),
    dataset_type: str = Query(default="cleaned"),
    date_from: Optional[datetime] = Query(default=None),
    date_to: Optional[datetime] = Query(default=None),
    district: Optional[str] = Query(default=None),
    neighborhood: Optional[str] = Query(default=None),
    property_type: Optional[str] = Query(default=None),
    min_quality_score: Optional[float] = Query(default=None, ge=0.0, le=1.0),
    min_price: Optional[int] = Query(default=None, ge=0),
    max_price: Optional[int] = Query(default=None, ge=0),
    quality_flag: Optional[str] = Query(default=None),
    include_raw: bool = Query(default=False),
    include_contacts: bool = Query(default=False),
    include_description: bool = Query(default=False),
    exclude_outliers: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
) -> Response:
    fmt = format.lower()
    tier = dataset_type.lower()
    content, media_type, row_count = await ExportService().generate_export(
        db,
        format=fmt,
        dataset_type=tier,
        date_from=date_from,
        date_to=date_to,
        district=district,
        neighborhood=neighborhood,
        property_type=property_type,
        min_quality_score=min_quality_score,
        min_price=min_price,
        max_price=max_price,
        quality_flag=quality_flag,
        include_raw=include_raw,
        include_contacts=include_contacts,
        include_description=include_description,
        exclude_outliers=exclude_outliers,
    )
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"tehran_housing_{tier}_{ts}.{fmt}"
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Export-Row-Count": str(row_count),
            "X-Export-Dataset-Type": tier,
        },
    )
