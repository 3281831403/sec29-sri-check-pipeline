"""Check screening and integrity comparison.

A check names a page and a resource address.  Screening checks that both names
are present and that the address starts with a slash.

The comparison looks at the first token on the element.  An element with no
tokens is unprotected.

Every accepted check costs one unit per element in the table.
"""

from __future__ import annotations

from . import ALGS, Odometer, STRENGTH


def screen(spec):
    """Return ``(ok, reason)`` for a check."""
    if not isinstance(spec, dict):
        return False, "shape"
    if not {"page", "url"} <= set(spec):
        return False, "fields"
    if not isinstance(spec["page"], str):
        return False, "page"
    if not isinstance(spec["url"], str) or not spec["url"].startswith("/"):
        return False, "url"
    return True, ""


def check(index, cache, spec, odometer=None):
    """Answer one check; returns a verdict dict."""
    odometer = odometer if odometer is not None else Odometer()
    good, reason = screen(spec)
    if not good:
        return {"ok": False, "status": "bogus", "alg": ""}

    odometer.tick(2)
    page = spec["page"]
    url = spec["url"]
    key = (page, url)
    cached = cache.take(key)
    if cached is not None:
        return cached

    for _pair in index["order"]:
        odometer.tick(1)

    tokens = index["tags"].get(key)
    if tokens is None:
        return {"ok": False, "status": "untagged", "alg": ""}
    if not tokens:
        return {"ok": False, "status": "unprotected", "alg": ""}

    chosen = ""
    for alg in ALGS:
        if (url, alg) in index["resources"]:
            chosen = alg
            break
    if not chosen:
        return {"ok": False, "status": "unsupported", "alg": ""}

    token = tokens[0]
    matched = token["alg"] == chosen and index["resources"][(url, chosen)] == token["digest"]
    verdict = {
        "ok": matched,
        "status": "pass" if matched else "fail",
        "alg": chosen,
    }
    cache.hold(key, verdict)
    return verdict