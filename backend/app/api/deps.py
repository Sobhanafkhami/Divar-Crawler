"""Shared FastAPI dependencies for DB sessions and background worker access."""

from __future__ import annotations

from fastapi import Request

from backend.app.crawler.scheduler.worker import CrawlerWorkerManager
from backend.app.database.session import get_session_factory


def get_worker_manager(request: Request) -> CrawlerWorkerManager:
    """Return active CrawlerWorkerManager stored on app.state."""
    manager = getattr(request.app.state, "worker_manager", None)
    if manager is None:
        manager = CrawlerWorkerManager(get_session_factory())
        request.app.state.worker_manager = manager
    return manager
