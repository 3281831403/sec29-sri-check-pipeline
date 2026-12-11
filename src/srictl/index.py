"""Tag and resource tables.

Tags are filed under the pair (page, address); resources under the pair
(address, algorithm).  When more than one accepted line names the same pair the
later export line wins, so folding the records in arrival order overwrites.

The packed form is deterministic: fixed key order, compact JSON and no clock
fields, so the same tables always render the same bytes regardless of line
order or call time.
"""

from __future__ import annotations

import json

from . import Odometer

PACK_TAG = "sri-checks/1"


def build(records, odometer=None):
    """Fold records into the two tables; later lines win."""
    odometer = odometer if odometer is not None else Odometer()
    tags = {}
    resources = {}
    for record in records:
        odometer.tick(1 + len(record["tokens"]))
        if record["kind"] == "tag":
            tags[(record["page"], record["url"])] = [
                dict(token) for token in record["tokens"]
            ]
        else:
            token = record["tokens"][0]
            resources[(record["url"], token["alg"])] = token["digest"]
    order = sorted(tags)
    urls = sorted(resources)
    return {
        "tags": tags,
        "resources": resources,
        "order": order,
        "resource_order": urls,
    }


def pack(index):
    """Write the tables out as deterministic bytes."""
    tag_rows = []
    for page, url in index["order"]:
        tokens = [
            [token["alg"], token["digest"]] for token in index["tags"][(page, url)]
        ]
        tag_rows.append([page, url, tokens])
    resource_rows = []
    for url, alg in index["resource_order"]:
        resource_rows.append([url, alg, index["resources"][(url, alg)]])
    payload = {"k": PACK_TAG, "t": tag_rows, "r": resource_rows}
    return json.dumps(payload, separators=(",", ":")).encode("utf-8")


def unpack(data):
    """Rebuild the tables from :func:`pack` output."""
    payload = json.loads(data.decode("utf-8"))
    if payload.get("k") != PACK_TAG:
        raise ValueError("unknown integrity payload")
    tags = {}
    for page, url, tokens in payload["t"]:
        tags[(page, url)] = [
            {"alg": alg, "digest": digest} for alg, digest in tokens
        ]
    resources = {}
    for url, alg, digest in payload["r"]:
        resources[(url, alg)] = digest
    return {
        "tags": tags,
        "resources": resources,
        "order": sorted(tags),
        "resource_order": sorted(resources),
    }
