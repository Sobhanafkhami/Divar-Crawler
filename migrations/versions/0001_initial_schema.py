"""Initial schema for Divar Real Estate Data Collector.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-11-27
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")
PK_TYPE = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "sources",
        sa.Column("id", PK_TYPE, autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("base_url", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("policy_notes", sa.Text(), nullable=True),
        sa.Column("config_json", JSON_TYPE, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index(op.f("ix_sources_code"), "sources", ["code"], unique=True)

    op.create_table(
        "neighborhoods",
        sa.Column("id", PK_TYPE, autoincrement=True, nullable=False),
        sa.Column("country", sa.String(length=60), nullable=False),
        sa.Column("province", sa.String(length=80), nullable=False),
        sa.Column("city", sa.String(length=80), nullable=False),
        sa.Column("district", sa.String(length=64), nullable=True),
        sa.Column("district_number", sa.Integer(), nullable=True),
        sa.Column("original_name", sa.String(length=160), nullable=False),
        sa.Column("normalized_name", sa.String(length=160), nullable=False),
        sa.Column("slug", sa.String(length=160), nullable=False),
        sa.Column("second_slug", sa.String(length=160), nullable=True),
        sa.Column("divar_place_id", sa.Integer(), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("city", "slug", name="uq_neighborhood_city_slug"),
    )
    op.create_index(op.f("ix_neighborhoods_city"), "neighborhoods", ["city"], unique=False)
    op.create_index(op.f("ix_neighborhoods_district"), "neighborhoods", ["district"], unique=False)
    op.create_index(
        op.f("ix_neighborhoods_district_number"),
        "neighborhoods",
        ["district_number"],
        unique=False,
    )
    op.create_index(
        op.f("ix_neighborhoods_divar_place_id"),
        "neighborhoods",
        ["divar_place_id"],
        unique=False,
    )
    op.create_index(
        "ix_neighborhoods_district_name",
        "neighborhoods",
        ["district", "normalized_name"],
        unique=False,
    )
    op.create_index(
        op.f("ix_neighborhoods_normalized_name"),
        "neighborhoods",
        ["normalized_name"],
        unique=False,
    )
    op.create_index(op.f("ix_neighborhoods_slug"), "neighborhoods", ["slug"], unique=False)

    op.create_table(
        "collection_jobs",
        sa.Column("id", PK_TYPE, autoincrement=True, nullable=False),
        sa.Column("job_id", sa.String(length=64), nullable=False),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.Column("adapter", sa.String(length=64), nullable=False),
        sa.Column("mode", sa.String(length=32), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("config_json", JSON_TYPE, nullable=False),
        sa.Column("start_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("stop_reason", sa.Text(), nullable=True),
        sa.Column("pages_fetched", sa.Integer(), nullable=False),
        sa.Column("records_discovered", sa.Integer(), nullable=False),
        sa.Column("records_processed", sa.Integer(), nullable=False),
        sa.Column("records_saved", sa.Integer(), nullable=False),
        sa.Column("records_updated", sa.Integer(), nullable=False),
        sa.Column("records_rejected", sa.Integer(), nullable=False),
        sa.Column("error_count", sa.Integer(), nullable=False),
        sa.Column("progress_percent", sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(["source"], ["sources.code"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("job_id"),
    )
    op.create_index(op.f("ix_collection_jobs_job_id"), "collection_jobs", ["job_id"], unique=True)
    op.create_index(
        op.f("ix_collection_jobs_start_time"), "collection_jobs", ["start_time"], unique=False
    )
    op.create_index(op.f("ix_collection_jobs_status"), "collection_jobs", ["status"], unique=False)

    op.create_table(
        "collection_logs",
        sa.Column("id", PK_TYPE, autoincrement=True, nullable=False),
        sa.Column("job_id", sa.String(length=64), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("level", sa.String(length=16), nullable=False),
        sa.Column("event", sa.String(length=64), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("details_json", JSON_TYPE, nullable=True),
        sa.ForeignKeyConstraint(["job_id"], ["collection_jobs.job_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_collection_logs_job_id"), "collection_logs", ["job_id"], unique=False)
    op.create_index(
        "ix_collection_logs_job_ts", "collection_logs", ["job_id", "timestamp"], unique=False
    )
    op.create_index(op.f("ix_collection_logs_level"), "collection_logs", ["level"], unique=False)
    op.create_index(
        op.f("ix_collection_logs_timestamp"), "collection_logs", ["timestamp"], unique=False
    )

    op.create_table(
        "data_quality_reports",
        sa.Column("id", PK_TYPE, autoincrement=True, nullable=False),
        sa.Column("job_id", sa.String(length=64), nullable=True),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("total_records", sa.Integer(), nullable=False),
        sa.Column("valid_records", sa.Integer(), nullable=False),
        sa.Column("rejected_records", sa.Integer(), nullable=False),
        sa.Column("missing_price_count", sa.Integer(), nullable=False),
        sa.Column("invalid_price_count", sa.Integer(), nullable=False),
        sa.Column("ambiguous_currency_count", sa.Integer(), nullable=False),
        sa.Column("invalid_area_count", sa.Integer(), nullable=False),
        sa.Column("duplicate_listing_count", sa.Integer(), nullable=False),
        sa.Column("suspicious_price_count", sa.Integer(), nullable=False),
        sa.Column("incomplete_location_count", sa.Integer(), nullable=False),
        sa.Column("incomplete_characteristics_count", sa.Integer(), nullable=False),
        sa.Column("average_quality_score", sa.Float(), nullable=False),
        sa.Column("thresholds_json", JSON_TYPE, nullable=False),
        sa.Column("summary_json", JSON_TYPE, nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["collection_jobs.job_id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_data_quality_reports_generated_at"),
        "data_quality_reports",
        ["generated_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_data_quality_reports_job_id"),
        "data_quality_reports",
        ["job_id"],
        unique=False,
    )

    op.create_table(
        "listings",
        sa.Column("id", PK_TYPE, autoincrement=True, nullable=False),
        sa.Column("listing_id", sa.String(length=64), nullable=False),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.Column("source_url", sa.String(length=512), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=512), nullable=True),
        sa.Column("published_at_raw", sa.String(length=128), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("country", sa.String(length=60), nullable=False),
        sa.Column("province", sa.String(length=80), nullable=False),
        sa.Column("city", sa.String(length=80), nullable=False),
        sa.Column("district", sa.String(length=64), nullable=True),
        sa.Column("district_number", sa.Integer(), nullable=True),
        sa.Column("neighborhood_raw", sa.String(length=160), nullable=True),
        sa.Column("neighborhood", sa.String(length=160), nullable=True),
        sa.Column("neighborhood_id", PK_TYPE, nullable=True),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("geo_precision", sa.String(length=32), nullable=True),
        sa.Column("geo_radius_m", sa.Integer(), nullable=True),
        sa.Column("property_type", sa.String(length=64), nullable=False),
        sa.Column("area_raw", sa.String(length=64), nullable=True),
        sa.Column("area_sqm", sa.Float(), nullable=True),
        sa.Column("bedrooms_raw", sa.String(length=64), nullable=True),
        sa.Column("bedrooms", sa.Integer(), nullable=True),
        sa.Column("construction_year_raw", sa.String(length=64), nullable=True),
        sa.Column("construction_year", sa.Integer(), nullable=True),
        sa.Column("floor_raw", sa.String(length=64), nullable=True),
        sa.Column("floor_number", sa.Integer(), nullable=True),
        sa.Column("total_floors", sa.Integer(), nullable=True),
        sa.Column("elevator", sa.Boolean(), nullable=True),
        sa.Column("parking", sa.Boolean(), nullable=True),
        sa.Column("storage", sa.Boolean(), nullable=True),
        sa.Column("balcony", sa.Boolean(), nullable=True),
        sa.Column("price_raw", sa.String(length=256), nullable=True),
        sa.Column("price_amount", sa.BigInteger(), nullable=True),
        sa.Column("price_currency", sa.String(length=32), nullable=True),
        sa.Column("price_unit", sa.String(length=32), nullable=True),
        sa.Column("price_per_sqm_raw", sa.String(length=256), nullable=True),
        sa.Column("price_per_sqm", sa.BigInteger(), nullable=True),
        sa.Column("price_type", sa.String(length=32), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("description_length", sa.Integer(), nullable=True),
        sa.Column("normalized_description", sa.Text(), nullable=True),
        sa.Column("quality_flags", JSON_TYPE, nullable=False),
        sa.Column("quality_score", sa.Float(), nullable=False),
        sa.Column("is_valid", sa.Boolean(), nullable=False),
        sa.Column("is_outlier", sa.Boolean(), nullable=False),
        sa.Column("is_duplicate", sa.Boolean(), nullable=False),
        sa.Column("duplicate_of_listing_id", sa.String(length=64), nullable=True),
        sa.Column("content_fingerprint", sa.String(length=64), nullable=True),
        sa.Column("observation_count", sa.Integer(), nullable=False),
        sa.Column("last_job_id", sa.String(length=64), nullable=True),
        sa.Column("raw_payload", JSON_TYPE, nullable=True),
        sa.ForeignKeyConstraint(["last_job_id"], ["collection_jobs.job_id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["neighborhood_id"], ["neighborhoods.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source"], ["sources.code"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source", "listing_id", name="uq_listings_source_listing_id"),
    )
    op.create_index(op.f("ix_listings_area_sqm"), "listings", ["area_sqm"], unique=False)
    op.create_index(op.f("ix_listings_bedrooms"), "listings", ["bedrooms"], unique=False)
    op.create_index(op.f("ix_listings_category"), "listings", ["category"], unique=False)
    op.create_index("ix_listings_category_city", "listings", ["category", "city"], unique=False)
    op.create_index(op.f("ix_listings_city"), "listings", ["city"], unique=False)
    op.create_index(op.f("ix_listings_collected_at"), "listings", ["collected_at"], unique=False)
    op.create_index(
        "ix_listings_collected_last_seen",
        "listings",
        ["collected_at", "last_seen_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_listings_construction_year"), "listings", ["construction_year"], unique=False
    )
    op.create_index(
        op.f("ix_listings_content_fingerprint"), "listings", ["content_fingerprint"], unique=False
    )
    op.create_index(op.f("ix_listings_district"), "listings", ["district"], unique=False)
    op.create_index(
        "ix_listings_district_neighborhood", "listings", ["district", "neighborhood"], unique=False
    )
    op.create_index(
        op.f("ix_listings_district_number"), "listings", ["district_number"], unique=False
    )
    op.create_index(op.f("ix_listings_is_duplicate"), "listings", ["is_duplicate"], unique=False)
    op.create_index(op.f("ix_listings_is_outlier"), "listings", ["is_outlier"], unique=False)
    op.create_index(op.f("ix_listings_is_valid"), "listings", ["is_valid"], unique=False)
    op.create_index(op.f("ix_listings_last_job_id"), "listings", ["last_job_id"], unique=False)
    op.create_index(op.f("ix_listings_last_seen_at"), "listings", ["last_seen_at"], unique=False)
    op.create_index(op.f("ix_listings_listing_id"), "listings", ["listing_id"], unique=False)
    op.create_index(op.f("ix_listings_neighborhood"), "listings", ["neighborhood"], unique=False)
    op.create_index(
        op.f("ix_listings_neighborhood_id"), "listings", ["neighborhood_id"], unique=False
    )
    op.create_index(
        "ix_listings_price_area", "listings", ["price_amount", "area_sqm"], unique=False
    )
    op.create_index(op.f("ix_listings_price_amount"), "listings", ["price_amount"], unique=False)
    op.create_index(op.f("ix_listings_price_per_sqm"), "listings", ["price_per_sqm"], unique=False)
    op.create_index(op.f("ix_listings_published_at"), "listings", ["published_at"], unique=False)
    op.create_index(op.f("ix_listings_quality_score"), "listings", ["quality_score"], unique=False)
    op.create_index(op.f("ix_listings_source"), "listings", ["source"], unique=False)
    op.create_index(
        "ix_listings_valid_quality", "listings", ["is_valid", "quality_score"], unique=False
    )

    op.create_table(
        "listing_snapshots",
        sa.Column("id", PK_TYPE, autoincrement=True, nullable=False),
        sa.Column("listing_pk", PK_TYPE, nullable=False),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.Column("listing_id", sa.String(length=64), nullable=False),
        sa.Column("job_id", sa.String(length=64), nullable=True),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("price_raw", sa.String(length=256), nullable=True),
        sa.Column("price_amount", sa.BigInteger(), nullable=True),
        sa.Column("price_per_sqm", sa.BigInteger(), nullable=True),
        sa.Column("area_sqm", sa.Float(), nullable=True),
        sa.Column("bedrooms", sa.Integer(), nullable=True),
        sa.Column("construction_year", sa.Integer(), nullable=True),
        sa.Column("floor_number", sa.Integer(), nullable=True),
        sa.Column("total_floors", sa.Integer(), nullable=True),
        sa.Column("elevator", sa.Boolean(), nullable=True),
        sa.Column("parking", sa.Boolean(), nullable=True),
        sa.Column("storage", sa.Boolean(), nullable=True),
        sa.Column("balcony", sa.Boolean(), nullable=True),
        sa.Column("price_changed", sa.Boolean(), nullable=False),
        sa.Column("price_delta", sa.BigInteger(), nullable=True),
        sa.Column("attributes_changed", sa.Boolean(), nullable=False),
        sa.Column("changed_fields", JSON_TYPE, nullable=False),
        sa.Column("quality_flags", JSON_TYPE, nullable=False),
        sa.Column("quality_score", sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["collection_jobs.job_id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["listing_pk"], ["listings.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_listing_snapshots_job_id"), "listing_snapshots", ["job_id"], unique=False
    )
    op.create_index(
        op.f("ix_listing_snapshots_listing_id"), "listing_snapshots", ["listing_id"], unique=False
    )
    op.create_index(
        op.f("ix_listing_snapshots_listing_pk"), "listing_snapshots", ["listing_pk"], unique=False
    )
    op.create_index(
        op.f("ix_listing_snapshots_observed_at"),
        "listing_snapshots",
        ["observed_at"],
        unique=False,
    )
    op.create_index(
        "ix_snapshots_source_listing_observed",
        "listing_snapshots",
        ["source", "listing_id", "observed_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("listing_snapshots")
    op.drop_table("listings")
    op.drop_table("data_quality_reports")
    op.drop_table("collection_logs")
    op.drop_table("collection_jobs")
    op.drop_table("neighborhoods")
    op.drop_table("sources")
