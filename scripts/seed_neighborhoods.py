"""CLI script to seed sources and Tehran neighborhoods into the configured database.

Usage:
    python scripts/seed_neighborhoods.py
    python scripts/seed_neighborhoods.py --sync-divar
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.core.config import get_settings
from backend.app.core.logging import configure_logging
from backend.app.database.seed import seed_all
from backend.app.database.session import dispose_engine, get_session_factory, init_engine

DIVAR_PLACES_URL = "https://map.divarcdn.com/places-web.json"


def fetch_divar_places() -> list[dict]:
    req = urllib.request.Request(
        DIVAR_PLACES_URL,
        headers={"User-Agent": get_settings().CRAWLER_USER_AGENT},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


async def run_seed(sync_divar: bool) -> dict[str, int]:
    configure_logging()
    init_engine()
    extra_places = fetch_divar_places() if sync_divar else None
    factory = get_session_factory()
    async with factory() as session:
        result = await seed_all(session, extra_divar_places=extra_places)
    await dispose_engine()
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed sources and Tehran neighborhoods")
    parser.add_argument(
        "--sync-divar",
        action="store_true",
        help="Also fetch Tehran neighborhood catalog from map.divarcdn.com/places-web.json",
    )
    args = parser.parse_args()
    result = asyncio.run(run_seed(args.sync_divar))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
