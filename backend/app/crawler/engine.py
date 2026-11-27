"""Asynchronous crawler execution engine supporting pause, resume, stop, and incremental mode."""

from __future__ import annotations

import asyncio
from typing import Any, Awaitable, Callable, Optional

from backend.app.crawler.base import (
    AccessRestrictedError,
    CrawlConfig,
    CrawlRunStats,
    EmptySSRShellError,
    RawListingRecord,
    RobotsDisallowedError,
    SourceAdapter,
)
from backend.app.crawler.policy import validate_crawl_config

RecordHandler = Callable[[RawListingRecord], Awaitable[str]]
LogHandler = Callable[[str, str, str, Optional[dict[str, Any]]], Awaitable[None]]
ProgressHandler = Callable[[CrawlRunStats], Awaitable[None]]
RefFilterHandler = Callable[[Any], bool]


class CrawlerEngine:
    """Coordinates page discovery, detail fetching, cooperative pause/stop, and counters."""

    def __init__(
        self,
        adapter: SourceAdapter,
        config: CrawlConfig,
        on_record: RecordHandler,
        on_log: Optional[LogHandler] = None,
        on_progress: Optional[ProgressHandler] = None,
        existing_ids: Optional[set[str]] = None,
        should_fetch_ref: Optional[RefFilterHandler] = None,
    ) -> None:
        validate_crawl_config(config)
        self.adapter = adapter
        self.config = config
        self.on_record = on_record
        self.on_log = on_log
        self.on_progress = on_progress
        self.existing_ids = existing_ids or set()
        self.should_fetch_ref = should_fetch_ref

        self._pause_event = asyncio.Event()
        self._pause_event.set()  # Set means running (not paused)
        self._stop_requested = False
        self.stats = CrawlRunStats(status="running")

    @property
    def is_paused(self) -> bool:
        return not self._pause_event.is_set()

    def pause(self) -> None:
        self._pause_event.clear()

    def resume(self) -> None:
        self._pause_event.set()

    def request_stop(self) -> None:
        self._stop_requested = True
        self._pause_event.set()  # Unblock wait if paused

    async def _emit_log(
        self,
        level: str,
        event: str,
        message: str,
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        if self.on_log is not None:
            await self.on_log(level, event, message, details)

    async def _emit_progress(self) -> None:
        if self.on_progress is not None:
            await self.on_progress(self.stats)

    async def _wait_if_paused(self) -> bool:
        """Wait while paused; return True if a stop was requested."""
        while not self._pause_event.is_set():
            if self._stop_requested:
                return True
            await asyncio.sleep(0.1)
        return self._stop_requested

    async def run(self) -> CrawlRunStats:
        """Execute collection lifecycle and return verified job statistics."""
        consecutive_seen = 0
        seen_in_run: set[str] = set()

        await self._emit_log(
            "INFO",
            "job_started",
            f"Started collection with adapter={self.config.adapter}, mode={self.config.mode}",
            {
                "limit": self.config.limit,
                "max_pages": self.config.max_pages,
                "delay_sec": self.config.request_delay_sec,
            },
        )

        try:
            for page_num in range(1, self.config.max_pages + 1):
                if await self._wait_if_paused():
                    self.stats.status = "stopped"
                    self.stats.stop_reason = "Stopped by user request."
                    break

                if self.stats.records_processed >= self.config.limit:
                    break

                page_result = await self.adapter.discover_page(self.config, page_num)
                self.stats.pages_fetched += 1

                if page_result.is_empty_ssr_shell:
                    await self._emit_log(
                        "WARNING",
                        "ssr_empty_shell",
                        f"Page {page_num} returned an empty SSR shell; halting pagination safely.",
                        {"page_url": page_result.page_url},
                    )
                    if page_num == 1 and self.stats.records_discovered == 0:
                        self.stats.stop_reason = (
                            "Source returned empty SSR shell on initial page without listings."
                        )
                    else:
                        self.stats.stop_reason = (
                            f"Pagination ended at page {page_num} due to empty SSR shell."
                        )
                    break

                if not page_result.refs:
                    await self._emit_log(
                        "INFO",
                        "no_more_listings",
                        f"No listings discovered on page {page_num}.",
                    )
                    break

                self.stats.records_discovered += len(page_result.refs)
                await self._emit_log(
                    "INFO",
                    "page_discovered",
                    f"Page {page_num}: discovered {len(page_result.refs)} listing references.",
                    {"page_url": page_result.page_url},
                )
                await self._emit_progress()

                for ref in page_result.refs:
                    if await self._wait_if_paused():
                        self.stats.status = "stopped"
                        self.stats.stop_reason = "Stopped by user request."
                        break

                    if self.stats.records_processed >= self.config.limit:
                        break

                    if ref.listing_id in seen_in_run:
                        continue
                    seen_in_run.add(ref.listing_id)

                    if self.should_fetch_ref is not None and not self.should_fetch_ref(ref):
                        continue

                    if (
                        self.config.mode == "incremental"
                        and ref.listing_id in self.existing_ids
                    ):
                        consecutive_seen += 1
                    else:
                        consecutive_seen = 0

                    if (
                        self.config.mode == "incremental"
                        and consecutive_seen >= self.config.stop_on_seen_threshold
                    ):
                        self.stats.stop_reason = (
                            f"Incremental collection stopped after {consecutive_seen} "
                            "consecutive previously seen listings."
                        )
                        await self._emit_log(
                            "INFO",
                            "incremental_threshold_reached",
                            self.stats.stop_reason,
                        )
                        self.stats.status = "completed"
                        await self._emit_progress()
                        return self.stats

                    try:
                        raw_record = await self.adapter.fetch_detail(ref, self.config)
                        outcome = await self.on_record(raw_record)
                        self.stats.records_processed += 1
                        if outcome == "saved":
                            self.stats.records_saved += 1
                        elif outcome == "updated":
                            self.stats.records_updated += 1
                        elif outcome == "rejected":
                            self.stats.records_rejected += 1
                    except (AccessRestrictedError, RobotsDisallowedError, EmptySSRShellError):
                        raise
                    except Exception as exc:
                        self.stats.error_count += 1
                        await self._emit_log(
                            "ERROR",
                            "listing_processing_error",
                            f"Failed processing listing {ref.listing_id}: {exc}",
                            {"listing_id": ref.listing_id, "url": ref.url},
                        )

                    await self._emit_progress()

                if self._stop_requested or not page_result.has_next_page:
                    break

            if self.stats.status == "running":
                self.stats.status = "completed"

        except (AccessRestrictedError, RobotsDisallowedError) as exc:
            self.stats.status = "stopped_restricted"
            self.stats.stop_reason = str(exc)
            self.stats.error_count += 1
            await self._emit_log("WARNING", "access_restricted", str(exc))
        except EmptySSRShellError as exc:
            self.stats.status = "completed" if self.stats.records_processed > 0 else "stopped_restricted"
            self.stats.stop_reason = (
                f"{exc} — Stopped cleanly without saving incomplete SPA shells. "
                "Increase Request Delay (10-20s) or pause briefly before incremental resume."
            )
            await self._emit_log("WARNING", "ssr_empty_shell", self.stats.stop_reason)
        except Exception as exc:
            self.stats.status = "failed"
            self.stats.stop_reason = str(exc)
            self.stats.error_count += 1
            await self._emit_log("ERROR", "job_failed", str(exc))
        finally:
            await self.adapter.close()
            await self._emit_log(
                "INFO",
                "job_finished",
                f"Job finished with status={self.stats.status}",
                {
                    "discovered": self.stats.records_discovered,
                    "processed": self.stats.records_processed,
                    "saved": self.stats.records_saved,
                    "updated": self.stats.records_updated,
                    "rejected": self.stats.records_rejected,
                    "errors": self.stats.error_count,
                },
            )
            await self._emit_progress()

        return self.stats
