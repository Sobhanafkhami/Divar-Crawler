"""Polite public SSR HTML adapter for divar.ir."""

from __future__ import annotations

import asyncio
from typing import Optional

import httpx

from backend.app.core.config import Settings, get_settings
from backend.app.core.logging import get_logger
from backend.app.crawler.base import (
    AccessRestrictedError,
    CrawlConfig,
    DiscoveredListingRef,
    EmptySSRShellError,
    PageFetchResult,
    RawListingRecord,
    RobotsDisallowedError,
    SourceAdapter,
    TransientFetchError,
)
from backend.app.crawler.parsers.divar_parser import DivarParser
from backend.app.crawler.policy import (
    RobotsComplianceChecker,
    encode_safe_url,
    inspect_response_for_restriction,
)

logger = get_logger(__name__)

CATEGORY_PATHS: dict[str, str] = {
    "apartment_sell": "buy-apartment",
}


class DivarPublicSSRAdapter(SourceAdapter):
    """Collects publicly accessible Divar SSR pages while obeying robots.txt and rate limits."""

    adapter_name = "divar_public_ssr"
    source_code = "divar"
    BASE_URL = "https://divar.ir"

    def __init__(
        self,
        settings: Optional[Settings] = None,
        client: Optional[httpx.AsyncClient] = None,
        ssr_cooldown_sec: Optional[float] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._ssr_cooldown_sec = ssr_cooldown_sec
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(
            follow_redirects=True,
            timeout=self.settings.CRAWLER_REQUEST_TIMEOUT_SEC,
            headers={
                "User-Agent": self.settings.CRAWLER_USER_AGENT,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "fa-IR,fa;q=0.9,en;q=0.8",
            },
        )
        self._parser = DivarParser()
        self._robots = RobotsComplianceChecker(user_agent=self.settings.CRAWLER_USER_AGENT)
        self._last_request_ts: float = 0.0

    async def _ensure_robots_loaded(self) -> None:
        if not self.settings.CRAWLER_RESPECT_ROBOTS or self._robots.is_loaded:
            return
        robots_url = f"{self.BASE_URL}/robots.txt"
        resp = await self._client.get(robots_url)
        if resp.status_code >= 400:
            raise AccessRestrictedError(
                f"Failed to retrieve robots.txt (HTTP {resp.status_code}); stopping safely."
            )
        self._robots.load_from_text(resp.text)

    async def _polite_get(self, url: str, delay_sec: float) -> tuple[str, str]:
        await self._ensure_robots_loaded()
        safe = encode_safe_url(url)
        if self.settings.CRAWLER_RESPECT_ROBOTS and not self._robots.is_allowed(safe):
            raise RobotsDisallowedError(f"Blocked by robots.txt policy: {safe}")

        effective_delay = max(delay_sec, self.settings.CRAWLER_MIN_DELAY_SEC)
        loop = asyncio.get_running_loop()
        now = loop.time()
        elapsed = now - self._last_request_ts
        if self._last_request_ts > 0 and elapsed < effective_delay:
            await asyncio.sleep(effective_delay - elapsed)

        attempts = self.settings.CRAWLER_MAX_RETRIES + 1
        for attempt in range(1, attempts + 1):
            try:
                self._last_request_ts = loop.time()
                resp = await self._client.get(safe)
                inspect_response_for_restriction(resp.status_code, resp.text, str(resp.url))
                if resp.status_code >= 500:
                    raise TransientFetchError(
                        f"Upstream server error HTTP {resp.status_code} for {safe}"
                    )
                if resp.status_code >= 400:
                    raise AccessRestrictedError(
                        f"Unexpected HTTP {resp.status_code} for {safe}"
                    )
                return str(resp.url), resp.text
            except (AccessRestrictedError, RobotsDisallowedError):
                raise
            except (httpx.TimeoutException, httpx.TransportError, TransientFetchError) as exc:
                if attempt >= attempts:
                    raise TransientFetchError(
                        f"Failed after {attempts} attempts for {safe}: {exc}"
                    ) from exc
                backoff = min(10.0, 1.5 * attempt)
                logger.warning(
                    "transient_fetch_retry",
                    url=safe,
                    attempt=attempt,
                    backoff=backoff,
                    error=str(exc),
                )
                await asyncio.sleep(backoff)

        raise TransientFetchError(f"Unreachable fetch state for {safe}")

    def build_browse_url(self, config: CrawlConfig, page_number: int) -> str:
        cat_slug = CATEGORY_PATHS.get(config.category, "buy-apartment")
        base = f"{self.BASE_URL}/s/{config.city}/{cat_slug}"
        if page_number <= 1:
            return base
        return f"{base}?page={page_number - 1}"

    def _effective_cooldown(self, config: CrawlConfig) -> float:
        if self._ssr_cooldown_sec is not None:
            return self._ssr_cooldown_sec
        return max(20.0, config.request_delay_sec * 4.0)

    async def discover_page(self, config: CrawlConfig, page_number: int) -> PageFetchResult:
        url = self.build_browse_url(config, page_number)
        final_url, html = await self._polite_get(url, config.request_delay_sec)
        result = self._parser.parse_browse_page(html, page_number=page_number, page_url=final_url)
        if result.is_empty_ssr_shell:
            cooldown = self._effective_cooldown(config)
            logger.warning("ssr_cooldown_retry", kind="browse", url=final_url, cooldown_sec=cooldown)
            await asyncio.sleep(cooldown)
            final_url, html = await self._polite_get(url, config.request_delay_sec)
            result = self._parser.parse_browse_page(html, page_number=page_number, page_url=final_url)
        return result

    async def fetch_detail(
        self, ref: DiscoveredListingRef, config: CrawlConfig
    ) -> RawListingRecord:
        final_url, html = await self._polite_get(ref.url, config.request_delay_sec)
        try:
            return self._parser.parse_detail_page(
                html,
                source_url=final_url,
                fallback_ref=ref,
                category=config.category,
            )
        except EmptySSRShellError:
            cooldown = self._effective_cooldown(config)
            logger.warning("ssr_cooldown_retry", kind="detail", url=final_url, cooldown_sec=cooldown)
            await asyncio.sleep(cooldown)
            final_url, html = await self._polite_get(ref.url, config.request_delay_sec)
            return self._parser.parse_detail_page(
                html,
                source_url=final_url,
                fallback_ref=ref,
                category=config.category,
            )

    async def close(self) -> None:
        if self._owns_client:
            await self._client.aclose()
