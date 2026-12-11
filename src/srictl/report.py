"""Batch summary.

Twelve fixed keys and nothing else: what was taken, what was refused and why,
how many elements and fetched resources the batch holds, how the checks came
out across the four counted verdicts, how many checks were asked, and the two
cache counters.  The rendered text holds no clock or environment field, so the
same state always renders the same bytes.
"""

from __future__ import annotations

import json

FIELDS = (
    "accepted",
    "rejected",
    "reject_reasons",
    "tags",
    "resources",
    "passed",
    "failed",
    "unprotected",
    "unsupported",
    "queries",
    "cache_hits",
    "cache_misses",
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
        "unprotected": int(stats.get("unprotected", 0)),
        "unsupported": int(stats.get("unsupported", 0)),
        "queries": int(stats.get("queries", 0)),
        "cache_hits": int(store["hits"]),
        "cache_misses": int(store["misses"]),
    }


def render(report):
    """Render a summary as deterministic text."""
    return json.dumps(report, sort_keys=True)
