"""Shared pytest fixtures for async database and FastAPI integration tests."""

from __future__ import annotations

from collections.abc import AsyncGenerator

import httpx
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.app.crawler.scheduler.worker import CrawlerWorkerManager
from backend.app.database.base import Base
from backend.app.database.seed import seed_all
from backend.app.database.session import get_db
from backend.app.main import create_app


@pytest_asyncio.fixture
async def test_db_factory() -> AsyncGenerator[async_sessionmaker[AsyncSession], None]:
    """Create a fresh SQLite async database with full schema and seeded reference data."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(
        bind=engine, class_=AsyncSession, expire_on_commit=False, autoflush=False
    )
    async with factory() as session:
        await seed_all(session)

    yield factory

    await engine.dispose()


@pytest_asyncio.fixture
async def api_client(
    test_db_factory: async_sessionmaker[AsyncSession],
) -> AsyncGenerator[tuple[httpx.AsyncClient, CrawlerWorkerManager], None]:
    """Yield an async HTTPX client wired to FastAPI + test SQLite DB + isolated worker."""
    app = create_app()
    worker = CrawlerWorkerManager(test_db_factory)
    app.state.worker_manager = worker

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with test_db_factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client, worker

    await worker.shutdown()
