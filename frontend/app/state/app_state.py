"""Shared UI state container."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Callable, Optional


@dataclass
class AppState:
    """Mutable client-side state shared across desktop screens."""

    active_tab_index: int = 0
    export_dir: str = field(default_factory=lambda: os.getenv("EXPORT_DIR", "./exports"))
    neighborhoods: list[dict[str, Any]] = field(default_factory=list)
    backend_online: bool = False
    active_worker_state: str = "idle"
    sidebar_collapsed: bool = False
    last_error: Optional[str] = None
    on_navigate: Optional[Callable[[int], None]] = None
    on_status_change: Optional[Callable[[], None]] = None
