"""Launch the Flet desktop application (communicating with FastAPI via REST)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from frontend.app.main import run_desktop

if __name__ == "__main__":
    run_desktop()
