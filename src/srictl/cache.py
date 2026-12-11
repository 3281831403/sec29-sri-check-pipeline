"""Bounded store for answered checks.

A check is named by the full ``(page, address)`` pair, so two resources on the
same page never share a verdict.  The store keeps the most recent verdicts and
retires the oldest one before admitting a new key when it is full; a capacity
of zero disables caching altogether.

Verdicts cross the boundary as copies, so a caller that mutates the dict it
received cannot poison later answers.
"""

from __future__ import annotations

import copy
from collections import OrderedDict

DEFAULT_CAPACITY = 6


class Cache:
    """A small key/value store with a resident cap."""

    def __init__(self, capacity=DEFAULT_CAPACITY):
        self.capacity = int(capacity)
        self._data = OrderedDict()
        self.hits = 0
        self.misses = 0

    def take(self, key):
        if key in self._data:
            self.hits += 1
            self._data.move_to_end(key)
            return copy.deepcopy(self._data[key])
        self.misses += 1
        return None

    def hold(self, key, verdict):
        if self.capacity <= 0:
            return
        if key in self._data:
            self._data[key] = copy.deepcopy(verdict)
            self._data.move_to_end(key)
            return
        if len(self._data) >= self.capacity:
            self._data.popitem(last=False)
        self._data[key] = copy.deepcopy(verdict)

    def stats(self):
        return {"hits": self.hits, "misses": self.misses, "size": len(self._data)}

    def keys(self):
        return list(self._data)
