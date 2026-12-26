"""In-memory string store, LRU eviction, UTF-8 accounting and heap-based TTL."""

import time

from doubly_linked_list import DoublyLinkedList
from hash_map import HashMap
from min_heap import MinHeap


NANOSECONDS = 1_000_000_000


class OutOfMemoryError(Exception):
    """An individual key-value entry cannot fit within maxmemory."""


class _Entry:
    __slots__ = ("value", "memory", "lru_node", "expire_at")

    def __init__(self, value, memory, lru_node):
        self.value = value
        self.memory = memory
        self.lru_node = lru_node
        self.expire_at = None


class RedisStore:
    """Compose the three custom data structures into the storage engine."""

    def __init__(self, clock=None):
        self._data = HashMap()
        self._lru = DoublyLinkedList()
        self._expiry = MinHeap()
        self._clock = time.monotonic_ns if clock is None else clock
        self.used_memory = 0
        self.maxmemory = 0
        self.evicted_keys = 0

    @staticmethod
    def _entry_size(key, value):
        return len(key.encode("utf-8")) + len(value.encode("utf-8"))

    def _remove(self, key):
        """Delete data and LRU node, invalidate TTL, and subtract memory once."""
        entry = self._data.remove(key)
        if entry is None:
            return False
        self._lru.remove_node(entry.lru_node)
        self.used_memory -= entry.memory
        # Old heap records are now invalid; lazy deletion skips them on pop.
        entry.expire_at = None
        return True

    def _purge_expired(self, now=None):
        """Process only due heap roots, ignoring obsolete expiry records."""
        if now is None:
            now = self._clock()
        first = self._expiry.peek()
        while first is not None and first[0] <= now:
            expire_at, key = self._expiry.pop()
            entry = self._data.get(key)
            # A deleted, overwritten or re-expired key leaves an old record.
            if entry is not None and entry.expire_at == expire_at:
                self._remove(key)
            first = self._expiry.peek()

    def _evict(self):
        """Remove least-recently-used entries until the byte limit is met."""
        while self.maxmemory > 0 and self.used_memory > self.maxmemory:
            key = self._lru.tail.data
            self._remove(key)
            self.evicted_keys += 1

    def set(self, key, value):
        """SET: insert or overwrite, reset TTL, update LRU, enforce memory."""
        self._purge_expired()
        memory = self._entry_size(key, value)
        # Reject an oversized entry before changing the old entry or evicting.
        if self.maxmemory > 0 and memory > self.maxmemory:
            raise OutOfMemoryError
        entry = self._data.get(key)
        if entry is None:
            node = self._lru.insert_front(key)
            self._data.put(key, _Entry(value, memory, node))
            self.used_memory += memory
        else:
            self.used_memory += memory - entry.memory
            entry.value = value
            entry.memory = memory
            entry.expire_at = None
            self._lru.move_to_front(entry.lru_node)
        self._evict()

    def get(self, key):
        """GET: check expiration before updating LRU on a successful read."""
        self._purge_expired()
        entry = self._data.get(key)
        if entry is None:
            return None
        self._lru.move_to_front(entry.lru_node)
        return entry.value

    def delete(self, key):
        """DEL: remove a live key and return 1, otherwise return 0."""
        self._purge_expired()
        return int(self._remove(key))

    def exists(self, key):
        self._purge_expired()
        return int(self._data.contains(key))

    def dbsize(self):
        self._purge_expired()
        return self._data.size()

    def keys(self):
        self._purge_expired()
        return self._data.keys()

    def set_maxmemory(self, limit):
        """Apply a nonnegative byte limit (zero is unlimited)."""
        if limit < 0:
            raise ValueError("maxmemory must be nonnegative")
        self._purge_expired()
        self.maxmemory = limit
        # Keep the limit valid immediately even when lowering it at runtime.
        self._evict()

    def info_memory(self):
        self._purge_expired()
        return self.used_memory, self.maxmemory, self.evicted_keys

    def expire(self, key, seconds):
        """EXPIRE: schedule a live key, or delete it immediately at <= 0."""
        now = self._clock()
        self._purge_expired(now)
        entry = self._data.get(key)
        if entry is None:
            return 0
        if seconds <= 0:
            self._remove(key)
            return 1
        entry.expire_at = now + seconds * NANOSECONDS
        self._expiry.push((entry.expire_at, key))
        return 1

    def ttl(self, key):
        """TTL: -2 if absent, -1 if persistent, otherwise whole seconds."""
        now = self._clock()
        self._purge_expired(now)
        entry = self._data.get(key)
        if entry is None:
            return -2
        if entry.expire_at is None:
            return -1
        return (entry.expire_at - now) // NANOSECONDS
