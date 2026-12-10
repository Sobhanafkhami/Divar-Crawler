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
    divar_authenticated: bool = False
    divar_phone_masked: Optional[str] = None
    divar_quota_used: int = 0
    divar_quota_limit: int = 25
    divar_quota_remaining: int = 25
    last_error: Optional[str] = None
    on_navigate: Optional[Callable[[int], None]] = None
    on_status_change: Optional[Callable[[], None]] = None
