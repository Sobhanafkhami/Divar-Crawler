"""SQLAlchemy declarative base and portable column types."""

from __future__ import annotations

from sqlalchemy import BigInteger, Integer
from sqlalchemy.orm import DeclarativeBase

# Ensures 64-bit BIGINT in PostgreSQL while remaining AUTOINCREMENT-compatible in SQLite tests.
BIGINT_PK = BigInteger().with_variant(Integer, "sqlite")


class Base(DeclarativeBase):
    """Base declarative class for all ORM models."""

    pass
