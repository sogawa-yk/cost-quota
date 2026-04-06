"""Simple in-memory response cache with TTL-based expiry."""

from __future__ import annotations

import hashlib
import time
from typing import Any

from src.config import get_settings


class ResponseCache:
    """In-memory cache with per-key TTL support."""

    def __init__(self, default_ttl: int | None = None) -> None:
        self._store: dict[str, tuple[Any, float]] = {}
        self._default_ttl = default_ttl or get_settings().cache_ttl_seconds

    def get(self, key: str) -> Any | None:
        """Return the cached value for *key*, or None if missing/expired."""
        entry = self._store.get(key)
        if entry is None:
            return None
        value, expires_at = entry
        if time.monotonic() > expires_at:
            del self._store[key]
            return None
        return value

    def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        """Store *value* under *key* with an optional TTL (seconds)."""
        ttl = ttl if ttl is not None else self._default_ttl
        expires_at = time.monotonic() + ttl
        self._store[key] = (value, expires_at)

    def invalidate(self, key: str) -> None:
        """Remove *key* from the cache if present."""
        self._store.pop(key, None)

    @staticmethod
    def query_hash(query: str) -> str:
        """Return a hex SHA-256 digest suitable for use as a cache key."""
        return hashlib.sha256(query.encode("utf-8")).hexdigest()


_cache: ResponseCache | None = None


def get_cache() -> ResponseCache:
    """Return the singleton ResponseCache instance (for dependency injection)."""
    global _cache
    if _cache is None:
        _cache = ResponseCache()
    return _cache
