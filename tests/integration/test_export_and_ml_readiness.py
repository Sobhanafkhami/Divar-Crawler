"""Integration tests for CSV/JSON/Parquet dataset export and ML anti-leakage contract."""

import csv
import io
import json
from pathlib import Path

import pyarrow.parquet as pq
import pytest

from backend.app.services.export_service import ML_LEAKAGE_COLUMNS, sanitize_export_text

V1_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "divar_ssr"


@pytest.mark.asyncio
async def test_export_all_formats_and_ml_anti_leakage(api_client) -> None:
    client, worker = api_client

    # Populate fixture dataset (12 records covering valid, Rial, ambiguous, duplicate, outlier)
    r_start = await client.post(
        "/api/v1/crawler/start",
        json={
            "adapter": "divar_fixture",
            "limit": 50,
            "max_pages": 5,
            "request_delay_sec": 2.5,
            "mode": "initial",
            "fixture_dir": str(V1_DIR),
        },
    )
    assert r_start.status_code == 202
    await worker.wait_for_current(timeout=15.0)

    # 1. Preview ML-ready
    r_prev = await client.get("/api/v1/export/preview", params={"dataset_type": "ml_ready", "format": "parquet"})
    assert r_prev.status_code == 200
    prev = r_prev.json()
    for leaked in ML_LEAKAGE_COLUMNS:
        assert leaked not in prev["columns"]
    assert "price_amount" in prev["columns"]
    assert "source_url" in prev["columns"]

    # 2. Export ML-ready Parquet and verify via pyarrow
    r_pq = await client.get(
        "/api/v1/export",
        params={"dataset_type": "ml_ready", "format": "parquet", "exclude_outliers": True},
    )
    assert r_pq.status_code == 200
    table = pq.read_table(io.BytesIO(r_pq.content))
    df = table.to_pandas()
    assert len(df) >= 5
    assert df["price_amount"].isna().sum() == 0
    assert df["area_sqm"].isna().sum() == 0
    assert "source_url" in df.columns
    assert all(str(u).startswith("https://divar.ir/v/") for u in df["source_url"])
    for leaked in ML_LEAKAGE_COLUMNS:
        assert leaked not in df.columns
    assert df["is_outlier"].any() == False  # noqa: E712

    # 3. Export Raw JSON and verify suspicious/ambiguous/duplicate records are preserved
    r_json = await client.get(
        "/api/v1/export",
        params={"dataset_type": "raw", "format": "json", "include_raw": True},
    )
    assert r_json.status_code == 200
    raw_rows = json.loads(r_json.content.decode("utf-8"))
    assert len(raw_rows) == 12
    assert any(r["listing_id"] == "fixTok05" and r["price_amount"] is None for r in raw_rows)
    assert any(r["listing_id"] == "fixTok09" and r["is_duplicate"] is True for r in raw_rows)

    # 4. Export Cleaned CSV (with UTF-8 BOM) and verify Excel-compatible round-trip
    r_csv = await client.get(
        "/api/v1/export",
        params={"dataset_type": "cleaned", "format": "csv", "include_raw": False},
    )
    assert r_csv.status_code == 200
    assert r_csv.content.startswith(b"\xef\xbb\xbf")
    reader = list(csv.DictReader(io.StringIO(r_csv.content.decode("utf-8-sig"))))
    assert len(reader) >= 6
    assert "price_per_sqm" in reader[0]
    assert "raw_payload" not in reader[0]
    # Outliers preserved by default in cleaned unless exclude_outliers=true
    assert any(row["listing_id"] == "fixTok08" for row in reader)

    # 5. Filtered export yielding 0 rows must still produce valid empty Parquet
    r_empty = await client.get(
        "/api/v1/export",
        params={"dataset_type": "ml_ready", "format": "parquet", "district": "منطقه 99"},
    )
    assert r_empty.status_code == 200
    empty_table = pq.read_table(io.BytesIO(r_empty.content))
    assert empty_table.num_rows == 0

    # 6. Opt-in NLP description export on ml_ready, cleaned, and raw (PII-sanitized, no price leakage, no dup columns)
    r_nlp_prev = await client.get(
        "/api/v1/export/preview",
        params={"dataset_type": "ml_ready", "format": "parquet", "include_description": True},
    )
    assert r_nlp_prev.status_code == 200
    nlp_prev = r_nlp_prev.json()
    assert "description" in nlp_prev["columns"]
    assert "normalized_description" in nlp_prev["columns"]
    assert nlp_prev["columns"][-1] == "price_amount"
    assert "price_per_sqm" not in nlp_prev["columns"]
    assert "price_raw" not in nlp_prev["columns"]
    assert "contact_phone" not in nlp_prev["columns"]
    assert "description" not in nlp_prev["excluded_leakage_columns"]
    assert "price_per_sqm" in nlp_prev["excluded_leakage_columns"]

    r_nlp_pq = await client.get(
        "/api/v1/export",
        params={"dataset_type": "ml_ready", "format": "parquet", "include_description": True},
    )
    assert r_nlp_pq.status_code == 200
    nlp_df = pq.read_table(io.BytesIO(r_nlp_pq.content)).to_pandas()
    assert "description" in nlp_df.columns
    assert "normalized_description" in nlp_df.columns
    assert nlp_df["description"].notna().any()
    assert not any("09121234567" in str(val) for val in nlp_df["description"].dropna())

    r_cleaned_nlp = await client.get(
        "/api/v1/export",
        params={
            "dataset_type": "cleaned",
            "format": "csv",
            "include_description": True,
            "include_raw": True,
        },
    )
    assert r_cleaned_nlp.status_code == 200
    cleaned_headers = next(csv.reader(io.StringIO(r_cleaned_nlp.content.decode("utf-8-sig"))))
    assert cleaned_headers.count("description") == 1
    assert cleaned_headers.count("normalized_description") == 1


def test_sanitize_export_text_strips_invisible_unicode_noise() -> None:
    dirty = "سعادت\u200c\u200cآباد\u200f\u200b\u00a0متراژ\u2028خوب\ufeff"
    cleaned = sanitize_export_text(dirty)
    assert cleaned == "سعادت\u200cآباد متراژ\nخوب"
    for bad in ("\u200f", "\u200b", "\u00a0", "\u2028", "\ufeff"):
        assert bad not in cleaned
