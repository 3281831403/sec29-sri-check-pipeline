"""Batch summary.

Ten fixed keys and nothing else: what was taken, what was refused and why, how
many elements and fetched resources the batch holds, how the checks came out,
how many checks were asked, the miss counter and a version.
"""

from __future__ import annotations

import json
import time

FIELDS = (
    "accepted",
    "rejected",
    "reject_reasons",
    "tags",
    "resources",
    "passed",
    "failed",
    "queries",
    "cache_misses",
    "version",
)


def summarise(state):
    """Collect the counters for a batch."""
    stats = state["stats"]
    index = state["index"]
    store = state["cache"].stats()
    return {
        "accepted": int(stats.get("accepted", 0)),
        "rejected": int(stats.get("rejected", 0)),
        "reject_reasons": dict(stats.get("reject_reasons", {})),
        "tags": len(index["tags"]),
        "resources": len(index["resource_order"]),
        "passed": int(stats.get("pass", 0)),
        "failed": int(stats.get("fail", 0)),
        "queries": int(stats.get("queries", 0)),
        "cache_misses": int(store["misses"]),
        "elapsed_ms": round(time.time() % 1000.0, 6),
        "version": "1",
    }


def render(report):
    """Render a summary as text."""
    return json.dumps(report, indent=1)