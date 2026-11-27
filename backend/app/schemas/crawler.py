"""Pydantic schemas for crawler job requests, status, and logs."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field

from backend.app.schemas.common import ORMModel


class CrawlerStartRequest(BaseModel):
    """Request body for starting a new collection job."""

    adapter: str = Field(
        default="divar_public_ssr",
        description="Adapter name: 'divar_public_ssr' or 'divar_fixture'.",
    )
    category: str = Field(default="apartment_sell")
    city: str = Field(default="tehran")
    districts: list[int] = Field(
        default_factory=list,
        description="Optional Tehran municipal district numbers (1-22) to filter.",
    )
    neighborhoods: list[str] = Field(
        default_factory=list,
        description="Optional neighborhood slugs or Persian names to filter.",
    )
    limit: int = Field(default=50, ge=1, le=500)
    max_pages: int = Field(default=5, ge=1, le=20)
    request_delay_sec: float = Field(default=3.5, ge=2.5, le=30.0)
    mode: str = Field(default="incremental", pattern="^(initial|incremental)$")
    stop_on_seen_threshold: int = Field(default=10, ge=1, le=100)
    fixture_dir: Optional[str] = None


class CollectionJobRead(ORMModel):
    """Serialized collection job state and counters."""

    job_id: str
    source: str
    adapter: str
    mode: str
    category: str
    config_json: dict[str, Any]
    start_time: datetime
    end_time: Optional[datetime] = None
    status: str
    stop_reason: Optional[str] = None
    pages_fetched: int
    records_discovered: int
    records_processed: int
    records_saved: int
    records_updated: int
    records_rejected: int
    error_count: int
    progress_percent: float


class CollectionLogRead(ORMModel):
    """Serialized collection log entry."""

    id: int
    job_id: str
    timestamp: datetime
    level: str
    event: str
    message: str
    details_json: Optional[dict[str, Any]] = None


class CrawlerStartResponse(BaseModel):
    job: CollectionJobRead
    message: str


class CrawlerActionResponse(BaseModel):
    job_id: str
    status: str
    message: str


class CrawlerStatusResponse(BaseModel):
    is_running: bool
    worker_state: str
    active_job: Optional[CollectionJobRead] = None
    recent_logs: list[CollectionLogRead] = Field(default_factory=list)


class CrawlerJobListResponse(BaseModel):
    items: list[CollectionJobRead]
    total: int


class CrawlerJobDetailResponse(BaseModel):
    job: CollectionJobRead
    logs: list[CollectionLogRead]
