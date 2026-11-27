"""Unit tests for robots.txt compliance, rate limit floors, and restriction halts."""

import pytest

from backend.app.core.exceptions import CompliancePolicyError
from backend.app.crawler.base import AccessRestrictedError, CrawlConfig
from backend.app.crawler.policy import (
    RobotsComplianceChecker,
    encode_safe_url,
    inspect_response_for_restriction,
    validate_crawl_config,
)

DIVAR_ROBOTS_TXT = """
User-agent: *
Disallow: /my-divar/*
Disallow: /new
Disallow: /s/*/*?*q=*
Disallow: /adminbot
""".strip()


def test_robots_compliance_checker() -> None:
    checker = RobotsComplianceChecker(
        user_agent="HomeScopeAI-ResearchCollector/1.0",
        robots_text=DIVAR_ROBOTS_TXT,
    )
    assert checker.is_allowed("https://divar.ir/s/tehran/buy-apartment") is True
    assert checker.is_allowed("https://divar.ir/s/tehran/buy-apartment?page=1") is True
    assert checker.is_allowed("https://divar.ir/v/gawDXj5n") is True

    assert checker.is_allowed("https://divar.ir/my-divar/my-posts") is False
    assert checker.is_allowed("https://divar.ir/new") is False
    assert checker.is_allowed("https://divar.ir/adminbot") is False
    assert checker.is_allowed("https://divar.ir/s/tehran/buy-apartment?q=test") is False


def test_validate_crawl_config_enforces_hard_policy_floors() -> None:
    valid = CrawlConfig(request_delay_sec=2.5, limit=10, max_pages=2)
    validate_crawl_config(valid)

    with pytest.raises(CompliancePolicyError):
        validate_crawl_config(CrawlConfig(request_delay_sec=1.0))

    with pytest.raises(CompliancePolicyError):
        validate_crawl_config(CrawlConfig(category="apartment_rent"))

    with pytest.raises(CompliancePolicyError):
        validate_crawl_config(CrawlConfig(adapter="unknown_adapter"))


def test_inspect_response_for_restriction_halts_on_403_429_captcha_or_ssr_unauth() -> None:
    with pytest.raises(AccessRestrictedError):
        inspect_response_for_restriction(429, "Too Many Requests", "https://divar.ir")

    with pytest.raises(AccessRestrictedError):
        inspect_response_for_restriction(403, "Forbidden", "https://divar.ir")

    with pytest.raises(AccessRestrictedError):
        inspect_response_for_restriction(
            200, '<div class="cf-turnstile">verify</div>', "https://divar.ir"
        )

    with pytest.raises(AccessRestrictedError):
        inspect_response_for_restriction(
            200, '{"nb":{"hasSSRUnauthorizedError":true}}', "https://divar.ir"
        )


def test_encode_safe_url_handles_persian_paths() -> None:
    url = "https://divar.ir/v/۱۱۶متر-نیاوران/gawDXj5n"
    encoded = encode_safe_url(url)
    assert encoded.isascii()
    assert encoded.endswith("/gawDXj5n")
