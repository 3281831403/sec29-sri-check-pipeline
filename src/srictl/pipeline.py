"""End to end wiring for one integrity export.

``open_batch`` turns raw lines into the state later calls work against;
``check`` answers one element; ``summary`` and ``summary_text`` expose the batch
summary.  A rejected check (``bogus``) never touches the counters, the cache or
the tables, so the summary and packed bytes are identical before and after any
number of ill formed questions.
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
    rejected = sum(reasons.values())
    return {
        "capacity": int(capacity),
        "records": records,
        "index": tables,
        "cache": Cache(int(capacity)),
        "odometer": odometer,
        "stats": {
            "seen": len(lines),
            "accepted": len(records),
            "rejected": rejected,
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
    meter = odometer if odometer is not None else state["odometer"]
    verdict = query_mod.check(state["index"], state["cache"], spec, meter)
    stats = state["stats"]
    status = verdict["status"]
    if status in ("pass", "fail", "unprotected", "unsupported", "missing", "untagged"):
        stats["queries"] += 1
        if status in ("pass", "fail", "unprotected", "unsupported"):
            stats[status] += 1
    return verdict


def summary(state):
    """Return the batch summary for a state."""
    return report_mod.summarise(state)


def summary_text(state):
    """Return the rendered batch summary for a state."""
    return report_mod.render(report_mod.summarise(state))
