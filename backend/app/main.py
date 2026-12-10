"""FastAPI application entrypoint for Divar Real Estate Data Collector."""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.v1.router import api_v1_router
from backend.app.core.config import get_settings
from backend.app.core.exceptions import register_exception_handlers
from backend.app.core.logging import configure_logging, get_logger
from backend.app.crawler.scheduler.auto_scheduler import CrawlerAutoScheduler
from backend.app.crawler.scheduler.contact_queue import ContactQueueManager
from backend.app.crawler.scheduler.worker import CrawlerWorkerManager
from backend.app.database.session import dispose_engine, get_db, get_session_factory, init_engine
from backend.app.services.divar_auth_service import DivarAuthService

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize logging, DB pool, worker manager, contact queue, and 24/7 auto-scheduler."""
    configure_logging()
    init_engine()
    settings = get_settings()
    if getattr(app.state, "divar_auth_service", None) is None:
        app.state.divar_auth_service = DivarAuthService(settings=settings)
    if getattr(app.state, "worker_manager", None) is None:
        app.state.worker_manager = CrawlerWorkerManager(
            get_session_factory(),
            divar_auth_service=app.state.divar_auth_service,
        )
    if getattr(app.state, "contact_queue_manager", None) is None:
        app.state.contact_queue_manager = ContactQueueManager(
            get_session_factory(),
            divar_auth_service=app.state.divar_auth_service,
            settings=settings,
        )
    if getattr(app.state, "auto_scheduler", None) is None:
        app.state.auto_scheduler = CrawlerAutoScheduler(
            get_session_factory(),
            app.state.worker_manager,
            tick_interval_sec=settings.SCHEDULER_TICK_INTERVAL_SEC,
        )
    app.state.auto_scheduler.start()
    logger.info("fastapi_startup_complete")
    yield
    scheduler: CrawlerAutoScheduler | None = getattr(app.state, "auto_scheduler", None)
    if scheduler is not None:
        await scheduler.stop()
    contact_queue: ContactQueueManager | None = getattr(app.state, "contact_queue_manager", None)
    if contact_queue is not None:
        await contact_queue.shutdown()
    worker: CrawlerWorkerManager | None = getattr(app.state, "worker_manager", None)
    if worker is not None:
        await worker.shutdown()
    await dispose_engine()
    logger.info("fastapi_shutdown_complete")


def create_app() -> FastAPI:
    """Application factory creating the configured FastAPI instance."""
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version="0.1.0",
        description=(
            "Production-oriented data collection, normalization, historical snapshot tracking, "
            "and ML dataset preparation API for Tehran housing listings."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)
    app.include_router(api_v1_router)

    @app.get("/health", tags=["System"])
    async def health_check(db: AsyncSession = Depends(get_db)) -> dict:
        """Verify API and database connectivity."""
        db_ok = False
        try:
            await db.execute(text("SELECT 1"))
            db_ok = True
        except Exception as exc:
            logger.warning("health_db_check_failed", error=str(exc))
        return {
            "status": "ok" if db_ok else "degraded",
            "database": "connected" if db_ok else "unavailable",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "version": "0.1.0",
        }

    return app


app = create_app()
