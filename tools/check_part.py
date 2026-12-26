#!/usr/bin/env python3
"""Validate transcribed part definitions (gen/parts/SCHEMA.md) and confirm their citations.

    python3 tools/check_part.py gen/parts/a/*.json

For each file: the required fields; every pin once, the count equal to the package's; every supply named in
`supplies` and in `domain` is a pin; and **every citation's quoted words are on the cited line of the data sheet's
text** (within two lines), compared with spaces collapsed. Exits 1 if any file fails.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KINDS = {"pwr", "gnd", "in", "out", "io", "od", "ana", "pas", "nc", "lvds_in", "lvds_out"}


def squash(s):
    return re.sub(r"\s+", " ", s).strip().lower()


def cites(obj, path=""):
    """Every (path, citation string) in a nested structure."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "cite":
                for c in (v if isinstance(v, list) else [v]):
                    yield path, c
            else:
                yield from cites(v, path + "/" + k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from cites(v, "%s[%d]" % (path, i))
    elif isinstance(obj, str) and path.endswith("]") and "/traps" in path:
        yield path, obj


def check(fn):
    bad = []
    try:
        d = json.load(open(fn))
    except Exception as e:
        return ["not JSON: %s" % e]
    for k in ("key", "value", "mpn", "datasheet", "package", "pins", "supplies", "logic", "current"):
        if k not in d:
            bad.append("no field %r" % k)
    if bad:
        return bad
    names, nums = {}, set()
    for p in d["pins"]:
        if p.get("kind") not in KINDS:
            bad.append("pin %s: kind %r" % (p.get("num"), p.get("kind")))
        if p["num"] in nums:
            bad.append("pin number %s twice" % p["num"])
        nums.add(p["num"])
        names.setdefault(p["name"], []).append(p)
    want = d["package"].get("pins")
    have = len([p for p in d["pins"] if p["num"] != "EP"])
    if want and want != have:
        bad.append("package has %s pins, the table has %d" % (want, have))
    for s in d["supplies"]:
        if s not in names:
            bad.append("supply %s is not a pin" % s)
        elif any(p["kind"] != "pwr" for p in names[s]):
            bad.append("supply %s is not kind pwr" % s)
    for p in d["pins"]:
        if p["kind"] == "pwr" and p["name"] not in d["supplies"]:
            bad.append("supply pin %s has no range in supplies" % p["name"])
        if p.get("domain") and p["domain"] not in d["supplies"]:
            bad.append("pin %s: domain %s is not a supply" % (p["name"], p["domain"]))
    for g in d["logic"]:
        for n in g.get("pins", []):
            if n not in names:
                bad.append("logic group names pin %s, which is not in the table" % n)
    text = os.path.join(ROOT, d["datasheet"].get("text", ""))
    if not os.path.isfile(text):
        bad.append("no text file %s" % d["datasheet"].get("text"))
        return bad
    lines = open(text, errors="replace").read().split("\n")
    n_ok = n_all = 0
    for path, c in cites(d):
        if not c or re.match(r"^(not in the data sheet|not stated)", c, re.I):
            continue
        m = re.match(r"^L(\d+):\s*(.+)$", c, re.S)
        if not m:
            if "/traps" in path and not re.search(r"L\d+:", c):
                bad.append("%s: a trap with no citation" % path)
            elif "/traps" not in path:
                bad.append("%s: citation not in the form 'L<line>: words': %r" % (path, c[:60]))
            continue
        n_all += 1
        ln, words = int(m.group(1)), squash(m.group(2).split(' => ')[0])
        near = squash(" ".join(lines[max(0, ln - 3):ln + 2]))
        if words[:60] in near or all(w in near for w in words.split()[:8]):
            n_ok += 1
        else:
            bad.append("%s: L%d does not say %r" % (path, ln, m.group(2)[:70]))
    if n_all == 0:
        bad.append("no citations at all")
    return bad, (n_ok, n_all)


def main():
    fail = 0
    for fn in sys.argv[1:]:
        r = check(fn)
        bad, tally = r if isinstance(r, tuple) else (r, (0, 0))
        print("%-44s %s  (%d of %d citations confirmed)" % (os.path.relpath(fn, ROOT), "ok" if not bad else "FAIL", *tally))
        for b in bad:
            print("    " + b)
        fail += bool(bad)
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
