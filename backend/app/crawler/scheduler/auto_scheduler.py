"""Non-blocking 24/7 background auto-scheduler integrated with CrawlerWorkerManager."""

from __future__ import annotations

import asyncio
import re
from datetime import datetime, timedelta, timezone, tzinfo
from typing import Any, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.app.core.exceptions import JobConflictError
from backend.app.core.logging import get_logger
from backend.app.crawler.base import CrawlConfig
from backend.app.crawler.policy import validate_crawl_config
from backend.app.crawler.scheduler.worker import CrawlerWorkerManager
from backend.app.models.crawler_schedule import CrawlerSchedule
from backend.app.repositories.job_repo import JobRepository
from backend.app.repositories.schedule_repo import ScheduleRepository

logger = get_logger(__name__)

MIN_INTERVAL_MINUTES = 10
MAX_INTERVAL_MINUTES = 10080  # 7 days
_TIME_HH_MM_RE = re.compile(r"^(\d{1,2}):(\d{2})$")
_TEHRAN_FIXED_TZ = timezone(timedelta(hours=3, minutes=30), name="Asia/Tehran")
_TERMINAL_JOB_STATES = {"completed", "stopped", "stopped_restricted", "failed"}


def ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    """Normalize naive (SQLite) or aware datetimes into UTC-aware datetimes."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def resolve_timezone(tz_name: str = "Asia/Tehran") -> tzinfo:
    """Resolve an IANA timezone name with safe static fallback for Asia/Tehran and UTC."""
    cleaned = (tz_name or "Asia/Tehran").strip()
    try:
        return ZoneInfo(cleaned)
    except (ZoneInfoNotFoundError, KeyError) as exc:
        if cleaned == "Asia/Tehran":
            return _TEHRAN_FIXED_TZ
        if cleaned.upper() == "UTC":
            return timezone.utc
        raise ValueError(f"Unsupported timezone '{cleaned}'.") from exc


def format_in_timezone(
    dt: Optional[datetime], tz_name: str = "Asia/Tehran"
) -> Optional[str]:
    """Format a UTC or naive datetime in the requested local timezone (ISO-8601)."""
    utc_dt = ensure_utc(dt)
    if utc_dt is None:
        return None
    tz = resolve_timezone(tz_name)
    return utc_dt.astimezone(tz).isoformat(timespec="seconds")


def normalize_daily_hours(hours: list[str]) -> list[str]:
    """Validate, zero-pad, deduplicate, and sort HH:MM time slots."""
    seen: set[str] = set()
    for raw in hours:
        token = str(raw).strip()
        if not token:
            continue
        match = _TIME_HH_MM_RE.match(token)
        if not match:
            raise ValueError(f"Invalid daily hour '{raw}'. Expected HH:MM (24-hour format).")
        hh = int(match.group(1))
        mm = int(match.group(2))
        if not (0 <= hh <= 23 and 0 <= mm <= 59):
            raise ValueError(f"Invalid daily hour '{raw}'. Hour must be 00-23 and minute 00-59.")
        seen.add(f"{hh:02d}:{mm:02d}")
    return sorted(seen)


def compute_next_run_at(
    *,
    enabled: bool,
    schedule_type: str,
    interval_minutes: int,
    daily_hours: list[str],
    tz_name: str = "Asia/Tehran",
    now_utc: Optional[datetime] = None,
) -> Optional[datetime]:
    """Compute the next UTC run timestamp for interval or Asia/Tehran daily hours modes."""
    if not enabled:
        return None

    base_utc = ensure_utc(now_utc) or datetime.now(timezone.utc)
    kind = (schedule_type or "interval").strip().lower()

    if kind == "interval":
        mins = int(interval_minutes)
        if mins < MIN_INTERVAL_MINUTES or mins > MAX_INTERVAL_MINUTES:
            raise ValueError(
                f"interval_minutes must be between {MIN_INTERVAL_MINUTES} and {MAX_INTERVAL_MINUTES}."
            )
        return (base_utc + timedelta(minutes=mins)).replace(microsecond=0)

    if kind == "daily_hours":
        slots = normalize_daily_hours(daily_hours)
        if not slots:
            raise ValueError("At least one valid HH:MM time is required for daily_hours schedule.")
        tz = resolve_timezone(tz_name)
        local_now = base_utc.astimezone(tz)
        for day_offset in (0, 1):
            target_date = local_now.date() + timedelta(days=day_offset)
            for slot in slots:
                hh, mm = (int(part) for part in slot.split(":"))
                candidate_local = datetime(
                    target_date.year,
                    target_date.month,
                    target_date.day,
                    hh,
                    mm,
                    0,
                    tzinfo=tz,
                )
                if candidate_local > local_now:
                    return candidate_local.astimezone(timezone.utc)
        raise RuntimeError("Failed to resolve next daily_hours timestamp.")

    raise ValueError(f"Unsupported schedule_type '{schedule_type}'.")


def build_crawl_config_from_dict(data: dict[str, Any]) -> CrawlConfig:
    """Construct and compliance-validate a CrawlConfig from persisted JSON."""
    payload = dict(data or {})
    districts_raw = payload.get("districts") or []
    neighborhoods_raw = payload.get("neighborhoods") or []

    cfg = CrawlConfig(
        adapter=str(payload.get("adapter") or "divar_public_ssr"),
        source=str(payload.get("source") or "divar"),
        category=str(payload.get("category") or "apartment_sell"),
        city=str(payload.get("city") or "tehran"),
        districts=[int(d) for d in districts_raw],
        neighborhoods=[str(n).strip() for n in neighborhoods_raw if str(n).strip()],
        limit=int(payload.get("limit", 50)),
        max_pages=int(payload.get("max_pages", 5)),
        request_delay_sec=float(payload.get("request_delay_sec", 6.0)),
        mode=str(payload.get("mode") or "incremental"),
        stop_on_seen_threshold=int(payload.get("stop_on_seen_threshold", 10)),
        fixture_dir=payload.get("fixture_dir"),
        collect_phone_numbers=bool(payload.get("collect_phone_numbers", False)),
        max_contact_fetches=int(payload.get("max_contact_fetches", 10)),
        contact_delay_sec=float(payload.get("contact_delay_sec", 5.0)),
    )
    validate_crawl_config(cfg)
    return cfg


async def sync_schedule_last_job_status(
    session: AsyncSession,
    schedule: CrawlerSchedule,
    job_repo: Optional[JobRepository] = None,
    schedule_repo: Optional[ScheduleRepository] = None,
) -> CrawlerSchedule:
    """Sync terminal status from the last scheduled job and pause on upstream restriction."""
    if not schedule.last_job_id or schedule.last_status not in {"running", "pending", None}:
        return schedule

    j_repo = job_repo or JobRepository()
    s_repo = schedule_repo or ScheduleRepository()

    job = await j_repo.get_job(session, schedule.last_job_id)
    if job is None or job.status not in _TERMINAL_JOB_STATES:
        return schedule

    if job.status == "stopped_restricted" and schedule.pause_on_restricted:
        reason = job.stop_reason or "Upstream site restricted access (403/429/CAPTCHA)."
        msg = f"Auto-scheduler disabled for safety after restriction: {reason}"
        await j_repo.add_log(
            session,
            job_id=job.job_id,
            level="WARNING",
            event="scheduler_auto_disabled_restricted",
            message=msg,
        )
        logger.warning(
            "scheduler_auto_disabled_restricted",
            job_id=job.job_id,
            reason=reason,
        )
        return await s_repo.record_status(
            session,
            schedule,
            last_status=job.status,
            last_error=msg,
            disable_schedule=True,
        )

    return await s_repo.record_status(
        session,
        schedule,
        last_status=job.status,
        last_error=job.stop_reason,
        disable_schedule=False,
    )


class CrawlerAutoScheduler:
    """Periodic async loop launching scheduled crawls via CrawlerWorkerManager without overlap."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        worker: CrawlerWorkerManager,
        tick_interval_sec: float = 20.0,
    ) -> None:
        self._session_factory = session_factory
        self._worker = worker
        self._tick_interval_sec = max(0.05, float(tick_interval_sec))
        self._schedule_repo = ScheduleRepository()
        self._job_repo = JobRepository()

        self._stop_event = asyncio.Event()
        self._task: Optional[asyncio.Task] = None
        self._busy_logged_for_job_id: Optional[str] = None

    @property
    def is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    def start(self) -> None:
        if self.is_running:
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(self._loop(), name="crawler-auto-scheduler")
        logger.info("auto_scheduler_started", tick_interval_sec=self._tick_interval_sec)

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task is not None:
            try:
                await asyncio.wait_for(self._task, timeout=5.0)
            except asyncio.TimeoutError:
                self._task.cancel()
                try:
                    await self._task
                except asyncio.CancelledError:
                    pass
            finally:
                self._task = None
        logger.info("auto_scheduler_stopped")

    async def _loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                await self.tick()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.exception("auto_scheduler_tick_error", error=str(exc))

            try:
                await asyncio.wait_for(
                    self._stop_event.wait(), timeout=self._tick_interval_sec
                )
            except asyncio.TimeoutError:
                continue

    async def tick(self, now_utc: Optional[datetime] = None) -> str:
        """Evaluate persisted schedule once and trigger a non-overlapping crawl if due."""
        now = ensure_utc(now_utc) or datetime.now(timezone.utc)

        async with self._session_factory() as session:
            schedule = await self._schedule_repo.get_or_create_default(session)
            schedule = await sync_schedule_last_job_status(
                session,
                schedule,
                job_repo=self._job_repo,
                schedule_repo=self._schedule_repo,
            )

            if not schedule.enabled:
                return "disabled"

            next_run = ensure_utc(schedule.next_run_at)
            if next_run is None:
                computed = compute_next_run_at(
                    enabled=True,
                    schedule_type=schedule.schedule_type,
                    interval_minutes=schedule.interval_minutes,
                    daily_hours=schedule.daily_hours or [],
                    tz_name=schedule.timezone,
                    now_utc=now,
                )
                await self._schedule_repo.save_settings(
                    session,
                    schedule,
                    enabled=schedule.enabled,
                    schedule_type=schedule.schedule_type,
                    interval_minutes=schedule.interval_minutes,
                    daily_hours=schedule.daily_hours or [],
                    timezone_name=schedule.timezone,
                    pause_on_restricted=schedule.pause_on_restricted,
                    crawl_config_json=schedule.crawl_config_json or {},
                    next_run_at=computed,
                )
                return "initialized"

            if now < next_run:
                return "not_due"

            if self._worker.is_running:
                active_id = self._worker.active_job_id or "active"
                msg = f"Scheduled run waiting: job '{active_id}' is still running."
                if self._busy_logged_for_job_id != active_id:
                    self._busy_logged_for_job_id = active_id
                    logger.warning("scheduler_skipped_worker_busy", active_job_id=active_id)
                    if self._worker.active_job_id:
                        await self._job_repo.add_log(
                            session,
                            job_id=self._worker.active_job_id,
                            level="WARNING",
                            event="scheduler_skipped_worker_busy",
                            message=msg,
                        )
                    await self._schedule_repo.record_status(
                        session,
                        schedule,
                        last_status="skipped_busy",
                        last_error=msg,
                    )
                return "skipped_busy"

            self._busy_logged_for_job_id = None
            cfg = build_crawl_config_from_dict(schedule.crawl_config_json or {})
            upcoming_next = compute_next_run_at(
                enabled=True,
                schedule_type=schedule.schedule_type,
                interval_minutes=schedule.interval_minutes,
                daily_hours=schedule.daily_hours or [],
                tz_name=schedule.timezone,
                now_utc=now,
            )

            try:
                job_id = await self._worker.start_job(cfg)
            except JobConflictError:
                return "skipped_busy"

            await self._schedule_repo.record_run_started(
                session,
                schedule,
                job_id=job_id,
                run_at=now,
                next_run_at=upcoming_next,
            )
            await self._job_repo.add_log(
                session,
                job_id=job_id,
                level="INFO",
                event="scheduler_job_started",
                message=(
                    f"Auto-scheduler triggered job {job_id} "
                    f"({schedule.schedule_type}, next run at {format_in_timezone(upcoming_next, schedule.timezone)})."
                ),
            )
            logger.info(
                "scheduler_job_started",
                job_id=job_id,
                schedule_type=schedule.schedule_type,
                next_run_at=upcoming_next.isoformat() if upcoming_next else None,
            )
            return "started"
