"""Add divar_sessions table and contact phone columns on listings.

Revision ID: 0003_divar_auth_and_contacts
Revises: 0002_crawler_schedules
Create Date: 2026-12-10
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003_divar_auth_and_contacts"
down_revision: Union[str, Sequence[str], None] = "0002_crawler_schedules"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PK_TYPE = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "divar_sessions",
        sa.Column("id", PK_TYPE, autoincrement=True, nullable=False),
        sa.Column("account_label", sa.String(length=64), nullable=False),
        sa.Column("phone_number", sa.String(length=32), nullable=True),
        sa.Column("auth_token", sa.Text(), nullable=True),
        sa.Column("device_id", sa.String(length=128), nullable=True),
        sa.Column("auth_method", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("status_message", sa.Text(), nullable=True),
        sa.Column("token_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("daily_quota_limit", sa.Integer(), nullable=False),
        sa.Column("daily_fetches_used", sa.Integer(), nullable=False),
        sa.Column("quota_reset_date", sa.String(length=16), nullable=True),
        sa.Column("total_fetches", sa.Integer(), nullable=False),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_fetch_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("account_label"),
    )
    op.create_index(
        op.f("ix_divar_sessions_account_label"),
        "divar_sessions",
        ["account_label"],
        unique=True,
    )

    op.add_column("listings", sa.Column("contact_phone", sa.String(length=32), nullable=True))
    op.add_column("listings", sa.Column("contact_status", sa.String(length=32), nullable=True))
    op.add_column(
        "listings",
        sa.Column("contact_fetched_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        op.f("ix_listings_contact_phone"), "listings", ["contact_phone"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_listings_contact_phone"), table_name="listings")
    op.drop_column("listings", "contact_fetched_at")
    op.drop_column("listings", "contact_status")
    op.drop_column("listings", "contact_phone")

    op.drop_index(op.f("ix_divar_sessions_account_label"), table_name="divar_sessions")
    op.drop_table("divar_sessions")
