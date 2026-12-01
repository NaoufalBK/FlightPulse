from __future__ import annotations

from dataclasses import dataclass
from threading import Lock
from time import monotonic
from typing import Callable, Generic, TypeVar


T = TypeVar("T")


@dataclass
class _Entry(Generic[T]):
    expires_at: float
    value: T


class TTLCache(Generic[T]):
    """Small process-local cache; not a global quota control mechanism."""

    def __init__(self, ttl_seconds: float = 15, max_entries: int = 128) -> None:
        self.ttl_seconds = ttl_seconds
        self.max_entries = max_entries
        self._entries: dict[str, _Entry[T]] = {}
        self._lock = Lock()

    def get_or_set(self, key: str, factory: Callable[[], T]) -> T:
        with self._lock:
            entry = self._entries.get(key)
            if entry and entry.expires_at > monotonic():
                return entry.value
            value = factory()
            self._entries.pop(key, None)
            if len(self._entries) >= self.max_entries:
                del self._entries[next(iter(self._entries))]
            self._entries[key] = _Entry(monotonic() + self.ttl_seconds, value)
            return value
