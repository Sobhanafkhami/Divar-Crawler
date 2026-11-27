"""Integration tests for all FastAPI v1 REST endpoints."""

from pathlib import Path

import pytest

V1_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "divar_ssr"


@pytest.mark.asyncio
async def test_end_to_end_api_endpoints(api_client) -> None:
    client, worker = api_client

    # 1. Health & Neighborhoods
    r_health = await client.get("/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"

    r_nb = await client.get("/api/v1/neighborhoods")
    assert r_nb.status_code == 200
    assert r_nb.json()["total"] >= 100

    # 2. Compliance enforcement on start
    r_bad = await client.post(
        "/api/v1/crawler/start",
        json={"adapter": "divar_fixture", "request_delay_sec": 0.5, "limit": 5},
    )
    assert r_bad.status_code == 422

    # 3. Start valid fixture job & wait
    r_start = await client.post(
        "/api/v1/crawler/start",
        json={
            "adapter": "divar_fixture",
            "limit": 12,
            "max_pages": 5,
            "request_delay_sec": 2.5,
            "mode": "initial",
            "fixture_dir": str(V1_DIR),
        },
    )
    assert r_start.status_code == 202
    job_id = r_start.json()["job"]["job_id"]
    await worker.wait_for_current(timeout=15.0)

    # 4. Status & Jobs endpoints
    r_status = await client.get("/api/v1/crawler/status")
    assert r_status.status_code == 200
    assert r_status.json()["is_running"] is False
    assert r_status.json()["active_job"]["job_id"] == job_id

    r_jobs = await client.get("/api/v1/crawler/jobs")
    assert r_jobs.status_code == 200
    assert r_jobs.json()["total"] == 1

    r_job_detail = await client.get(f"/api/v1/crawler/jobs/{job_id}")
    assert r_job_detail.status_code == 200
    assert len(r_job_detail.json()["logs"]) >= 2

    # 5. Listings explorer & filtering
    r_list = await client.get("/api/v1/listings", params={"page_size": 50})
    assert r_list.status_code == 200
    assert r_list.json()["total"] == 12

    r_valid = await client.get("/api/v1/listings", params={"is_valid": True})
    assert r_valid.status_code == 200
    assert r_valid.json()["total"] >= 5

    r_detail = await client.get("/api/v1/listings/fixTok01")
    assert r_detail.status_code == 200
    detail_json = r_detail.json()
    assert detail_json["listing"]["price_amount"] == 29_000_000_000
    assert len(detail_json["snapshots"]) == 1

    # PII redaction check on fixTok02
    r_detail2 = await client.get("/api/v1/listings/fixTok02")
    assert r_detail2.status_code == 200
    assert "09121234567" not in (r_detail2.json()["listing"]["description"] or "")

    # 6. Statistics & Data Quality
    r_stats = await client.get("/api/v1/statistics")
    assert r_stats.status_code == 200
    stats = r_stats.json()
    assert stats["total_listings"] == 12
    assert stats["covered_neighborhoods_count"] >= 9
    assert len(stats["price_distribution"]) == 5

    r_qual = await client.get("/api/v1/data-quality")
    assert r_qual.status_code == 200
    qdata = r_qual.json()
    assert qdata["live_summary"]["total_records"] == 12
    assert qdata["live_summary"]["ambiguous_currency_count"] == 1
    assert qdata["live_summary"]["duplicate_listing_count"] == 1


@pytest.mark.asyncio
async def test_api_key_access_control(api_client, monkeypatch) -> None:
    """Verify X-API-Key protection when API_KEY is configured."""
    from backend.app.core.config import Settings, get_settings

    client, _worker = api_client
    monkeypatch.setenv("API_KEY", "test-secret-token-123")
    get_settings.cache_clear()
    try:
        r_missing = await client.get("/api/v1/statistics")
        assert r_missing.status_code == 401

        r_wrong = await client.get(
            "/api/v1/statistics", headers={"X-API-Key": "wrong-key"}
        )
        assert r_wrong.status_code == 401

        r_ok = await client.get(
            "/api/v1/statistics", headers={"X-API-Key": "test-secret-token-123"}
        )
        assert r_ok.status_code == 200
    finally:
        monkeypatch.delenv("API_KEY", raising=False)
        get_settings.cache_clear()
        assert isinstance(get_settings(), Settings)
