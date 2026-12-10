"""Background worker managing non-blocking async collection tasks."""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import asdict
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.app.core.exceptions import (
    CompliancePolicyError,
    DomainError,
    JobConflictError,
    ResourceNotFoundError,
)
from backend.app.core.logging import get_logger
from backend.app.crawler.base import CrawlConfig, CrawlRunStats, DiscoveredListingRef, RawListingRecord
from backend.app.crawler.engine import CrawlerEngine
from backend.app.crawler.pipelines.location import LocationResolver
from backend.app.crawler.pipelines.processor import ListingProcessor
from backend.app.crawler.policy import validate_crawl_config
from backend.app.crawler.registry import AdapterRegistry
from backend.app.database.seed import seed_sources
from backend.app.repositories.job_repo import JobRepository
from backend.app.repositories.listing_repo import ListingRepository
from backend.app.repositories.neighborhood_repo import NeighborhoodRepository
from backend.app.services.divar_auth_service import DivarAuthService
from backend.app.services.quality_service import QualityService

logger = get_logger(__name__)


class CrawlerWorkerManager:
    """Runs one background crawl task at a time without blocking FastAPI's event loop."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        divar_auth_service: Optional[DivarAuthService] = None,
    ) -> None:
        self._session_factory = session_factory
        self._registry = AdapterRegistry()
        self._job_repo = JobRepository()
        self._listing_repo = ListingRepository()
        self._nb_repo = NeighborhoodRepository()
        self._quality_service = QualityService()
        self._divar_auth_service = divar_auth_service or DivarAuthService()

        self._active_task: Optional[asyncio.Task] = None
        self._active_engine: Optional[CrawlerEngine] = None
        self._active_job_id: Optional[str] = None

    @property
    def active_job_id(self) -> Optional[str]:
        return self._active_job_id

    @property
    def is_running(self) -> bool:
        return self._active_task is not None and not self._active_task.done()

    def active_state_label(self) -> Optional[str]:
        if not self.is_running or self._active_engine is None:
            return None
        return "paused" if self._active_engine.is_paused else "running"

    async def start_job(self, config: CrawlConfig) -> str:
        validate_crawl_config(config)
        if self.is_running:
            raise JobConflictError(
                f"Collection job '{self._active_job_id}' is already active."
            )

        job_id = f"job_{uuid.uuid4().hex[:12]}"
        adapter = self._registry.create(config.adapter)

        async with self._session_factory() as session:
            if config.collect_phone_numbers:
                auth_status = await self._divar_auth_service.get_status(session)
                if not auth_status["authenticated"]:
                    raise DomainError(
                        "Divar account login is required to collect seller phone numbers. "
                        "Please sign in on the Divar Account screen first.",
                        status_code=401,
                    )
                if auth_status["daily_quota_remaining"] <= 0:
                    raise CompliancePolicyError(
                        f"Daily contact safety quota reached "
                        f"({auth_status['daily_fetches_used']}/{auth_status['daily_quota_limit']}). "
                        "Disable phone collection or wait until daily quota resets."
                    )

            await seed_sources(session)
            await session.commit()
            await self._job_repo.create_job(
                session,
                job_id=job_id,
                source=config.source,
                adapter=config.adapter,
                mode=config.mode,
                category=config.category,
                config_json=asdict(config),
            )
            neighborhoods = await self._nb_repo.list_all(session)
            known_ids = (
                await self._listing_repo.get_known_listing_ids(session, config.source)
                if config.mode == "incremental"
                else set()
            )

        location_resolver = LocationResolver(neighborhoods)
        processor = ListingProcessor(location_resolver=location_resolver)

        allowed_districts = set(config.districts)
        allowed_nb_slugs = {s.strip() for s in config.neighborhoods if s.strip()}
        # Selecting all 22 Tehran districts means include all Tehran (even unmapped niche neighborhoods)
        if len(allowed_districts) >= 22 and not allowed_nb_slugs:
            allowed_districts = set()

        def ref_matches_scope(ref: DiscoveredListingRef) -> bool:
            if not allowed_districts and not allowed_nb_slugs:
                return True
            if not ref.neighborhood_raw:
                return True
            loc = location_resolver.resolve(
                city=config.city,
                neighborhood_raw=ref.neighborhood_raw,
            )
            if allowed_districts and loc.district_number in allowed_districts:
                return True
            if allowed_nb_slugs and (
                ref.neighborhood_raw in allowed_nb_slugs
                or (loc.neighborhood is not None and loc.neighborhood in allowed_nb_slugs)
            ):
                return True
            return False

        def record_matches_scope(raw: RawListingRecord, loc_district: Optional[int], loc_nb: Optional[str]) -> bool:
            if not allowed_districts and not allowed_nb_slugs:
                return True
            if allowed_districts and loc_district in allowed_districts:
                return True
            if allowed_nb_slugs and (
                raw.neighborhood_slug in allowed_nb_slugs
                or raw.neighborhood_raw in allowed_nb_slugs
                or (loc_nb is not None and loc_nb in allowed_nb_slugs)
            ):
                return True
            return False

        contact_state = {
            "attempts": 0,
            "fetched": 0,
            "halted": False,
            "cap_logged": False,
        }

        async def handle_record(raw: RawListingRecord) -> str:
            processed = processor.process(raw)
            if not record_matches_scope(raw, processed.district_number, processed.neighborhood):
                return "skipped"
            async with self._session_factory() as session:
                listing, outcome = await self._listing_repo.upsert_with_snapshot(
                    session, processed, job_id=job_id
                )

                if (
                    config.collect_phone_numbers
                    and not contact_state["halted"]
                    and not listing.contact_phone
                ):
                    if contact_state["attempts"] >= config.max_contact_fetches:
                        if not contact_state["cap_logged"]:
                            contact_state["cap_logged"] = True
                            await self._job_repo.add_log(
                                session,
                                job_id=job_id,
                                level="INFO",
                                event="contact_cap_reached",
                                message=(
                                    f"Reached per-job contact fetch cap "
                                    f"({config.max_contact_fetches}); continuing listing crawl without phone lookups."
                                ),
                                details={"fetched": contact_state["fetched"]},
                            )
                    else:
                        try:
                            contact_res = await self._divar_auth_service.fetch_contact_for_listing(
                                session,
                                listing.listing_id,
                                source=config.source,
                                min_delay_sec=config.contact_delay_sec,
                                respect_spacing=(config.adapter != "divar_fixture"),
                            )
                            if not contact_res["already_cached"]:
                                contact_state["attempts"] += 1
                            c_status = contact_res["contact_status"]
                            if c_status == "fetched" and contact_res["contact_phone"]:
                                contact_state["fetched"] += 1
                                await self._job_repo.add_log(
                                    session,
                                    job_id=job_id,
                                    level="INFO",
                                    event="contact_fetched",
                                    message=(
                                        f"Collected seller phone for {listing.listing_id} "
                                        f"({contact_state['attempts']}/{config.max_contact_fetches} job cap, "
                                        f"{contact_res['daily_fetches_used']}/{contact_res['daily_quota_limit']} daily)."
                                    ),
                                    details={"listing_id": listing.listing_id},
                                )
                            elif c_status in ("auth_required", "rate_limited", "captcha_required"):
                                contact_state["halted"] = True
                                await self._job_repo.add_log(
                                    session,
                                    job_id=job_id,
                                    level="WARNING",
                                    event="contact_fetch_halted",
                                    message=(
                                        f"Halted phone collection on {listing.listing_id} "
                                        f"({c_status}): {contact_res['message']}"
                                    ),
                                    details={"listing_id": listing.listing_id, "status": c_status},
                                )
                            else:
                                await self._job_repo.add_log(
                                    session,
                                    job_id=job_id,
                                    level="INFO",
                                    event="contact_unavailable",
                                    message=(
                                        f"No phone exposed for {listing.listing_id} ({c_status})."
                                    ),
                                    details={"listing_id": listing.listing_id, "status": c_status},
                                )
                        except (CompliancePolicyError, DomainError) as exc:
                            contact_state["halted"] = True
                            await self._job_repo.add_log(
                                session,
                                job_id=job_id,
                                level="WARNING",
                                event="contact_fetch_halted",
                                message=f"Halted phone collection cleanly: {exc.message}",
                                details={"listing_id": listing.listing_id},
                            )
                        except Exception as exc:
                            await self._job_repo.add_log(
                                session,
                                job_id=job_id,
                                level="ERROR",
                                event="contact_fetch_error",
                                message=f"Contact lookup failed for {listing.listing_id}: {exc}",
                                details={"listing_id": listing.listing_id},
                            )
            return outcome

        async def handle_log(
            level: str, event: str, message: str, details: Optional[dict[str, Any]] = None
        ) -> None:
            async with self._session_factory() as session:
                await self._job_repo.add_log(
                    session,
                    job_id=job_id,
                    level=level,
                    event=event,
                    message=message,
                    details=details,
                )

        async def handle_progress(stats: CrawlRunStats) -> None:
            async with self._session_factory() as session:
                await self._job_repo.update_progress(
                    session,
                    job_id,
                    stats,
                    limit_target=config.limit,
                    finished=False,
                )

        engine = CrawlerEngine(
            adapter=adapter,
            config=config,
            on_record=handle_record,
            on_log=handle_log,
            on_progress=handle_progress,
            existing_ids=known_ids,
            should_fetch_ref=ref_matches_scope,
        )
        self._active_engine = engine
        self._active_job_id = job_id

        async def runner() -> None:
            try:
                stats = await engine.run()
                async with self._session_factory() as session:
                    await self._job_repo.update_progress(
                        session,
                        job_id,
                        stats,
                        limit_target=config.limit,
                        finished=True,
                    )
                    await self._quality_service.generate_and_save_report(session, job_id=job_id)
            except Exception as exc:
                logger.exception("worker_task_crashed", job_id=job_id, error=str(exc))
                async with self._session_factory() as session:
                    await self._job_repo.set_status(session, job_id, "failed", str(exc))
            finally:
                if self._active_job_id == job_id:
                    self._active_engine = None
                    self._active_job_id = None
                    self._active_task = None

        self._active_task = asyncio.create_task(runner(), name=f"crawler-{job_id}")
        return job_id

    async def pause_job(self) -> str:
        if not self.is_running or self._active_engine is None or not self._active_job_id:
            raise JobConflictError("No running collection job to pause.")
        if self._active_engine.is_paused:
            raise JobConflictError("Collection job is already paused.")
        self._active_engine.pause()
        async with self._session_factory() as session:
            await self._job_repo.set_status(session, self._active_job_id, "paused")
            await self._job_repo.add_log(
                session,
                job_id=self._active_job_id,
                level="INFO",
                event="job_paused",
                message="Job paused by user.",
            )
        return self._active_job_id

    async def resume_job(self) -> str:
        if not self.is_running or self._active_engine is None or not self._active_job_id:
            raise JobConflictError("No paused collection job to resume.")
        if not self._active_engine.is_paused:
            raise JobConflictError("Collection job is not paused.")
        self._active_engine.resume()
        async with self._session_factory() as session:
            await self._job_repo.set_status(session, self._active_job_id, "running")
            await self._job_repo.add_log(
                session,
                job_id=self._active_job_id,
                level="INFO",
                event="job_resumed",
                message="Job resumed by user.",
            )
        return self._active_job_id

    async def stop_job(self) -> str:
        if not self.is_running or self._active_engine is None or not self._active_job_id:
            raise ResourceNotFoundError("No active collection job to stop.")
        job_id = self._active_job_id
        self._active_engine.request_stop()
        async with self._session_factory() as session:
            await self._job_repo.add_log(
                session,
                job_id=job_id,
                level="INFO",
                event="stop_requested",
                message="Stop requested by user; finishing current step cleanly.",
            )
        return job_id

    async def wait_for_current(self, timeout: float = 10.0) -> None:
        """Await active background job completion (used in tests and graceful shutdown)."""
        if self._active_task is not None:
            await asyncio.wait_for(asyncio.shield(self._active_task), timeout=timeout)

    async def shutdown(self) -> None:
        """Gracefully signal any active job to stop on FastAPI shutdown."""
        if self.is_running and self._active_engine is not None:
            self._active_engine.request_stop()
            try:
                await self.wait_for_current(timeout=5.0)
            except asyncio.TimeoutError:
                if self._active_task:
                    self._active_task.cancel()
