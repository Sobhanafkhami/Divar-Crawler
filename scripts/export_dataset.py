"""CLI tool to export Tehran housing datasets directly from the database.

Usage:
    python scripts/export_dataset.py --tier ml_ready --format parquet --out exports/tehran_ml.parquet
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.database.session import dispose_engine, get_session_factory, init_engine
from backend.app.services.export_service import ExportService


async def run_export(args: argparse.Namespace) -> None:
    init_engine()
    try:
        factory = get_session_factory()
        async with factory() as session:
            content, _media, rows = await ExportService().generate_export(
                session,
                format=args.format,
                dataset_type=args.tier,
                district=args.district,
                min_quality_score=args.min_quality,
                include_raw=args.include_raw,
                include_contacts=args.include_contacts,
                include_description=args.include_description,
                exclude_outliers=args.exclude_outliers,
            )
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(content)
        print(f"Exported {rows} rows ({len(content)} bytes) -> {out_path}")
    finally:
        await dispose_engine()


def main() -> int:
    parser = argparse.ArgumentParser(description="Export Tehran housing dataset")
    parser.add_argument("--tier", choices=["raw", "cleaned", "ml_ready"], default="ml_ready")
    parser.add_argument("--format", choices=["csv", "json", "parquet"], default="parquet")
    parser.add_argument("--district", default=None)
    parser.add_argument("--min-quality", type=float, default=None)
    parser.add_argument("--include-raw", action="store_true")
    parser.add_argument("--include-contacts", action="store_true")
    parser.add_argument(
        "--include-description",
        action="store_true",
        help="Include PII-sanitized description and normalized_description columns for NLP models",
    )
    parser.add_argument("--exclude-outliers", action="store_true")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    asyncio.run(run_export(args))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
