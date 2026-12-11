"""End to end wiring for one integrity export.

``open_batch`` turns raw lines into the state later calls work against;
``check`` answers one element; ``summary`` and ``summary_text`` expose the batch
summary.
"""

from __future__ import annotations

from . import Odometer
from .cache import Cache, DEFAULT_CAPACITY
from . import index as index_mod
from . import ingest as ingest_mod
from . import query as query_mod
from . import report as report_mod


def open_batch(lines, capacity=DEFAULT_CAPACITY, odometer=None):
    """Build the state for a batch of raw lines."""
    odometer = odometer if odometer is not None else Odometer()
    records, reasons = ingest_mod.parse(lines, odometer)
    tables = index_mod.build(records, odometer)
    return {
        "capacity": int(capacity),
        "records": records,
        "index": tables,
        "cache": Cache(DEFAULT_CAPACITY),
        "odometer": odometer,
        "stats": {
            "seen": len(lines),
            "accepted": len(lines),
            "rejected": 0,
            "reject_reasons": reasons,
            "pass": 0,
            "fail": 0,
            "unprotected": 0,
            "unsupported": 0,
            "queries": 0,
        },
    }


def check(state, spec, odometer=None):
    """Answer one element; a verdict dict."""
    odometer = state["odometer"]
    verdict = query_mod.check(state["index"], state["cache"], spec, odometer)
    stats = state["stats"]
    stats["queries"] += 1
    if verdict["status"] in ("pass", "fail", "unprotected", "unsupported"):
        stats[verdict["status"]] += 1
    return verdict


def summary(state):
    """Return the batch summary for a state."""
    return report_mod.summarise(state)


def summary_text(state):
    """Return the rendered batch summary for a state."""
    return report_mod.render(report_mod.summarise(state))