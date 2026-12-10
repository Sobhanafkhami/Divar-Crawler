"""Dataset export service supporting CSV, JSON, and Parquet across Raw, Cleaned, and ML-Ready tiers."""

from __future__ import annotations

import io
import json
import re
import unicodedata
from datetime import datetime
from typing import Any, Optional

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.exceptions import DomainError
from backend.app.crawler.pipelines.quality import BLOCKING_FLAGS
from backend.app.models.listing import Listing
from backend.app.repositories.listing_repo import ListingRepository

# Invisible/confusable control chars that break CSV viewers and trigger Unicode warnings
# (preserves valid Persian ZWNJ U+200C while removing bidi overrides, ZWSP, BOM, soft hyphens, C0 controls)
_INVISIBLE_NOISE_RE = re.compile(
    r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u00ad\u200b\u200d\u200e\u200f\u202a-\u202e\u2060\u2066-\u2069\ufeff]"
)
_UNICODE_SPACES_RE = re.compile(r"[\u00a0\u1680\u2000-\u200a\u202f\u205f\u3000]")
_UNICODE_LINE_SEP_RE = re.compile(r"[\u2028\u2029]")


def sanitize_export_text(text: str) -> str:
    """Clean invisible bidi/control characters and exotic whitespace from exported string fields."""
    if not text:
        return text
    cleaned = unicodedata.normalize("NFC", text)
    cleaned = _INVISIBLE_NOISE_RE.sub("", cleaned)
    cleaned = _UNICODE_SPACES_RE.sub(" ", cleaned)
    cleaned = _UNICODE_LINE_SEP_RE.sub("\n", cleaned)
    cleaned = re.sub(r"\u200c+", "\u200c", cleaned)
    return cleaned

ML_READY_COLUMNS = [
    "listing_id",
    "source",
    "source_url",
    "published_at",
    "collected_at",
    "district",
    "district_number",
    "neighborhood",
    "latitude",
    "longitude",
    "geo_precision",
    "area_sqm",
    "bedrooms",
    "construction_year",
    "floor_number",
    "total_floors",
    "elevator",
    "parking",
    "storage",
    "balcony",
    "description_length",
    "quality_score",
    "is_outlier",
    "price_amount",  # Target variable
]

ML_LEAKAGE_COLUMNS = (
    "price_per_sqm",
    "price_per_sqm_raw",
    "price_raw",
    "price_currency",
    "price_unit",
    "price_type",
    "raw_payload",
    "description",
    "normalized_description",
    "contact_phone",
    "contact_status",
    "contact_fetched_at",
)

CONTACT_EXPORT_COLUMNS = [
    "contact_phone",
    "contact_status",
    "contact_fetched_at",
]

DESCRIPTION_EXPORT_COLUMNS = [
    "description",
    "normalized_description",
]

CLEANED_NORMALIZED_COLUMNS = [
    "listing_id",
    "source",
    "source_url",
    "category",
    "title",
    "published_at",
    "collected_at",
    "last_seen_at",
    "country",
    "province",
    "city",
    "district",
    "district_number",
    "neighborhood",
    "latitude",
    "longitude",
    "geo_precision",
    "geo_radius_m",
    "property_type",
    "area_sqm",
    "bedrooms",
    "construction_year",
    "floor_number",
    "total_floors",
    "elevator",
    "parking",
    "storage",
    "balcony",
    "price_amount",
    "price_currency",
    "price_unit",
    "price_per_sqm",
    "price_type",
    "description_length",
    "quality_flags",
    "quality_score",
    "is_valid",
    "is_outlier",
    "is_duplicate",
    "observation_count",
]

RAW_EXTRA_COLUMNS = [
    "published_at_raw",
    "neighborhood_raw",
    "area_raw",
    "bedrooms_raw",
    "construction_year_raw",
    "floor_raw",
    "price_raw",
    "price_per_sqm_raw",
    "description",
    "normalized_description",
    "duplicate_of_listing_id",
    "content_fingerprint",
]


class ExportService:
    """Produces filtered, schema-validated datasets in CSV, JSON, and Parquet formats."""

    def __init__(self) -> None:
        self._repo = ListingRepository()

    @staticmethod
    def _validate_params(fmt: str, dataset_type: str) -> None:
        if fmt not in {"csv", "json", "parquet"}:
            raise DomainError(f"Unsupported export format '{fmt}'. Must be csv, json, or parquet.")
        if dataset_type not in {"raw", "cleaned", "ml_ready"}:
            raise DomainError(
                f"Unsupported dataset_type '{dataset_type}'. Must be raw, cleaned, or ml_ready."
            )

    @staticmethod
    def _has_blocking_defect(listing: Listing) -> bool:
        flags = set(listing.quality_flags or [])
        return bool(flags & BLOCKING_FLAGS) or listing.is_duplicate

    async def _fetch_filtered_rows(
        self,
        session: AsyncSession,
        *,
        dataset_type: str,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        district: Optional[str] = None,
        neighborhood: Optional[str] = None,
        property_type: Optional[str] = None,
        min_quality_score: Optional[float] = None,
        min_price: Optional[int] = None,
        max_price: Optional[int] = None,
        quality_flag: Optional[str] = None,
        exclude_outliers: bool = False,
    ) -> list[Listing]:
        rows, _ = await self._repo.query_listings(
            session,
            date_from=date_from,
            date_to=date_to,
            district=district,
            neighborhood=neighborhood,
            property_type=property_type,
            min_quality_score=min_quality_score,
            min_price=min_price,
            max_price=max_price,
            quality_flag=quality_flag,
            page=1,
            page_size=100_000,
        )

        if dataset_type == "raw":
            return rows

        selected: list[Listing] = []
        for r in rows:
            if self._has_blocking_defect(r):
                continue
            if exclude_outliers and r.is_outlier:
                continue
            if dataset_type == "ml_ready":
                if r.price_amount is None or r.price_amount <= 0:
                    continue
                if r.area_sqm is None or r.area_sqm <= 0:
                    continue
            selected.append(r)
        return selected

    @staticmethod
    def _serialize_value(val: Any) -> Any:
        if isinstance(val, datetime):
            return val.isoformat()
        return val

    def _columns_for_tier(
        self,
        dataset_type: str,
        include_raw: bool,
        include_contacts: bool = False,
        include_description: bool = False,
    ) -> list[str]:
        if dataset_type == "ml_ready":
            cols = list(ML_READY_COLUMNS)
            if include_description:
                insert_at = (
                    cols.index("description_length")
                    if "description_length" in cols
                    else len(cols) - 1
                )
                for offset, col_name in enumerate(DESCRIPTION_EXPORT_COLUMNS):
                    cols.insert(insert_at + offset, col_name)
            return cols

        cols = list(CLEANED_NORMALIZED_COLUMNS)
        if include_description:
            for col_name in DESCRIPTION_EXPORT_COLUMNS:
                if col_name not in cols:
                    cols.append(col_name)
        if include_contacts:
            for col_name in CONTACT_EXPORT_COLUMNS:
                if col_name not in cols:
                    cols.append(col_name)
        if dataset_type == "raw" or include_raw:
            for col_name in RAW_EXTRA_COLUMNS:
                if col_name not in cols:
                    cols.append(col_name)
        return cols

    def _rows_to_records(
        self,
        listings: list[Listing],
        *,
        dataset_type: str,
        include_raw: bool,
        include_contacts: bool = False,
        include_description: bool = False,
        for_tabular: bool,
    ) -> tuple[list[str], list[dict[str, Any]]]:
        cols = self._columns_for_tier(
            dataset_type,
            include_raw,
            include_contacts=include_contacts,
            include_description=include_description,
        )
        records: list[dict[str, Any]] = []
        for item in listings:
            rec: dict[str, Any] = {}
            for col in cols:
                val = getattr(item, col)
                if isinstance(val, datetime):
                    val = val.isoformat()
                elif isinstance(val, str):
                    val = sanitize_export_text(val)
                elif for_tabular and isinstance(val, (list, dict)):
                    val = sanitize_export_text(json.dumps(val, ensure_ascii=False))
                rec[col] = val
            records.append(rec)
        return cols, records

    async def preview_export(
        self,
        session: AsyncSession,
        *,
        format: str = "parquet",
        dataset_type: str = "ml_ready",
        include_raw: bool = False,
        include_contacts: bool = False,
        include_description: bool = False,
        exclude_outliers: bool = False,
        **filters: Any,
    ) -> dict[str, Any]:
        self._validate_params(format, dataset_type)
        listings = await self._fetch_filtered_rows(
            session,
            dataset_type=dataset_type,
            exclude_outliers=exclude_outliers,
            **filters,
        )
        cols, records = self._rows_to_records(
            listings[:5],
            dataset_type=dataset_type,
            include_raw=include_raw and dataset_type != "ml_ready",
            include_contacts=include_contacts and dataset_type != "ml_ready",
            include_description=include_description,
            for_tabular=False,
        )
        excluded_leakage = (
            [
                c
                for c in ML_LEAKAGE_COLUMNS
                if not (include_description and c in DESCRIPTION_EXPORT_COLUMNS)
            ]
            if dataset_type == "ml_ready"
            else []
        )
        return {
            "dataset_type": dataset_type,
            "format": format,
            "row_count": len(listings),
            "columns": cols,
            "excluded_leakage_columns": excluded_leakage,
            "sample_rows": records,
        }

    async def generate_export(
        self,
        session: AsyncSession,
        *,
        format: str = "csv",
        dataset_type: str = "cleaned",
        include_raw: bool = False,
        include_contacts: bool = False,
        include_description: bool = False,
        exclude_outliers: bool = False,
        **filters: Any,
    ) -> tuple[bytes, str, int]:
        """Generate serialized dataset bytes, media_type, and row_count."""
        self._validate_params(format, dataset_type)
        listings = await self._fetch_filtered_rows(
            session,
            dataset_type=dataset_type,
            exclude_outliers=exclude_outliers,
            **filters,
        )
        effective_include_raw = include_raw and dataset_type != "ml_ready"
        effective_include_contacts = include_contacts and dataset_type != "ml_ready"
        cols, records = self._rows_to_records(
            listings,
            dataset_type=dataset_type,
            include_raw=effective_include_raw,
            include_contacts=effective_include_contacts,
            include_description=include_description,
            for_tabular=(format != "json"),
        )

        if format == "json":
            payload = json.dumps(records, ensure_ascii=False, indent=2).encode("utf-8")
            return payload, "application/json; charset=utf-8", len(listings)

        df = pd.DataFrame(records, columns=cols)
        if format == "csv":
            csv_bytes = df.to_csv(index=False).encode("utf-8-sig")
            return csv_bytes, "text/csv; charset=utf-8", len(listings)

        # Parquet via PyArrow (explicit schema handling even when empty)
        if df.empty:
            arrow_fields = []
            for col in cols:
                if col in {"price_amount", "price_per_sqm", "bedrooms", "construction_year", "floor_number", "total_floors", "district_number", "description_length", "observation_count", "geo_radius_m"}:
                    arrow_fields.append(pa.field(col, pa.int64()))
                elif col in {"area_sqm", "latitude", "longitude", "quality_score"}:
                    arrow_fields.append(pa.field(col, pa.float64()))
                elif col in {"elevator", "parking", "storage", "balcony", "is_valid", "is_outlier", "is_duplicate"}:
                    arrow_fields.append(pa.field(col, pa.bool_()))
                else:
                    arrow_fields.append(pa.field(col, pa.string()))
            table = pa.Table.from_pylist([], schema=pa.schema(arrow_fields))
        else:
            table = pa.Table.from_pandas(df, preserve_index=False)

        buf = io.BytesIO()
        pq.write_table(table, buf, compression="snappy")
        return buf.getvalue(), "application/octet-stream", len(listings)
