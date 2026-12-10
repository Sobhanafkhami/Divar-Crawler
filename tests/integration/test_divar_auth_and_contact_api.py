"""Integration tests for Divar Account auth, capped contact collection, on-demand lookup, and exports."""

from __future__ import annotations

import base64
import csv
import io
import json
import time
from pathlib import Path

import httpx
import pytest
import pytest_asyncio

from backend.app.core.config import get_settings
from backend.app.crawler.divar_auth_client import DivarAuthContactClient
from backend.app.crawler.scheduler.worker import CrawlerWorkerManager
from backend.app.database.session import get_db
from backend.app.main import create_app
from backend.app.services.divar_auth_service import DivarAuthService

V1_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "divar_ssr"


def _make_jwt(payload: dict) -> str:
    h = base64.urlsafe_b64encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode()).decode().rstrip("=")
    p = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    return f"{h}.{p}.integration_test_signature_abc"


@pytest_asyncio.fixture
async def contact_api_harness(test_db_factory):
    """FastAPI test harness with injectable mock Divar contact/auth HTTP transport."""
    calls: list[str] = []
    mode = {"rate_limit_after": 999}
    fresh_jwt = _make_jwt({"sub": "usr_test", "exp": int(time.time()) + 3600})
    rotated_jwt = _make_jwt({"sub": "usr_test", "exp": int(time.time()) + 7200})

    def transport_handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/v5/auth/authenticate":
            return httpx.Response(200, json={"status": "sent"})
        if path == "/v5/auth/confirm":
            body = json.loads(request.content.decode())
            if body.get("code") == "54321":
                return httpx.Response(200, json={"token": fresh_jwt})
            return httpx.Response(400, json={"message": "wrong_code"})
        if path.startswith("/v8/postcontact/web/contact_info_v2/"):
            lid = path.rsplit("/", 1)[-1]
            calls.append(lid)
            if len(calls) > mode["rate_limit_after"]:
                return httpx.Response(429, text="Too Many Requests")
            idx = len(calls)
            phone = f"091200000{idx:02d}"
            headers = {"X-JWT-REFRESH": rotated_jwt} if idx == 1 else {}
            return httpx.Response(
                200,
                json={
                    "widget_list": [
                        {
                            "widget_type": "UNEXPANDABLE_ROW",
                            "data": {
                                "title": "شماره تماس",
                                "value": phone,
                                "action": {
                                    "type": "CALL_PHONE",
                                    "payload": {"phone_number": phone},
                                },
                            },
                        }
                    ]
                },
                headers=headers,
            )
        return httpx.Response(404)

    def make_client() -> DivarAuthContactClient:
        return DivarAuthContactClient(
            client=httpx.AsyncClient(transport=httpx.MockTransport(transport_handler))
        )

    # Reset process-level spacing tracker for deterministic fast tests
    DivarAuthService._last_contact_fetch_monotonic = 0.0
    auth_service = DivarAuthService(client_factory=make_client)

    app = create_app()
    worker = CrawlerWorkerManager(test_db_factory, divar_auth_service=auth_service)
    app.state.divar_auth_service = auth_service
    app.state.worker_manager = worker

    async def override_get_db():
        async with test_db_factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db
    transport = httpx.ASGITransport(app=app)
    api_key = get_settings().API_KEY.strip()
    headers = {"X-API-Key": api_key} if api_key else {}
    async with httpx.AsyncClient(
        transport=transport, base_url="http://testserver", headers=headers
    ) as client:
        yield client, worker, calls, mode, fresh_jwt

    await worker.shutdown()


@pytest.mark.asyncio
async def test_divar_auth_endpoints_token_otp_quota_and_logout(contact_api_harness) -> None:
    client, _worker, _calls, _mode, fresh_jwt = contact_api_harness

    # 1. Default status is logged out
    r0 = await client.get("/api/v1/divar-auth/status")
    assert r0.status_code == 200
    s0 = r0.json()
    assert s0["authenticated"] is False
    assert s0["status"] == "logged_out"

    # 2. Expired token is rejected
    expired_jwt = _make_jwt({"sub": "u", "exp": int(time.time()) - 600})
    r_exp = await client.post("/api/v1/divar-auth/token", json={"token_input": expired_jwt})
    assert r_exp.status_code == 422

    # 3. Valid token import succeeds and never echoes raw JWT
    r_imp = await client.post(
        "/api/v1/divar-auth/token",
        json={
            "token_input": f"Cookie: did=dev_123; token={fresh_jwt}",
            "phone_hint": "09123456789",
        },
    )
    assert r_imp.status_code == 200
    body = r_imp.json()
    assert body["ok"] is True
    assert body["session"]["authenticated"] is True
    assert body["session"]["phone_masked"] == "0912***6789"
    assert body["session"]["has_device_id"] is True
    assert fresh_jwt not in r_imp.text

    # 4. Quota settings enforce safety ceiling <= 50
    r_q_ok = await client.put("/api/v1/divar-auth/settings", json={"daily_quota_limit": 15})
    assert r_q_ok.status_code == 200
    assert r_q_ok.json()["session"]["daily_quota_limit"] == 15

    r_q_bad = await client.put("/api/v1/divar-auth/settings", json={"daily_quota_limit": 99})
    assert r_q_bad.status_code == 422

    # 5. Logout clears session
    r_out = await client.post("/api/v1/divar-auth/logout")
    assert r_out.status_code == 200
    assert r_out.json()["session"]["authenticated"] is False
    assert r_out.json()["session"]["token_preview"] is None

    # 6. Direct OTP flow works when upstream allows it
    r_otp = await client.post("/api/v1/divar-auth/otp/request", json={"phone": "09123456789"})
    assert r_otp.status_code == 200
    assert r_otp.json()["ok"] is True

    r_conf = await client.post(
        "/api/v1/divar-auth/otp/confirm",
        json={"phone": "09123456789", "code": "54321"},
    )
    assert r_conf.status_code == 200
    assert r_conf.json()["ok"] is True
    assert r_conf.json()["session"]["authenticated"] is True


@pytest.mark.asyncio
async def test_capped_crawl_contact_collection_on_demand_and_exports(contact_api_harness) -> None:
    client, worker, calls, _mode, fresh_jwt = contact_api_harness

    # 1. Starting crawl with collect_phone_numbers=True while logged out must fail with 401
    r_unauth = await client.post(
        "/api/v1/crawler/start",
        json={
            "adapter": "divar_fixture",
            "limit": 12,
            "max_pages": 5,
            "request_delay_sec": 2.5,
            "mode": "initial",
            "fixture_dir": str(V1_DIR),
            "collect_phone_numbers": True,
            "max_contact_fetches": 2,
            "contact_delay_sec": 4.0,
        },
    )
    assert r_unauth.status_code == 401

    # 2. Connect Divar session and run capped collection (max_contact_fetches=2 across 12 listings)
    r_imp = await client.post("/api/v1/divar-auth/token", json={"token_input": fresh_jwt})
    assert r_imp.status_code == 200

    r_start = await client.post(
        "/api/v1/crawler/start",
        json={
            "adapter": "divar_fixture",
            "limit": 12,
            "max_pages": 5,
            "request_delay_sec": 2.5,
            "mode": "initial",
            "fixture_dir": str(V1_DIR),
            "collect_phone_numbers": True,
            "max_contact_fetches": 2,
            "contact_delay_sec": 4.0,
        },
    )
    assert r_start.status_code == 202
    job_id = r_start.json()["job"]["job_id"]
    await worker.wait_for_current(timeout=15.0)

    # Exactly 2 phone lookups executed despite 12 listings crawled!
    assert len(calls) == 2

    # Check job logs recorded contact_cap_reached
    r_job = await client.get(f"/api/v1/crawler/jobs/{job_id}")
    events = [log["event"] for log in r_job.json()["logs"]]
    assert "contact_fetched" in events
    assert "contact_cap_reached" in events

    # 3. Filter listings by has_phone
    r_with = await client.get("/api/v1/listings", params={"has_phone": True})
    assert r_with.status_code == 200
    assert r_with.json()["total"] == 2
    first_with = r_with.json()["items"][0]
    assert first_with["contact_phone"].startswith("0912")

    r_without = await client.get("/api/v1/listings", params={"has_phone": False})
    assert r_without.status_code == 200
    assert r_without.json()["total"] == 10

    # 4. On-demand lookup for already-fetched listing returns cached without consuming quota
    r_cached = await client.post(f"/api/v1/listings/{first_with['listing_id']}/fetch-contact")
    assert r_cached.status_code == 200
    assert r_cached.json()["already_cached"] is True
    assert len(calls) == 2

    # 5. On-demand lookup for an unfetched listing fetches & persists phone
    target_without = r_without.json()["items"][0]["listing_id"]
    DivarAuthService._last_contact_fetch_monotonic = 0.0
    r_fetch = await client.post(f"/api/v1/listings/{target_without}/fetch-contact")
    assert r_fetch.status_code == 200
    assert r_fetch.json()["ok"] is True
    assert r_fetch.json()["already_cached"] is False
    assert r_fetch.json()["contact_phone"] == "09120000003"
    assert r_fetch.json()["daily_fetches_used"] == 3
    assert len(calls) == 3

    # 6. Export checks: cleaned with include_contacts=true includes contact_phone; ml_ready NEVER does
    r_csv = await client.get(
        "/api/v1/export",
        params={"dataset_type": "cleaned", "format": "csv", "include_contacts": True},
    )
    assert r_csv.status_code == 200
    rows = list(csv.DictReader(io.StringIO(r_csv.content.decode("utf-8-sig"))))
    assert "contact_phone" in rows[0]
    assert any(r["contact_phone"].startswith("0912") for r in rows)

    r_ml = await client.get(
        "/api/v1/export/preview",
        params={"dataset_type": "ml_ready", "format": "parquet", "include_contacts": True},
    )
    assert r_ml.status_code == 200
    assert "contact_phone" not in r_ml.json()["columns"]


@pytest.mark.asyncio
async def test_crawl_contact_collection_halts_cleanly_on_429(contact_api_harness) -> None:
    client, worker, calls, mode, fresh_jwt = contact_api_harness
    mode["rate_limit_after"] = 1

    await client.post("/api/v1/divar-auth/token", json={"token_input": fresh_jwt})
    r_start = await client.post(
        "/api/v1/crawler/start",
        json={
            "adapter": "divar_fixture",
            "limit": 12,
            "max_pages": 5,
            "request_delay_sec": 2.5,
            "mode": "initial",
            "fixture_dir": str(V1_DIR),
            "collect_phone_numbers": True,
            "max_contact_fetches": 5,
            "contact_delay_sec": 4.0,
        },
    )
    assert r_start.status_code == 202
    job_id = r_start.json()["job"]["job_id"]
    await worker.wait_for_current(timeout=15.0)

    # 1st call succeeds, 2nd call hits 429, remaining listings do NOT trigger more contact calls
    assert len(calls) == 2

    r_status = await client.get("/api/v1/divar-auth/status")
    assert r_status.json()["status"] == "rate_limited"

    r_job = await client.get(f"/api/v1/crawler/jobs/{job_id}")
    events = [log["event"] for log in r_job.json()["logs"]]
    assert "contact_fetch_halted" in events
