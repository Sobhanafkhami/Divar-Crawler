"""Add crawler_schedules table for 24/7 persistent auto-scheduler.

Revision ID: 0002_crawler_schedules
Revises: 0001_initial_schema
Create Date: 2026-12-02
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_crawler_schedules"
down_revision: Union[str, Sequence[str], None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")
PK_TYPE = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "crawler_schedules",
        sa.Column("id", PK_TYPE, autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("schedule_type", sa.String(length=32), nullable=False),
        sa.Column("interval_minutes", sa.Integer(), nullable=False),
        sa.Column("daily_hours", JSON_TYPE, nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("crawl_config_json", JSON_TYPE, nullable=False),
        sa.Column("pause_on_restricted", sa.Boolean(), nullable=False),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_job_id", sa.String(length=64), nullable=True),
        sa.Column("last_status", sa.String(length=64), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index(op.f("ix_crawler_schedules_name"), "crawler_schedules", ["name"], unique=True)
    op.create_index(op.f("ix_crawler_schedules_next_run_at"), "crawler_schedules", ["next_run_at"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_crawler_schedules_next_run_at"), table_name="crawler_schedules")
    op.drop_index(op.f("ix_crawler_schedules_name"), table_name="crawler_schedules")
    op.drop_table("crawler_schedules")
