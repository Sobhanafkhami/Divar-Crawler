"""Deterministic offline fixture adapter using the real DivarParser."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Optional

from backend.app.core.config import PROJECT_ROOT
from backend.app.crawler.base import (
    CrawlConfig,
    DiscoveredListingRef,
    PageFetchResult,
    RawListingRecord,
    SourceAdapter,
)
from backend.app.crawler.parsers.divar_parser import DivarParser
from backend.app.crawler.policy import inspect_response_for_restriction

DEFAULT_FIXTURE_DIR = PROJECT_ROOT / "tests" / "fixtures" / "divar_ssr"


class DivarFixtureAdapter(SourceAdapter):
    """Replays saved/sanitized Divar SSR HTML fixtures through DivarParser."""

    adapter_name = "divar_fixture"
    source_code = "divar"

    def __init__(self, fixture_dir: Optional[str | Path] = None) -> None:
        self._default_dir = Path(fixture_dir) if fixture_dir else DEFAULT_FIXTURE_DIR
        self._parser = DivarParser()

    def _resolve_dir(self, config: CrawlConfig) -> Path:
        return Path(config.fixture_dir) if config.fixture_dir else self._default_dir

    async def discover_page(self, config: CrawlConfig, page_number: int) -> PageFetchResult:
        base_dir = self._resolve_dir(config)
        page_path = base_dir / f"browse_page_{page_number}.html"
        if not page_path.exists():
            return PageFetchResult(
                page_number=page_number,
                page_url=f"https://divar.ir/s/{config.city}/buy-apartment?page={page_number}",
                refs=[],
                has_next_page=False,
                is_empty_ssr_shell=False,
            )
        await asyncio.sleep(0.05)
        html = page_path.read_text(encoding="utf-8")
        page_url = f"https://divar.ir/s/{config.city}/buy-apartment?page={page_number}"
        inspect_response_for_restriction(200, html, page_url)
        result = self._parser.parse_browse_page(html, page_number=page_number, page_url=page_url)
        next_path = base_dir / f"browse_page_{page_number + 1}.html"
        if next_path.exists() and not result.is_empty_ssr_shell:
            result.has_next_page = True
        return result

    async def fetch_detail(
        self, ref: DiscoveredListingRef, config: CrawlConfig
    ) -> RawListingRecord:
        base_dir = self._resolve_dir(config)
        detail_path = base_dir / "details" / f"{ref.listing_id}.html"
        if not detail_path.exists():
            raise FileNotFoundError(f"Fixture detail HTML missing for token {ref.listing_id}")
        await asyncio.sleep(0.05)
        html = detail_path.read_text(encoding="utf-8")
        inspect_response_for_restriction(200, html, ref.url)
        return self._parser.parse_detail_page(
            html,
            source_url=ref.url,
            fallback_ref=ref,
            category=config.category,
        )
