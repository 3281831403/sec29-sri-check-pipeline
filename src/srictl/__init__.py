"""Subresource integrity review pipeline.

Stages exchange plain dicts; these shapes are the frozen contract:

    Token   = {"alg": str, "digest": str}
    Tag     = {"page": str, "url": str, "tokens": [Token]}
    Record  = {"id": int, "kind": str, "page": str, "url": str,
               "tokens": [Token]}
    Spec    = {"page": str, "url": str}
    Verdict = {"ok": bool, "status": str, "alg": str}

One line is one fact: ``kind<TAB>a<TAB>b<TAB>c``.  A ``tag`` line names the
page, the resource and the integrity tokens copied onto the element; a
``resource`` line names the resource, the algorithm and one digest the fetched
bytes really have.

A verdict is ``pass`` when the strongest algorithm offered both by the element
and by the fetched bytes agrees on a digest, ``fail`` when they disagree,
``unprotected`` when the element carries no tokens, ``unsupported`` when no
offered algorithm has a fetched digest, ``missing`` when the resource was never
fetched and ``untagged`` when the page does not use that resource.

Every stage charges abstract work units.  A caller may hand in an
:class:`Odometer`; without one the stage uses a throw-away counter, so
accounting never survives a call.
"""

from __future__ import annotations

__all__ = ["Odometer", "ALGS", "STRENGTH", "STATUSES", "__version__"]

__version__ = "1"

ALGS = ("sha256", "sha384", "sha512")

STRENGTH = ("sha512", "sha384", "sha256")

STATUSES = ("pass", "fail", "unprotected", "unsupported", "missing", "untagged")

DIGEST_LENGTH = {"sha256": 44, "sha384": 64, "sha512": 88}


class Odometer:
    """Accumulates abstract work units."""

    __slots__ = ("clicks",)

    def __init__(self):
        self.clicks = 0

    def tick(self, amount=1):
        amount = int(amount)
        if amount > 0:
            self.clicks += amount

    def reset(self):
        self.clicks = 0

    def __repr__(self):  # pragma: no cover - debugging aid
        return "Odometer(clicks=%d)" % self.clicks