"""Compliance guardrails: robots.txt enforcement, rate limits, and restriction detection."""

from __future__ import annotations

import re
import urllib.parse
import urllib.robotparser
from typing import Optional

from backend.app.core.config import Settings, get_settings
from backend.app.core.exceptions import CompliancePolicyError
from backend.app.crawler.base import AccessRestrictedError, CrawlConfig

ALLOWED_CATEGORIES_V1 = {"apartment_sell"}
FUTURE_CATEGORIES = {
    "apartment_rent",
    "apartment_mortgage",
    "villa_sell",
    "commercial_sell",
}
ALLOWED_ADAPTERS = {"divar_public_ssr", "divar_fixture"}

_DISALLOWED_EXPLICIT_PATHS = (
    "/my-divar",
    "/new",
    "/adminbot",
)

_CAPTCHA_OR_BLOCK_MARKERS = (
    "g-recaptcha",
    "hcaptcha",
    "cf-turnstile",
    "challenge-platform",
    "just a moment",
    "attention required! | cloudflare",
    "captcha-challenge",
    "access denied",
)

_SSR_UNAUTH_RE = re.compile(r'"hasSSRUnauthorizedError"\s*:\s*true', re.IGNORECASE)


def encode_safe_url(url: str) -> str:
    """Percent-encode non-ASCII path segments (e.g. Persian Divar URLs) cleanly."""
    parsed = urllib.parse.urlsplit(url)
    # Decode first to avoid double-encoding, then quote UTF-8 path bytes cleanly
    unquoted_path = urllib.parse.unquote(parsed.path)
    encoded_path = urllib.parse.quote(unquoted_path, safe="/:@!$&'()*+,;=")
    return urllib.parse.urlunsplit(
        (parsed.scheme, parsed.netloc, encoded_path, parsed.query, parsed.fragment)
    )


def validate_crawl_config(config: CrawlConfig, settings: Optional[Settings] = None) -> None:
    """Validate requested job configuration against strict compliance boundaries."""
    cfg = settings or get_settings()
    if config.adapter not in ALLOWED_ADAPTERS:
        raise CompliancePolicyError(f"Unsupported adapter '{config.adapter}'.")

    if config.category in FUTURE_CATEGORIES:
        raise CompliancePolicyError(
            f"Category '{config.category}' is reserved for future releases; "
            f"v1 supports only {sorted(ALLOWED_CATEGORIES_V1)}."
        )
    if config.category not in ALLOWED_CATEGORIES_V1:
        raise CompliancePolicyError(f"Unsupported category '{config.category}'.")

    if config.request_delay_sec < cfg.CRAWLER_MIN_DELAY_SEC:
        raise CompliancePolicyError(
            f"Request delay {config.request_delay_sec}s violates minimum permitted "
            f"rate limit ({cfg.CRAWLER_MIN_DELAY_SEC}s)."
        )

    if config.limit < 1 or config.limit > 500:
        raise CompliancePolicyError("Collection limit must be between 1 and 500 per run.")

    if config.max_pages < 1 or config.max_pages > 20:
        raise CompliancePolicyError("max_pages must be between 1 and 20 per run.")

    if config.mode not in {"initial", "incremental"}:
        raise CompliancePolicyError("mode must be 'initial' or 'incremental'.")

    if config.max_contact_fetches < 1 or config.max_contact_fetches > cfg.DIVAR_CONTACT_MAX_PER_JOB:
        raise CompliancePolicyError(
            f"max_contact_fetches must be between 1 and {cfg.DIVAR_CONTACT_MAX_PER_JOB} per job."
        )

    if config.contact_delay_sec < cfg.DIVAR_CONTACT_MIN_DELAY_SEC:
        raise CompliancePolicyError(
            f"contact_delay_sec {config.contact_delay_sec}s violates minimum permitted "
            f"contact lookup rate limit ({cfg.DIVAR_CONTACT_MIN_DELAY_SEC}s)."
        )


def inspect_response_for_restriction(
    status_code: int, body: str, url: str = ""
) -> None:
    """Immediately halt with AccessRestrictedError if platform blocks or restricts access."""
    if status_code in (401, 403, 429):
        raise AccessRestrictedError(
            f"Access restricted by upstream server (HTTP {status_code}) for {url}."
        )
    lower = body.lower() if body else ""
    for marker in _CAPTCHA_OR_BLOCK_MARKERS:
        if marker in lower:
            raise AccessRestrictedError(
                f"Anti-bot / CAPTCHA marker '{marker}' detected at {url}; stopping immediately."
            )
    if _SSR_UNAUTH_RE.search(body or ""):
        raise AccessRestrictedError(
            f"Divar SSR returned hasSSRUnauthorizedError=true at {url}; stopping immediately."
        )


class RobotsComplianceChecker:
    """Fetches, caches, and checks robots.txt directives for Divar."""

    def __init__(self, user_agent: str, robots_text: Optional[str] = None) -> None:
        self.user_agent = user_agent
        self._parser = urllib.robotparser.RobotFileParser()
        self._loaded = False
        if robots_text is not None:
            self.load_from_text(robots_text)

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def load_from_text(self, robots_text: str) -> None:
        """Parse raw robots.txt lines."""
        self._parser.parse(robots_text.splitlines())
        self._loaded = True

    def is_allowed(self, url: str) -> bool:
        """Verify URL against robots.txt rules and explicit Disallow safeguards."""
        parsed = urllib.parse.urlsplit(url)
        path = urllib.parse.unquote(parsed.path)
        for prefix in _DISALLOWED_EXPLICIT_PATHS:
            if path == prefix or path.startswith(prefix + "/"):
                return False

        # Explicitly guard Divar's `Disallow: /s/*/*?*q=*`
        if parsed.query:
            query_params = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
            if "q" in query_params and path.startswith("/s/"):
                return False

        if not self._loaded:
            # Fail closed if robots check is requested before loading rules
            return False

        return self._parser.can_fetch(self.user_agent, url) and self._parser.can_fetch("*", url)
