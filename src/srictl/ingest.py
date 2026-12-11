"""Intake for one integrity export.

A line is four tab separated facts: ``kind<TAB>a<TAB>b<TAB>c``.  A ``tag`` line
carries the page, the resource address and the integrity tokens; a ``resource``
line carries the resource address, the algorithm and the digest of the bytes.

Pages are one to three lower case labels; resource addresses are absolute paths
below eighty characters; a token is ``alg-digest`` with a digest of the exact
length its algorithm uses.

An entry is taken whole or refused under the first rule it broke.  Reading a
line costs one unit; taking it costs two more.
"""

from __future__ import annotations

import re

from . import ALGS, DIGEST_LENGTH, Odometer

PAGE_MAX = 60
URL_MAX = 80

_BASE64 = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789+/=")

_PAGE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,22}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,22}[a-z0-9])?){0,2}$")
_URL = re.compile(r"^/[A-Za-z0-9_./-]*$")


def page_ok(text):
    """True when ``text`` is a well formed page name."""
    return isinstance(text, str) and 0 < len(text) <= PAGE_MAX and bool(_PAGE.match(text))


def url_ok(text):
    """True when ``text`` is a well formed resource address."""
    if not isinstance(text, str) or not 0 < len(text) <= URL_MAX:
        return False
    if not text.startswith("/") or text.endswith("/") or "//" in text or ".." in text:
        return False
    return bool(_URL.match(text))


def token_ok(alg, digest):
    """True when ``digest`` has the exact length and alphabet for ``alg``."""
    if alg not in ALGS or not isinstance(digest, str):
        return False
    if len(digest) != DIGEST_LENGTH[alg]:
        return False
    return all(character in _BASE64 for character in digest)


def tokens_ok(text):
    """True when the token list is empty or well formed."""
    if text == "":
        return True
    for item in text.split(" "):
        if item.count("-") != 1:
            return False
        alg, digest = item.split("-")
        if not token_ok(alg, digest):
            return False
    return True


def parse_tokens(text):
    """Split a token list into plain dicts."""
    tokens = []
    if text == "":
        return tokens
    for item in text.split(" "):
        alg, digest = item.split("-")
        tokens.append({"alg": alg, "digest": digest})
    return tokens


def parse(lines, odometer=None):
    """Split raw lines into records; returns ``(records, reasons)``."""
    odometer = odometer if odometer is not None else Odometer()
    records = []
    reasons = {}

    def refuse(code):
        reasons[code] = reasons.get(code, 0) + 1

    for line in lines:
        odometer.tick(1)
        if not isinstance(line, str):
            refuse("shape")
            continue
        parts = line.split("\t")
        if len(parts) != 4:
            refuse("shape")
            continue
        kind, first, second, third = parts
        if kind == "tag":
            page, url, integrity = first, second, third
            if not page_ok(page):
                refuse("page")
                continue
            if not url_ok(url):
                refuse("url")
                continue
            if not tokens_ok(integrity):
                refuse("token")
                continue
            odometer.tick(2)
            records.append(
                {
                    "id": len(records),
                    "kind": "tag",
                    "page": page,
                    "url": url,
                    "tokens": parse_tokens(integrity),
                }
            )
            continue
        if kind == "resource":
            url, alg, digest = first, second, third
            if not url_ok(url):
                refuse("url")
                continue
            if alg not in ALGS:
                refuse("alg")
                continue
            if not token_ok(alg, digest):
                refuse("digest")
                continue
            odometer.tick(2)
            records.append(
                {
                    "id": len(records),
                    "kind": "resource",
                    "page": "",
                    "url": url,
                    "tokens": [{"alg": alg, "digest": digest}],
                }
            )
            continue
        refuse("kind")
    return records, reasons
