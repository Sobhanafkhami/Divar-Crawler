"""Unit tests for Divar auth/token parsing, contact payload extraction, and policy caps."""

from __future__ import annotations

import base64
import json
import time

import httpx
import pytest

from backend.app.core.exceptions import CompliancePolicyError
from backend.app.crawler.base import CrawlConfig
from backend.app.crawler.divar_auth_client import (
    DivarAuthContactClient,
    extract_divar_token_from_input,
    extract_phone_from_contact_payload,
    inspect_jwt_metadata,
    mask_phone_number,
    mask_token_preview,
    normalize_iran_phone,
)
from backend.app.crawler.policy import validate_crawl_config


def _make_jwt(payload: dict) -> str:
    h = base64.urlsafe_b64encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode()).decode().rstrip("=")
    p = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    return f"{h}.{p}.dummy_signature_segment_12345"


def test_normalize_iran_phone_and_masking() -> None:
    assert normalize_iran_phone("۰۹۱۲-۳۴۵-۶۷۸۹") == "09123456789"
    assert normalize_iran_phone("+98 912 345 6789") == "09123456789"
    assert normalize_iran_phone("00989123456789") == "09123456789"
    assert normalize_iran_phone("9123456789") == "09123456789"
    assert mask_phone_number("09123456789") == "0912***6789"

    with pytest.raises(ValueError):
        normalize_iran_phone("02188776655")
    with pytest.raises(ValueError):
        normalize_iran_phone("invalid")


def test_extract_divar_token_from_raw_cookie_header_and_curl() -> None:
    jwt = _make_jwt({"sub": "u1", "exp": int(time.time()) + 3600})
    assert mask_token_preview(jwt) is not None
    assert jwt not in (mask_token_preview(jwt) or "")

    tok1, did1 = extract_divar_token_from_input(jwt)
    assert tok1 == jwt
    assert did1 is None

    tok2, did2 = extract_divar_token_from_input(f"Authorization: Bearer {jwt}")
    assert tok2 == jwt
    assert did2 is None

    curl_snippet = (
        "curl 'https://api.divar.ir/v8/postcontact/web/contact_info_v2/abc' "
        f"-H 'cookie: city=tehran; did=device-xyz-99; token={jwt}; foo=bar'"
    )
    tok3, did3 = extract_divar_token_from_input(curl_snippet)
    assert tok3 == jwt
    assert did3 == "device-xyz-99"

    with pytest.raises(ValueError):
        extract_divar_token_from_input("short")


def test_inspect_jwt_metadata_expiry_and_claims() -> None:
    future_jwt = _make_jwt({"sub": "usr_42", "phone": "09129998877", "exp": int(time.time()) + 7200})
    meta = inspect_jwt_metadata(future_jwt)
    assert meta["is_jwt"] is True
    assert meta["is_expired"] is False
    assert meta["phone_claim"] == "09129998877"
    assert meta["expires_at"] is not None

    past_jwt = _make_jwt({"sub": "usr_42", "exp": int(time.time()) - 120})
    past_meta = inspect_jwt_metadata(past_jwt)
    assert past_meta["is_jwt"] is True
    assert past_meta["is_expired"] is True


def test_extract_phone_from_contact_payload_variants_and_support_exclusion() -> None:
    # Typical Divar contact_info_v2 widget payload with both seller row and CALL_SUPPORT row
    payload = {
        "widget_list": [
            {
                "widget_type": "UNEXPANDABLE_ROW",
                "data": {
                    "title": "تماس با پشتیبانی دیوار",
                    "value": "02141000000",
                    "action": {
                        "type": "CALL_SUPPORT",
                        "payload": {"phone_number": "02141000000"},
                    },
                },
            },
            {
                "widget_type": "UNEXPANDABLE_ROW",
                "data": {
                    "title": "شمارهٔ موبایل",
                    "value": "۰۹۱۲۳۴۵۶۷۸۹",
                    "action": {
                        "type": "CALL_PHONE",
                        "payload": {"phone_number": "09123456789"},
                    },
                },
            },
        ]
    }
    phone, status = extract_phone_from_contact_payload(payload)
    assert phone == "09123456789"
    assert status == "fetched"

    # Chat-only payload
    chat_payload = {
        "widget_list": [
            {
                "widget_type": "DESCRIPTION_ROW",
                "data": {"text": "پاسخگویی فقط از طریق چت دیوار"},
            }
        ]
    }
    p2, s2 = extract_phone_from_contact_payload(chat_payload)
    assert p2 is None
    assert s2 == "chat_only"

    # Hidden phone payload
    hidden_payload = {
        "widget_list": [
            {"widget_type": "UNEXPANDABLE_ROW", "data": {"title": "شماره تماس مخفی شده است"}}
        ]
    }
    p3, s3 = extract_phone_from_contact_payload(hidden_payload)
    assert p3 is None
    assert s3 == "hidden"


@pytest.mark.asyncio
async def test_divar_auth_contact_client_otp_contact_and_refresh() -> None:
    fresh_jwt = _make_jwt({"sub": "u1", "exp": int(time.time()) + 3600})
    rotated_jwt = _make_jwt({"sub": "u1", "exp": int(time.time()) + 7200})

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/v5/auth/authenticate":
            body = json.loads(request.content.decode())
            if body.get("phone") == "09120000001":
                return httpx.Response(200, json={"status": "ok"})
            return httpx.Response(403, json={"code": 7, "message": "LoginPlatformDenied"})
        if path == "/v5/auth/confirm":
            body = json.loads(request.content.decode())
            if body.get("code") == "12345":
                return httpx.Response(200, json={"token": fresh_jwt})
            return httpx.Response(400, json={"message": "invalid code"})
        if path == "/v8/postcontact/web/contact_info_v2/tokOk":
            return httpx.Response(
                200,
                json={
                    "widget_list": [
                        {
                            "widget_type": "UNEXPANDABLE_ROW",
                            "data": {
                                "title": "شماره تماس",
                                "value": "۰۹۱۹۱۱۱۲۲۳۳",
                                "action": {"type": "CALL_PHONE", "payload": {"phone_number": "09191112233"}},
                            },
                        }
                    ]
                },
                headers={"X-JWT-REFRESH": rotated_jwt},
            )
        if path == "/v8/postcontact/web/contact_info_v2/tok401":
            return httpx.Response(401, json={"type": "LOGIN_REQUIRED"})
        if path == "/v8/postcontact/web/contact_info_v2/tok429":
            return httpx.Response(429, text="Too Many Requests")
        return httpx.Response(404)

    async_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    client = DivarAuthContactClient(client=async_client)
    try:
        r_ok = await client.request_otp("09120000001")
        assert r_ok.ok is True
        assert r_ok.status == "otp_sent"

        r_denied = await client.request_otp("09120000002")
        assert r_denied.ok is False
        assert r_denied.status == "platform_denied"

        c_ok = await client.confirm_otp("09120000001", "12345")
        assert c_ok.ok is True
        assert c_ok.auth_token == fresh_jwt

        c_bad = await client.confirm_otp("09120000001", "99999")
        assert c_bad.ok is False
        assert c_bad.status == "invalid_code"

        f_ok = await client.fetch_contact_info("tokOk", fresh_jwt)
        assert f_ok.ok is True
        assert f_ok.phone_number == "09191112233"
        assert f_ok.refreshed_token == rotated_jwt

        f_401 = await client.fetch_contact_info("tok401", fresh_jwt)
        assert f_401.ok is False
        assert f_401.status == "auth_required"

        f_429 = await client.fetch_contact_info("tok429", fresh_jwt)
        assert f_429.ok is False
        assert f_429.status == "rate_limited"
    finally:
        await async_client.aclose()


def test_policy_enforces_contact_caps_and_delay_floor() -> None:
    validate_crawl_config(
        CrawlConfig(
            collect_phone_numbers=True,
            max_contact_fetches=10,
            contact_delay_sec=4.0,
        )
    )
    with pytest.raises(CompliancePolicyError):
        validate_crawl_config(CrawlConfig(max_contact_fetches=0))
    with pytest.raises(CompliancePolicyError):
        validate_crawl_config(CrawlConfig(max_contact_fetches=26))
    with pytest.raises(CompliancePolicyError):
        validate_crawl_config(CrawlConfig(contact_delay_sec=2.0))
