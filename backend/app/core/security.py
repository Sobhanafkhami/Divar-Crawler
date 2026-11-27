"""API access control dependencies."""

from __future__ import annotations

import secrets
from typing import Optional

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import APIKeyHeader

from backend.app.core.config import Settings, get_settings

_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def verify_api_key(
    provided_key: Optional[str] = Security(_api_key_header),
    settings: Settings = Depends(get_settings),
) -> None:
    """Enforce X-API-Key authentication whenever API_KEY is configured."""
    expected = settings.API_KEY.strip()
    if not expected:
        return
    if not provided_key or not secrets.compare_digest(provided_key, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-API-Key header.",
        )
