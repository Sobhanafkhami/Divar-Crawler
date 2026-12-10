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
