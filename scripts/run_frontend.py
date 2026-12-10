"""Launch the Flet desktop application (communicating with FastAPI via REST)."""

from __future__ import annotations

import sys
from pathlib import Path

if not getattr(sys, "frozen", False):
    ROOT = Path(__file__).resolve().parents[1]
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
else:
    ROOT = Path(sys.executable).resolve().parent

from frontend.app.services.client_config import load_frontend_env

load_frontend_env(source_root=ROOT)

from frontend.app.main import run_desktop

if __name__ == "__main__":
    run_desktop()
