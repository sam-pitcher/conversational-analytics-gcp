"""Thread-Safe TTL + LRU Cache for Knowledge Catalog Active Context & Attested Computations.

Prevents repeated ADK tool invocations from making redundant network calls to
Knowledge Catalog (`lookupContext` / Context Sets) within the configured TTL window.
"""

from __future__ import annotations

from collections import OrderedDict
import threading
import time
from typing import Any, Optional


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

    def clear(self) -> None:
        with self._lock:
            self._store.clear()

    def stats(self) -> dict[str, int]:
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


knowledge_catalog_cache = TTLCache(default_ttl_seconds=300, max_entries=256)
