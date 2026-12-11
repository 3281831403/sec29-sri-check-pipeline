"""Public smoke tests for the subresource integrity pipeline.

Five checks: the batch summary shape, intake refusal, a passing element, a
failing element whose weaker token would have matched, and the three statuses
that are not pass or fail.
"""

from __future__ import annotations

import base64
import hashlib

from srictl import pipeline

SUMMARY_KEYS = {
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
}


def digest(alg, text):
    function = {"sha256": hashlib.sha256, "sha384": hashlib.sha384, "sha512": hashlib.sha512}[alg]
    return base64.b64encode(function(text.encode("utf-8")).digest()).decode("ascii")


def tag(page, url, tokens):
    return "\t".join(["tag", page, url, tokens])


def resource(url, alg, value):
    return "\t".join(["resource", url, alg, value])


def sample():
    url = "/assets/app.js"
    good = digest("sha384", url)
    weak = digest("sha256", url)
    return [
        resource(url, "sha384", good),
        resource(url, "sha256", weak),
        tag("shop.example", url, "sha384-%s" % good),
    ]


def test_batch_summary_shape():
    state = pipeline.open_batch(sample())
    report = pipeline.summary(state)
    assert set(report) == SUMMARY_KEYS
    assert report["accepted"] == 3
    assert report["rejected"] == 0
    assert report["tags"] == 1
    assert report["resources"] == 2
    assert report["queries"] == 0


def test_intake_refuses_broken_line():
    lines = sample() + [
        tag("shop.example", "/assets/app.js", "sha384-tooshort"),
        tag("shop.example", "/assets/app.js", "md5-%s" % digest("sha256", "x")),
        tag("shop.example", "assets/app.js", "sha256-%s" % digest("sha256", "x")),
        "tag\tshop.example\t/assets/app.js",
        "bundle\tshop.example\t/assets/app.js\t",
    ]
    state = pipeline.open_batch(lines)
    assert state["stats"]["accepted"] == 3
    assert state["stats"]["rejected"] == 5
    assert state["stats"]["reject_reasons"] == {"token": 2, "url": 1, "shape": 1, "kind": 1}


def test_element_passes_with_the_strongest_token():
    state = pipeline.open_batch(sample())
    verdict = pipeline.check(state, {"page": "shop.example", "url": "/assets/app.js"})
    assert verdict == {"ok": True, "status": "pass", "alg": "sha384"}


def test_weaker_match_does_not_rescue_a_failing_strong_token():
    url = "/assets/app.js"
    right = digest("sha384", url)
    wrong = digest("sha384", url + "?v=2")
    weak = digest("sha256", url)
    lines = asset_pair(url, right, weak) + [
        tag("shop.example", url, "sha384-%s sha256-%s" % (wrong, weak)),
    ]
    state = pipeline.open_batch(lines)
    verdict = pipeline.check(state, {"page": "shop.example", "url": url})
    assert verdict["status"] == "fail"
    assert verdict["alg"] == "sha384"


def asset_pair(url, strong, weak):
    return [resource(url, "sha384", strong), resource(url, "sha256", weak)]


def test_other_statuses():
    lines = sample() + [
        tag("shop.example", "/assets/bare.js", ""),
        resource("/assets/other.js", "sha256", digest("sha256", "/assets/other.js")),
        tag("shop.example", "/assets/other.js", "sha512-%s" % digest("sha512", "/assets/other.js")),
        tag("shop.example", "/assets/absent.js", "sha256-%s" % digest("sha256", "absent")),
    ]
    state = pipeline.open_batch(lines)
    bare = pipeline.check(state, {"page": "shop.example", "url": "/assets/bare.js"})
    assert bare["status"] == "unprotected"
    other = pipeline.check(state, {"page": "shop.example", "url": "/assets/other.js"})
    assert other["status"] == "unsupported"
    absent = pipeline.check(state, {"page": "shop.example", "url": "/assets/absent.js"})
    assert absent["status"] == "missing"
    untagged = pipeline.check(state, {"page": "shop.example", "url": "/assets/never.js"})
    assert untagged["status"] == "untagged"
