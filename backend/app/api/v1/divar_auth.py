"""Divar account authentication, session management, and safety quota REST endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.deps import get_divar_auth_service
from backend.app.core.security import verify_api_key
from backend.app.database.session import get_db
from backend.app.schemas.divar_auth import (
    DivarAuthActionResponse,
    DivarAuthSettingsPayload,
    DivarAuthStatusResponse,
    DivarOtpConfirmPayload,
    DivarOtpRequestPayload,
    DivarOtpRequestResponse,
    DivarTokenImportPayload,
)
from backend.app.services.divar_auth_service import DivarAuthService

router = APIRouter(
    prefix="/divar-auth",
    tags=["Divar Account"],
    dependencies=[Depends(verify_api_key)],
)


@router.get("/status", response_model=DivarAuthStatusResponse)
async def get_divar_auth_status(
    db: AsyncSession = Depends(get_db),
    service: DivarAuthService = Depends(get_divar_auth_service),
) -> DivarAuthStatusResponse:
    res = await service.get_status(db)
    return DivarAuthStatusResponse(**res)


@router.post("/otp/request", response_model=DivarOtpRequestResponse)
async def request_divar_otp(
    payload: DivarOtpRequestPayload,
    db: AsyncSession = Depends(get_db),
    service: DivarAuthService = Depends(get_divar_auth_service),
) -> DivarOtpRequestResponse:
    res = await service.request_otp(db, payload.phone)
    return DivarOtpRequestResponse(**res)


@router.post("/otp/confirm", response_model=DivarAuthActionResponse)
async def confirm_divar_otp(
    payload: DivarOtpConfirmPayload,
    db: AsyncSession = Depends(get_db),
    service: DivarAuthService = Depends(get_divar_auth_service),
) -> DivarAuthActionResponse:
    res = await service.confirm_otp(db, payload.phone, payload.code)
    return DivarAuthActionResponse(**res)


@router.post("/token", response_model=DivarAuthActionResponse)
async def import_divar_token(
    payload: DivarTokenImportPayload,
    db: AsyncSession = Depends(get_db),
    service: DivarAuthService = Depends(get_divar_auth_service),
) -> DivarAuthActionResponse:
    res = await service.import_token(
        db,
        payload.token_input,
        phone_hint=payload.phone_hint,
    )
    return DivarAuthActionResponse(**res)


@router.put("/settings", response_model=DivarAuthActionResponse)
async def update_divar_auth_settings(
    payload: DivarAuthSettingsPayload,
    db: AsyncSession = Depends(get_db),
    service: DivarAuthService = Depends(get_divar_auth_service),
) -> DivarAuthActionResponse:
    res = await service.update_settings(db, daily_quota_limit=payload.daily_quota_limit)
    return DivarAuthActionResponse(**res)


@router.post("/logout", response_model=DivarAuthActionResponse)
async def logout_divar_account(
    db: AsyncSession = Depends(get_db),
    service: DivarAuthService = Depends(get_divar_auth_service),
) -> DivarAuthActionResponse:
    res = await service.logout(db)
    return DivarAuthActionResponse(**res)
