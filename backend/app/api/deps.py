"""Shared FastAPI dependencies for DB sessions and background worker access."""

from __future__ import annotations

from fastapi import Request

from backend.app.crawler.scheduler.contact_queue import ContactQueueManager
from backend.app.crawler.scheduler.worker import CrawlerWorkerManager
from backend.app.database.session import get_session_factory
from backend.app.services.divar_auth_service import DivarAuthService


def get_divar_auth_service(request: Request) -> DivarAuthService:
    """Return shared DivarAuthService stored on app.state."""
    svc = getattr(request.app.state, "divar_auth_service", None)
    if svc is None:
        svc = DivarAuthService()
        request.app.state.divar_auth_service = svc
    return svc


def get_worker_manager(request: Request) -> CrawlerWorkerManager:
    """Return active CrawlerWorkerManager stored on app.state."""
    manager = getattr(request.app.state, "worker_manager", None)
    if manager is None:
        manager = CrawlerWorkerManager(
            get_session_factory(),
            divar_auth_service=get_divar_auth_service(request),
        )
        request.app.state.worker_manager = manager
    return manager


def get_contact_queue_manager(request: Request) -> ContactQueueManager:
    """Return active ContactQueueManager stored on app.state."""
    queue_mgr = getattr(request.app.state, "contact_queue_manager", None)
    if queue_mgr is None:
        queue_mgr = ContactQueueManager(
            get_session_factory(),
            divar_auth_service=get_divar_auth_service(request),
        )
        request.app.state.contact_queue_manager = queue_mgr
    return queue_mgr
