"""TTL cache for stable cloud metadata (e.g., S3 bucket regions) to conserve API budgets."""

from __future__ import annotations

import time
from typing import Any


class MetadataTTLCache:
    """In-memory TTL cache for stable resource metadata."""

    def __init__(self, ttl_seconds: float = 3600.0) -> None:
        self.ttl_seconds = ttl_seconds
        self._store: dict[str, tuple[float, Any]] = {}

    def get(self, key: str) -> Any | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        expires_at, val = entry
        if time.monotonic() > expires_at:
            self._store.pop(key, None)
            return None
        return val

    def set(self, key: str, value: Any) -> None:
        self._store[key] = (time.monotonic() + self.ttl_seconds, value)
