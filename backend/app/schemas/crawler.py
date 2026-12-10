"""Pydantic schemas for crawler job requests, status, and logs."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field, model_validator

from backend.app.core.exceptions import CompliancePolicyError
from backend.app.crawler.base import CrawlConfig
from backend.app.crawler.policy import validate_crawl_config
from backend.app.crawler.scheduler.auto_scheduler import (
    normalize_daily_hours,
    resolve_timezone,
)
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
    collect_phone_numbers: bool = Field(
        default=False,
        description="Opt-in limited seller phone lookup using the connected Divar account.",
    )
    max_contact_fetches: int = Field(
        default=10,
        ge=1,
        le=25,
        description="Strict per-job cap on seller contact lookups (1-25).",
    )
    contact_delay_sec: float = Field(
        default=5.0,
        ge=4.0,
        le=30.0,
        description="Minimum delay in seconds between contact lookups (>= 4.0s).",
    )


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


class ScheduleCrawlConfigSchema(BaseModel):
    """CrawlConfig subset persisted for automated 24/7 scheduled runs."""

    adapter: str = Field(default="divar_public_ssr")
    source: str = Field(default="divar")
    category: str = Field(default="apartment_sell")
    city: str = Field(default="tehran")
    districts: list[int] = Field(default_factory=list)
    neighborhoods: list[str] = Field(default_factory=list)
    limit: int = Field(default=50, ge=1, le=500)
    max_pages: int = Field(default=5, ge=1, le=20)
    request_delay_sec: float = Field(default=6.0, ge=2.5, le=30.0)
    mode: str = Field(default="incremental", pattern="^(initial|incremental)$")
    stop_on_seen_threshold: int = Field(default=10, ge=1, le=100)
    fixture_dir: Optional[str] = None
    collect_phone_numbers: bool = Field(
        default=False,
        description="Opt-in limited seller phone lookup using the connected Divar account.",
    )
    max_contact_fetches: int = Field(
        default=10,
        ge=1,
        le=25,
        description="Strict per-job cap on seller contact lookups (1-25).",
    )
    contact_delay_sec: float = Field(
        default=5.0,
        ge=4.0,
        le=30.0,
        description="Minimum delay in seconds between contact lookups (>= 4.0s).",
    )


class CrawlerScheduleUpdateRequest(BaseModel):
    """PUT /api/v1/crawler/schedule request payload."""

    enabled: bool = False
    schedule_type: str = Field(default="interval", pattern="^(interval|daily_hours)$")
    interval_minutes: int = Field(default=120, ge=10, le=10080)
    daily_hours: list[str] = Field(
        default_factory=lambda: ["08:00", "14:00", "20:00", "02:00"]
    )
    timezone: str = Field(default="Asia/Tehran")
    pause_on_restricted: bool = True
    crawl_config: ScheduleCrawlConfigSchema = Field(default_factory=ScheduleCrawlConfigSchema)

    @model_validator(mode="after")
    def validate_schedule_and_policy(self) -> "CrawlerScheduleUpdateRequest":
        resolve_timezone(self.timezone)
        self.daily_hours = normalize_daily_hours(self.daily_hours)
        if self.schedule_type == "daily_hours" and not self.daily_hours:
            raise ValueError("Provide at least one HH:MM slot when schedule_type is 'daily_hours'.")
        for d in self.crawl_config.districts:
            if not (1 <= int(d) <= 22):
                raise ValueError(f"District number must be between 1 and 22 (got {d}).")

        cfg = CrawlConfig(
            adapter=self.crawl_config.adapter,
            source=self.crawl_config.source,
            category=self.crawl_config.category,
            city=self.crawl_config.city,
            districts=self.crawl_config.districts,
            neighborhoods=self.crawl_config.neighborhoods,
            limit=self.crawl_config.limit,
            max_pages=self.crawl_config.max_pages,
            request_delay_sec=self.crawl_config.request_delay_sec,
            mode=self.crawl_config.mode,
            stop_on_seen_threshold=self.crawl_config.stop_on_seen_threshold,
            fixture_dir=self.crawl_config.fixture_dir,
            collect_phone_numbers=self.crawl_config.collect_phone_numbers,
            max_contact_fetches=self.crawl_config.max_contact_fetches,
            contact_delay_sec=self.crawl_config.contact_delay_sec,
        )
        try:
            validate_crawl_config(cfg)
        except CompliancePolicyError as exc:
            raise ValueError(str(exc)) from exc
        return self


class CrawlerScheduleResponse(BaseModel):
    """Serialized 24/7 scheduler configuration, status, and Tehran timestamps."""

    name: str
    enabled: bool
    schedule_type: str
    interval_minutes: int
    daily_hours: list[str]
    timezone: str
    crawl_config: dict[str, Any]
    pause_on_restricted: bool
    last_run_at: Optional[datetime] = None
    next_run_at: Optional[datetime] = None
    last_run_tehran: Optional[str] = None
    next_run_tehran: Optional[str] = None
    last_job_id: Optional[str] = None
    last_status: Optional[str] = None
    last_error: Optional[str] = None
    updated_at: datetime
    server_time_utc: datetime
    server_time_tehran: str
    message: Optional[str] = None
