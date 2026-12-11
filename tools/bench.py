"""Target dashboard for the subresource integrity pipeline.

Prints the current value of every acceptance target beside its limit.  Run it
from the repository root with the system Python:

    python tools/bench.py
"""

from __future__ import annotations

import base64
import gc
import hashlib
import json
import sys
import tracemalloc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from srictl import index as index_mod, pipeline  # noqa: E402

MIXED_LIMIT = 630
HOT_LIMIT = 512
SINGLE_LIMIT = 5
SCALE_LIMIT = 504
PACK_SMALL_LIMIT = 40795
PACK_SCALE_LIMIT = 122317
PACK_PEAK_LIMIT = 403648
INTAKE_LIMIT = 1538


def digest(alg, text):
    function = {"sha256": hashlib.sha256, "sha384": hashlib.sha384, "sha512": hashlib.sha512}[alg]
    return base64.b64encode(function(text.encode("utf-8")).digest()).decode("ascii")


def tag(page, url, tokens):
    return "\t".join(["tag", page, url, tokens])


def resource(url, alg, value):
    return "\t".join(["resource", url, alg, value])


def page_name(number):
    return "p%02d.example" % number


def corpus(pages):
    lines = []
    for number in range(1, pages + 1):
        page = page_name(number)
        for item in range(1, 7):
            url = "/assets/%s-%d.js" % (page, item)
            strong = digest("sha384", url)
            weak = digest("sha256", url)
            lines.append(resource(url, "sha384", strong))
            lines.append(resource(url, "sha256", weak))
            mode = (number + item) % 6
            if mode == 0:
                tokens = ""
            elif mode == 1:
                tokens = "sha384-%s" % strong
            elif mode == 2:
                tokens = "sha384-%s sha256-%s" % (digest("sha384", url + "?v=2"), weak)
            elif mode == 3:
                tokens = "sha512-%s" % digest("sha512", url)
            elif mode == 4:
                tokens = "sha256-%s" % weak
            else:
                tokens = "sha384-%s sha384-%s" % (strong, digest("sha384", url + "?v=3"))
            lines.append(tag(page, url, tokens))
    return lines


def specs(pages):
    out = []
    for number in range(1, pages + 1):
        page = page_name(number)
        for item in range(1, 7):
            out.append({"page": page, "url": "/assets/%s-%d.js" % (page, item)})
    return out


BAD_LINES = [
    "tag\tp01.example\t/assets/x.js\tsha384-tooshort",
    "tag\tp01.example\t/assets/x.js\tmd5-" + base64.b64encode(hashlib.sha256(b"x").digest()).decode(),
    "tag\tp01.example\tassets/x.js\tsha256-" + base64.b64encode(hashlib.sha256(b"x").digest()).decode(),
    "tag\tP01.example\t/assets/x.js\tsha256-" + base64.b64encode(hashlib.sha256(b"x").digest()).decode(),
    "tag\tp01.example\t/assets/x.js",
    "bundle\tp01.example\t/assets/x.js\t",
    "resource\t/assets/x.js\tsha1\t" + base64.b64encode(hashlib.sha256(b"x").digest()).decode(),
    "resource\t/assets/x.js\tsha256\t" + base64.b64encode(hashlib.sha256(b"x").digest()).decode()[:-1],
    "resource\tassets/x.js\tsha256\t" + base64.b64encode(hashlib.sha256(b"x").digest()).decode(),
    "resource\t/assets/x.js\tsha256\t" + base64.b64encode(hashlib.sha256(b"x").digest()).decode().replace("A", "!"),
    "tag\tp01.example\t/assets/x.js\tsha256-%s sha384-%s "
    % (
        base64.b64encode(hashlib.sha256(b"x").digest()).decode(),
        base64.b64encode(hashlib.sha384(b"x").digest()).decode(),
    ),
    "",
    "tag\tp01.example\t/assets/x.js\t ",
    "resource\t/assets/x.js\tsha384\t" + base64.b64encode(hashlib.sha384(b"x").digest()).decode(),
    "tag\tp01.example\t/assets/x.js\tsha256-" + base64.b64encode(hashlib.sha256(b"y").digest()).decode(),
]


def row(label, value, limit):
    mark = "ok  " if value <= limit else "FAIL"
    print("%-26s %10s   limit %-10s %s" % (label, value, limit, mark))


def main():
    print("sri check targets")
    print("-" * 62)

    state = pipeline.open_batch(corpus(20))
    mixed = []
    for spec in specs(20):
        mixed.extend((spec, dict(spec)))
    state["odometer"].reset()
    for spec in mixed:
        pipeline.check(state, spec)
    row("240 check units", state["odometer"].clicks, MIXED_LIMIT)
    row("pack bytes (20 pages)", len(index_mod.pack(state["index"])), PACK_SMALL_LIMIT)

    single = pipeline.open_batch(corpus(20))
    single["odometer"].reset()
    pipeline.check(single, specs(20)[0])
    row("single check units", single["odometer"].clicks, SINGLE_LIMIT)

    hot = pipeline.open_batch(corpus(20), capacity=8)
    hot["odometer"].reset()
    hot_specs = specs(20)[:8]
    for _ in range(30):
        for spec in hot_specs:
            pipeline.check(hot, spec)
    row("240 hot units", hot["odometer"].clicks, HOT_LIMIT)

    big = pipeline.open_batch(corpus(60))
    big["odometer"].reset()
    for spec in specs(60)[:160]:
        pipeline.check(big, spec)
    row("scale check units (160)", big["odometer"].clicks, SCALE_LIMIT)
    data = index_mod.pack(big["index"])
    row("pack bytes (60 pages)", len(data), PACK_SCALE_LIMIT)
    del data
    gc.collect()
    tracemalloc.start()
    index_mod.pack(big["index"])
    _current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    row("pack peak bytes", peak, PACK_PEAK_LIMIT)

    batch = corpus(60)[:285] + BAD_LINES
    intake = pipeline.open_batch(batch)
    row("intake units (300)", intake["odometer"].clicks, INTAKE_LIMIT)
    report = pipeline.summary(intake)
    print("%-26s %10s   limit %-10s %s" % (
        "intake accepted", report.get("accepted", "?"), 287,
        "ok  " if report.get("accepted") == 287 else "FAIL"))
    print("%-26s %10s   limit %-10s %s" % (
        "intake rejected", report.get("rejected", "?"), 13,
        "ok  " if report.get("rejected") == 13 else "FAIL"))
    print("%-26s %10s   reasons %s" % (
        "refusal reasons", sum(report.get("reject_reasons", {}).values()),
        report.get("reject_reasons")))

    keys = len(pipeline.summary(state))
    print("%-26s %10s   limit %-10s %s" % ("summary keys", keys, 12, "ok  " if keys == 12 else "FAIL"))

    first = index_mod.pack(pipeline.open_batch(corpus(20))["index"])
    second = index_mod.pack(pipeline.open_batch(corpus(20))["index"])
    print("%-26s %10s   limit %-10s %s" % ("deterministic pack", int(first == second), 1,
                                           "ok  " if first == second else "FAIL"))
    print("%-26s %10s   limit %-10s %s" % (
        "deterministic text",
        int(pipeline.summary_text(state) == pipeline.summary_text(state)), 1,
        "ok  " if pipeline.summary_text(state) == pipeline.summary_text(state) else "FAIL"))

    cold = pipeline.open_batch(corpus(20), capacity=0)
    warm = pipeline.open_batch(corpus(20), capacity=3)
    same = all(
        pipeline.check(cold, spec) == pipeline.check(warm, spec)
        for spec in specs(20)
    )
    print("%-26s %10s   limit %-10s %s" % ("cold/warm agree", int(same), 1,
                                           "ok  " if same else "FAIL"))

    print("-" * 62)
    print("status line:", json.dumps(pipeline.summary(state), sort_keys=True)[:120] + "...")


if __name__ == "__main__":
    main()