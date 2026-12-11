"""Tag and resource tables.

Tags are filed under the pair (page, address); resources under the pair
(address, algorithm).  An earlier line for the same pair is kept, because the
first sighting is treated as the canonical one.

The packed form lists tags and resources with the facts as they arrived.
"""

from __future__ import annotations

import json
import time

from . import Odometer

PACK_TAG = "sri-checks/1"


def build(records, odometer=None):
    """Fold records into the two tables."""
    odometer = odometer if odometer is not None else Odometer()
    tags = {}
    resources = {}
    for record in records:
        odometer.tick(1 + len(record["tokens"]))
        if record["kind"] == "tag":
            tags.setdefault(
                (record["page"], record["url"]),
                [dict(token) for token in record["tokens"]],
            )
        else:
            token = record["tokens"][0]
            resources.setdefault((record["url"], token["alg"]), token["digest"])
    order = sorted(tags)
    urls = sorted(resources)
    return {
        "tags": tags,
        "resources": resources,
        "order": order,
        "resource_order": urls,
    }


def pack(index):
    """Write the tables out as bytes."""
    tag_rows = []
    for page, url in index["order"]:
        tokens = [
            [token["alg"], token["digest"]] for token in index["tags"][(page, url)]
        ]
        tag_rows.append([page, url, tokens])
    resource_rows = []
    for url, alg in index["resource_order"]:
        resource_rows.append([url, alg, index["resources"][(url, alg)]])
    payload = {"k": PACK_TAG, "t": tag_rows, "r": resource_rows, "at": round(time.time(), 6)}
    return json.dumps(payload, indent=1).encode("utf-8")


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