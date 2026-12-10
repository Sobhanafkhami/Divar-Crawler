"""Divar account authentication, session management, and safety quota REST endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.deps import get_contact_queue_manager, get_divar_auth_service
from backend.app.core.security import verify_api_key
from backend.app.crawler.scheduler.contact_queue import ContactQueueConfig, ContactQueueManager
from backend.app.database.session import get_db
from backend.app.schemas.divar_auth import (
    ContactQueueActionResponse,
    ContactQueuePreviewResponse,
    ContactQueueRequest,
    ContactQueueStatusResponse,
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


def _to_queue_config(payload: ContactQueueRequest) -> ContactQueueConfig:
    return ContactQueueConfig(
        mode=payload.mode,
        max_items=payload.max_items,
        delay_sec=payload.delay_sec,
        skip_unavailable=payload.skip_unavailable,
        search=payload.search,
        district=payload.district,
        neighborhood=payload.neighborhood,
        min_price=payload.min_price,
        max_price=payload.max_price,
        min_area=payload.min_area,
        max_area=payload.max_area,
        bedrooms=payload.bedrooms,
        is_valid=payload.is_valid,
    )


@router.post("/queue/preview", response_model=ContactQueuePreviewResponse)
async def preview_contact_queue(
    payload: ContactQueueRequest,
    db: AsyncSession = Depends(get_db),
    queue_mgr: ContactQueueManager = Depends(get_contact_queue_manager),
) -> ContactQueuePreviewResponse:
    res = await queue_mgr.preview_queue(db, _to_queue_config(payload))
    return ContactQueuePreviewResponse(**res)


@router.post(
    "/queue/start",
    response_model=ContactQueueStatusResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def start_contact_queue(
    payload: ContactQueueRequest,
    queue_mgr: ContactQueueManager = Depends(get_contact_queue_manager),
) -> ContactQueueStatusResponse:
    res = await queue_mgr.start_queue(_to_queue_config(payload))
    return ContactQueueStatusResponse(**res)


@router.post("/queue/pause", response_model=ContactQueueActionResponse)
async def pause_contact_queue(
    queue_mgr: ContactQueueManager = Depends(get_contact_queue_manager),
) -> ContactQueueActionResponse:
    return ContactQueueActionResponse(**queue_mgr.pause())


@router.post("/queue/resume", response_model=ContactQueueActionResponse)
async def resume_contact_queue(
    queue_mgr: ContactQueueManager = Depends(get_contact_queue_manager),
) -> ContactQueueActionResponse:
    return ContactQueueActionResponse(**queue_mgr.resume())


@router.post("/queue/stop", response_model=ContactQueueActionResponse)
async def stop_contact_queue(
    queue_mgr: ContactQueueManager = Depends(get_contact_queue_manager),
) -> ContactQueueActionResponse:
    return ContactQueueActionResponse(**queue_mgr.stop())


@router.get("/queue/status", response_model=ContactQueueStatusResponse)
async def get_contact_queue_status(
    db: AsyncSession = Depends(get_db),
    queue_mgr: ContactQueueManager = Depends(get_contact_queue_manager),
) -> ContactQueueStatusResponse:
    res = await queue_mgr.get_status(db)
    return ContactQueueStatusResponse(**res)
