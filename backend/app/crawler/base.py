"""Base abstractions, data transfer objects, and crawler exceptions."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional


class CrawlerError(Exception):
    """Base crawler error."""


class AccessRestrictedError(CrawlerError):
    """Raised immediately on HTTP 401/403/429, CAPTCHA, or SSR unauthorized states."""


class RobotsDisallowedError(CrawlerError):
    """Raised when a target URL is blocked by robots.txt policy."""


class EmptySSRShellError(CrawlerError):
    """Raised when the source returns an empty client-side SPA shell without SSR listings."""


class TransientFetchError(CrawlerError):
    """Raised on temporary network/5xx issues eligible for limited retry."""


@dataclass
class CrawlConfig:
    """Configuration for a single collection job."""

    adapter: str = "divar_public_ssr"
    source: str = "divar"
    category: str = "apartment_sell"
    city: str = "tehran"
    districts: list[int] = field(default_factory=list)
    neighborhoods: list[str] = field(default_factory=list)
    limit: int = 50
    max_pages: int = 5
    request_delay_sec: float = 3.5
    mode: str = "incremental"  # "initial" or "incremental"
    stop_on_seen_threshold: int = 10
    fixture_dir: Optional[str] = None
    collect_phone_numbers: bool = False
    max_contact_fetches: int = 10
    contact_delay_sec: float = 5.0


@dataclass
class DiscoveredListingRef:
    """Lightweight reference discovered on a browse/search page."""

    listing_id: str
    url: str
    title: Optional[str] = None
    neighborhood_raw: Optional[str] = None
    area_hint: Optional[str] = None
    rooms_hint: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None


@dataclass
class PageFetchResult:
    """Result from fetching and parsing a single browse page."""

    page_number: int
    page_url: str
    refs: list[DiscoveredListingRef]
    has_next_page: bool = False
    is_empty_ssr_shell: bool = False


@dataclass
class RawListingRecord:
    """Raw extracted listing fields prior to normalization and quality scoring."""

    listing_id: str
    source: str
    source_url: str
    category: str
    title: Optional[str] = None
    published_at_raw: Optional[str] = None
    published_at: Optional[datetime] = None

    city: str = "تهران"
    neighborhood_raw: Optional[str] = None
    neighborhood_slug: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    geo_precision: Optional[str] = None
    geo_radius_m: Optional[int] = None

    property_type: str = "apartment"
    area_raw: Optional[str] = None
    bedrooms_raw: Optional[str] = None
    construction_year_raw: Optional[str] = None
    floor_raw: Optional[str] = None
    elevator: Optional[bool] = None
    parking: Optional[bool] = None
    storage: Optional[bool] = None
    balcony: Optional[bool] = None

    price_raw: Optional[str] = None
    price_per_sqm_raw: Optional[str] = None
    price_numeric_hint: Optional[int] = None
    price_type_hint: Optional[str] = None

    description: Optional[str] = None
    raw_payload: dict[str, Any] = field(default_factory=dict)


@dataclass
class CrawlRunStats:
    """Verified counters returned by CrawlerEngine."""

    status: str = "completed"
    stop_reason: Optional[str] = None
    pages_fetched: int = 0
    records_discovered: int = 0
    records_processed: int = 0
    records_saved: int = 0
    records_updated: int = 0
    records_rejected: int = 0
    error_count: int = 0


class SourceAdapter(ABC):
    """Abstract adapter interface enabling multi-platform and multi-category support."""

    adapter_name: str
    source_code: str

    @abstractmethod
    async def discover_page(self, config: CrawlConfig, page_number: int) -> PageFetchResult:
        """Fetch and parse one browse page, returning discovered listing references."""

    @abstractmethod
    async def fetch_detail(
        self, ref: DiscoveredListingRef, config: CrawlConfig
    ) -> RawListingRecord:
        """Fetch and parse one listing detail page."""

    async def close(self) -> None:
        """Release underlying HTTP or client resources."""
        return None
