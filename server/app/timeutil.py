"""时间小工具（统一 ISO 时间的写法）。"""
from __future__ import annotations

from datetime import datetime, timezone


def utc_now_iso() -> str:
    """UTC ISO-8601，例如 2026-12-15T01:23:45Z。"""
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
