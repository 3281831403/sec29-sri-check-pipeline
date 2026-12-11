"""Check screening and integrity comparison.

A check names a page and a resource address.  Screening checks that both names
are present strings and that the address starts with a slash; a screened check
is rejected as ``bogus`` before any state is touched, so bogus questions never
move the counters, the cache or the packed tables.

The comparison uses the strongest algorithm offered both by the element tokens
and by the fetched digests.  Within that algorithm any single token that equals
the fetched digest passes; a mismatch fails even when a weaker algorithm would
have matched.  The other four verdicts stay distinct:

* ``unprotected`` -- the element carries no tokens;
* ``missing``     -- the element names an algorithm but the resource was never
  fetched at all;
* ``unsupported`` -- the resource was fetched, but under none of the element's
  algorithms;
* ``untagged``    -- the page does not use that resource.

Every accepted check is resolved by direct table lookups: one unit for the
screen and cache probe, two more on a cache miss.
"""

from __future__ import annotations

import copy

from . import Odometer, STRENGTH


def screen(spec):
    """Return ``(ok, reason)`` for a check."""
    if not isinstance(spec, dict):
        return False, "shape"
    if not {"page", "url"} <= set(spec):
        return False, "fields"
    page = spec["page"]
    url = spec["url"]
    if not isinstance(page, str) or not page:
        return False, "page"
    if not isinstance(url, str) or not url.startswith("/"):
        return False, "url"
    return True, ""


def _strongest_shared(tag_tokens, resources, url):
    """Pick the strongest algorithm the element and the fetch both offer."""
    offered = {token["alg"] for token in tag_tokens}
    fetched = {alg for (resource_url, alg) in resources if resource_url == url}
    for alg in STRENGTH:
        if alg in offered and alg in fetched:
            return alg
    return ""


def check(index, cache, spec, odometer=None):
    """Answer one check; returns a verdict dict."""
    odometer = odometer if odometer is not None else Odometer()
    good, _reason = screen(spec)
    if not good:
        return {"ok": False, "status": "bogus", "alg": ""}

    odometer.tick(1)
    page = spec["page"]
    url = spec["url"]
    key = (page, url)
    cached = cache.take(key)
    if cached is not None:
        return cached

    odometer.tick(2)
    tokens = index["tags"].get(key)
    if tokens is None:
        verdict = {"ok": False, "status": "untagged", "alg": ""}
        cache.hold(key, verdict)
        return copy.deepcopy(verdict)
    if not tokens:
        verdict = {"ok": False, "status": "unprotected", "alg": ""}
        cache.hold(key, verdict)
        return copy.deepcopy(verdict)

    if not any(resource_url == url for resource_url, _alg in index["resources"]):
        verdict = {"ok": False, "status": "missing", "alg": ""}
        cache.hold(key, verdict)
        return copy.deepcopy(verdict)

    chosen = _strongest_shared(tokens, index["resources"], url)
    if not chosen:
        verdict = {"ok": False, "status": "unsupported", "alg": ""}
        cache.hold(key, verdict)
        return copy.deepcopy(verdict)

    fetched = index["resources"][(url, chosen)]
    matched = any(
        token["alg"] == chosen and token["digest"] == fetched
        for token in tokens
    )
    verdict = {
        "ok": matched,
        "status": "pass" if matched else "fail",
        "alg": chosen,
    }
    cache.hold(key, verdict)
    return copy.deepcopy(verdict)
