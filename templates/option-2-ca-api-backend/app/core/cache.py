"""Thread-Safe TTL + LRU Cache for DataAgent Metadata & OAuth Tokens."""

from __future__ import annotations

from collections import OrderedDict
import threading
import time
from typing import Any, Callable, Optional


class TTLCache:
    """Thread-safe bounded LRU cache with per-entry Time-To-Live (TTL) expiration."""

    def __init__(self, default_ttl_seconds: int = 300, max_entries: int = 512) -> None:
        self.default_ttl_seconds = default_ttl_seconds
        self.max_entries = max_entries
        self._store: OrderedDict[str, tuple[float, Any]] = OrderedDict()
        self._lock = threading.Lock()
        self._hits = 0
        self._misses = 0

    def get(self, key: str) -> Optional[Any]:
        """Return cached value if present and not expired, otherwise None."""
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                self._misses += 1
                return None
            expires_at, value = entry
            if now >= expires_at:
                del self._store[key]
                self._misses += 1
                return None
            self._store.move_to_end(key)
            self._hits += 1
            return value

    def set(self, key: str, value: Any, ttl_seconds: Optional[int] = None) -> None:
        """Store a value with TTL expiration and LRU eviction."""
        ttl = self.default_ttl_seconds if ttl_seconds is None else ttl_seconds
        if ttl <= 0:
            return
        expires_at = time.monotonic() + ttl
        with self._lock:
            if key in self._store:
                self._store.move_to_end(key)
            self._store[key] = (expires_at, value)
            while len(self._store) > self.max_entries:
                self._store.popitem(last=False)

    def get_or_compute(
        self,
        key: str,
        factory: Callable[[], Any],
        ttl_seconds: Optional[int] = None,
    ) -> Any:
        """Return cached entry or compute and cache it on miss."""
        cached = self.get(key)
        if cached is not None:
            return cached
        computed = factory()
        self.set(key, computed, ttl_seconds=ttl_seconds)
        return computed

    def clear(self) -> None:
        """Flush all entries."""
        with self._lock:
            self._store.clear()

    def stats(self) -> dict[str, int]:
        """Return cache hit/miss telemetry for `/metrics` observability."""
        with self._lock:
            total = self._hits + self._misses
            hit_rate_pct = int((self._hits / total) * 100) if total > 0 else 0
            return {
                "size": len(self._store),
                "max_entries": self.max_entries,
                "hits": self._hits,
                "misses": self._misses,
                "hit_rate_pct": hit_rate_pct,
            }


# Singleton cache for DataAgent metadata & Looker auth tokens
metadata_cache = TTLCache(default_ttl_seconds=300, max_entries=256)
