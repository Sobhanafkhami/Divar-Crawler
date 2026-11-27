"""End-to-end verification script against live FastAPI + PostgreSQL 16.

Usage:
    python scripts/verify_e2e.py --base-url http://127.0.0.1:8000
    python scripts/verify_e2e.py --base-url http://127.0.0.1:8000 --with-live
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import httpx
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
V1_FIXTURE = str(ROOT / "tests" / "fixtures" / "divar_ssr")
V2_FIXTURE = str(ROOT / "tests" / "fixtures" / "divar_ssr_v2")


def poll_until_done(client: httpx.Client, timeout_sec: float = 30.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        resp = client.get("/api/v1/crawler/status")
        resp.raise_for_status()
        data = resp.json()
        if not data["is_running"]:
            return data
        time.sleep(0.5)
    raise TimeoutError("Crawler job did not finish within timeout.")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="E2E verification against live FastAPI + PG16")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--fixture-v1", default=V1_FIXTURE)
    parser.add_argument("--fixture-v2", default=V2_FIXTURE)
    parser.add_argument("--with-live", action="store_true", help="Also run tiny polite live Divar smoke crawl (limit=2)")
    args = parser.parse_args()

    headers = {}
    api_key = os.getenv("API_KEY", "").strip()
    if api_key:
        headers["X-API-Key"] = api_key

    summary: dict[str, Any] = {}
    with httpx.Client(base_url=args.base_url.rstrip("/"), headers=headers, timeout=30.0) as client:
        # 1. Health
        h = client.get("/health")
        h.raise_for_status()
        health_json = h.json()
        assert health_json["status"] == "ok", health_json
        summary["health"] = health_json

        # 2. Job 1 (Fixture v1)
        r1 = client.post(
            "/api/v1/crawler/start",
            json={
                "adapter": "divar_fixture",
                "limit": 50,
                "max_pages": 5,
                "request_delay_sec": 2.5,
                "mode": "initial",
                "fixture_dir": args.fixture_v1,
            },
        )
        r1.raise_for_status()
        st1 = poll_until_done(client)
        summary["fixture_v1_job"] = {
            "job_id": st1["active_job"]["job_id"],
            "status": st1["active_job"]["status"],
            "discovered": st1["active_job"]["records_discovered"],
            "processed": st1["active_job"]["records_processed"],
            "saved": st1["active_job"]["records_saved"],
            "rejected": st1["active_job"]["records_rejected"],
        }

        # 3. Job 2 (Fixture v2 -> verifies snapshot price delta)
        r2 = client.post(
            "/api/v1/crawler/start",
            json={
                "adapter": "divar_fixture",
                "limit": 10,
                "max_pages": 2,
                "request_delay_sec": 2.5,
                "mode": "initial",
                "fixture_dir": args.fixture_v2,
            },
        )
        r2.raise_for_status()
        st2 = poll_until_done(client)
        summary["fixture_v2_job"] = {
            "job_id": st2["active_job"]["job_id"],
            "status": st2["active_job"]["status"],
            "updated": st2["active_job"]["records_updated"],
        }

        # 4. Snapshot check on fixTok01
        d1 = client.get("/api/v1/listings/fixTok01")
        d1.raise_for_status()
        d1_json = d1.json()
        assert len(d1_json["snapshots"]) >= 2
        summary["snapshot_check_fixTok01"] = {
            "observation_count": d1_json["listing"]["observation_count"],
            "latest_price": d1_json["listing"]["price_amount"],
            "snapshots_count": len(d1_json["snapshots"]),
            "latest_price_delta": d1_json["snapshots"][0]["price_delta"],
        }

        # 5. Polite Live Divar Smoke Check (optional)
        if args.with_live:
            r_live = client.post(
                "/api/v1/crawler/start",
                json={
                    "adapter": "divar_public_ssr",
                    "limit": 2,
                    "max_pages": 1,
                    "request_delay_sec": 3.5,
                    "mode": "incremental",
                },
            )
            r_live.raise_for_status()
            st_live = poll_until_done(client, timeout_sec=45.0)
            summary["live_smoke_job"] = {
                "job_id": st_live["active_job"]["job_id"],
                "status": st_live["active_job"]["status"],
                "stop_reason": st_live["active_job"]["stop_reason"],
                "discovered": st_live["active_job"]["records_discovered"],
                "processed": st_live["active_job"]["records_processed"],
                "saved": st_live["active_job"]["records_saved"],
                "updated": st_live["active_job"]["records_updated"],
                "rejected": st_live["active_job"]["records_rejected"],
            }

        # 6. Statistics, Data Quality, Neighborhoods
        stats = client.get("/api/v1/statistics").json()
        qual = client.get("/api/v1/data-quality").json()
        nbs = client.get("/api/v1/neighborhoods").json()
        summary["statistics"] = {
            "total_listings": stats["total_listings"],
            "valid_listings": stats["valid_listings"],
            "rejected_listings": stats["rejected_listings"],
            "covered_neighborhoods": stats["covered_neighborhoods_count"],
            "average_price_per_sqm": stats["average_price_per_sqm"],
        }
        summary["quality_live_summary"] = qual["live_summary"]
        summary["neighborhoods_total"] = nbs["total"]

        # 7. Exports (ML-Ready Parquet + Cleaned CSV + Raw JSON)
        e_pq = client.get("/api/v1/export", params={"dataset_type": "ml_ready", "format": "parquet"})
        e_pq.raise_for_status()
        pq_table = pq.read_table(io.BytesIO(e_pq.content))
        assert "price_per_sqm" not in pq_table.column_names
        assert "price_raw" not in pq_table.column_names
        assert "price_amount" in pq_table.column_names

        e_csv = client.get("/api/v1/export", params={"dataset_type": "cleaned", "format": "csv"})
        e_csv.raise_for_status()
        csv_rows = list(csv.DictReader(io.StringIO(e_csv.content.decode("utf-8-sig"))))

        e_json = client.get("/api/v1/export", params={"dataset_type": "raw", "format": "json", "include_raw": True})
        e_json.raise_for_status()
        json_rows = json.loads(e_json.content.decode("utf-8"))

        summary["exports"] = {
            "ml_ready_parquet_rows": pq_table.num_rows,
            "ml_ready_columns": pq_table.column_names,
            "cleaned_csv_rows": len(csv_rows),
            "raw_json_rows": len(json_rows),
        }

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
