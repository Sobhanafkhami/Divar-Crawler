"""Pydantic schemas for Divar account authentication, session status, and contact lookup."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class DivarAuthStatusResponse(BaseModel):
    """Non-sensitive status view of the persisted Divar account session."""

    authenticated: bool
    status: str  # logged_out | pending_otp | authenticated | expired | rate_limited
    auth_method: str
    phone_masked: Optional[str] = None
    token_preview: Optional[str] = None
    has_device_id: bool = False
    token_expires_at: Optional[datetime] = None
    is_token_expired: bool = False
    daily_quota_limit: int
    daily_fetches_used: int
    daily_quota_remaining: int
    quota_reset_date: Optional[str] = None
    total_fetches: int
    last_verified_at: Optional[datetime] = None
    last_fetch_at: Optional[datetime] = None
    status_message: Optional[str] = None
    updated_at: datetime


class DivarOtpRequestPayload(BaseModel):
    phone: str = Field(..., min_length=10, max_length=20, description="Iranian mobile number (09xxxxxxxxx)")


class DivarOtpRequestResponse(BaseModel):
    ok: bool
    status: str
    message: str
    session: DivarAuthStatusResponse


class DivarOtpConfirmPayload(BaseModel):
    phone: str = Field(..., min_length=10, max_length=20)
    code: str = Field(..., min_length=3, max_length=12)


class DivarTokenImportPayload(BaseModel):
    token_input: str = Field(
        ...,
        min_length=10,
        description="Divar 'token' cookie value, full Cookie header, Authorization header, or cURL command.",
    )
    phone_hint: Optional[str] = Field(
        default=None,
        max_length=20,
        description="Optional Iranian mobile number label for identifying the connected account.",
    )


class DivarAuthActionResponse(BaseModel):
    ok: bool
    status: str
    message: str
    session: DivarAuthStatusResponse


class DivarAuthSettingsPayload(BaseModel):
    daily_quota_limit: int = Field(default=25, ge=1, le=50)


class ListingContactFetchResponse(BaseModel):
    """Result of an on-demand authenticated seller contact fetch for one listing."""

    listing_id: str
    ok: bool
    contact_status: str
    contact_phone: Optional[str] = None
    contact_fetched_at: Optional[datetime] = None
    already_cached: bool = False
    message: str
    daily_fetches_used: int
    daily_quota_limit: int
    daily_quota_remaining: int


class ContactQueueRequest(BaseModel):
    """Request payload for previewing or starting a capped contact lookup queue."""

    mode: str = Field(
        default="all_unfetched",
        pattern="^(all_unfetched|filtered)$",
        description="'all_unfetched' for recent unfetched listings or 'filtered' for targeted criteria.",
    )
    max_items: int = Field(
        default=10,
        ge=1,
        le=25,
        description="Hard safety cap on listings processed per queue run (1-25).",
    )
    delay_sec: float = Field(
        default=15.0,
        ge=4.0,
        le=120.0,
        description="Polite spacing in seconds between consecutive lookups (4.0-120.0s).",
    )
    skip_unavailable: bool = Field(
        default=True,
        description="Skip listings previously marked chat-only, hidden, or 404.",
    )
    # Optional filters (used when mode == "filtered")
    search: Optional[str] = None
    district: Optional[str] = None
    neighborhood: Optional[str] = None
    min_price: Optional[int] = Field(default=None, ge=0)
    max_price: Optional[int] = Field(default=None, ge=0)
    min_area: Optional[float] = Field(default=None, ge=0)
    max_area: Optional[float] = Field(default=None, ge=0)
    bedrooms: Optional[int] = Field(default=None, ge=0)
    is_valid: Optional[bool] = None


class ContactQueueSampleItem(BaseModel):
    listing_id: str
    title: Optional[str] = None
    district: Optional[str] = None
    neighborhood: Optional[str] = None
    price_amount: Optional[int] = None


class ContactQueuePreviewResponse(BaseModel):
    mode: str
    authenticated: bool
    matched_total: int
    requested_max_items: int
    daily_quota_remaining: int
    daily_quota_limit: int
    effective_queue_size: int
    delay_sec: float
    estimated_duration_sec: float
    sample_listings: list[ContactQueueSampleItem] = Field(default_factory=list)


class ContactQueueEventRead(BaseModel):
    timestamp: datetime
    level: str
    event: str
    message: str
    listing_id: Optional[str] = None
    contact_phone: Optional[str] = None


class ContactQueueStatusResponse(BaseModel):
    is_running: bool
    queue_id: Optional[str] = None
    mode: str
    status: str
    stop_reason: Optional[str] = None
    delay_sec: float
    matched_total: int
    queued_total: int
    processed: int
    fetched: int
    unavailable: int
    errors: int
    progress_percent: float
    current_listing_id: Optional[str] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    daily_fetches_used: int
    daily_quota_limit: int
    daily_quota_remaining: int
    recent_events: list[ContactQueueEventRead] = Field(default_factory=list)


class ContactQueueActionResponse(BaseModel):
    queue_id: str
    status: str
    message: str
