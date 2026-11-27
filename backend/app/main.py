"""FastAPI application entrypoint for Divar Real Estate Data Collector."""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import get_settings
from backend.app.core.exceptions import register_exception_handlers
from backend.app.core.logging import configure_logging, get_logger
from backend.app.database.session import dispose_engine, get_db, init_engine

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize logging and database pool on startup; clean up on shutdown."""
    configure_logging()
    init_engine()
    logger.info("fastapi_startup_complete")
    yield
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
