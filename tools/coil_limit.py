#!/usr/bin/env python3
"""Each switching converter's coil against the converter's own current limit, read from the netlist.

    python3 tools/coil_limit.py            exits 1 when a coil saturates below what the chip lets through

In an overload or at a start into a short the chip runs its coil up to its limit's maximum. A coil that has saturated below that no longer
slows the current (ai-pcb-design: "A coil has to hold the converter's own current limit, not only the load's peak").
The limits: TPS62933F, high side 4.2 / 5 / 5.8 A (datasheets/txt/tps62933.txt, 8.5). The coil's: its maker's saturation current, at which 30 % of the inductance
is gone (gen/passives.json, "isat").
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "gen"))
import arrays                                                           # noqa: E402  (the four resistor arrays, one resistor at a time)
LIMIT = {"TPS62933F": 5.8}


def netlist(path):
    """{ref: (value, {pin: net})} from KiCad's netlist."""
    t = re.sub(r"\s+", " ", arrays.single(open(path, encoding="utf-8").read()))
    val = dict(re.findall(r'\(comp \(ref "([^"]+)"\) \(value "([^"]*)"\)', t))
    nets = {}
    for part in t.split("(net (code ")[1:]:
        name = re.search(r'\(name "([^"]*)"\)', part).group(1)
        for r, p in re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', part):
            nets.setdefault(r, {})[p] = name
    return {r: (v, nets.get(r, {})) for r, v in val.items()}


def main():
    parts = netlist(os.path.join(ROOT, "hardware", "checks", "netlist.net"))
    passives = json.load(open(os.path.join(ROOT, "gen", "passives.json"), encoding="utf-8"))
    bad = n = 0
    for u, (v, pins) in sorted(parts.items()):
        if v not in LIMIT:
            continue
        coils = [r for r, (_, p) in parts.items() if re.match(r"L\d", r) and {x for x in p.values() if x.split("/")[-1].startswith("SW_")} & set(pins.values())]
        if len(coils) != 1:
            print("coil_limit: FAILED: %s has %d coils on its switching pin" % (u, len(coils)))
            bad += 1
            continue
        r = coils[0]
        e = passives.get("L %s 4020" % parts[r][0], {})
        isat = e.get("isat", 0)
        ok = isat >= LIMIT[v]
        n += 1
        bad += not ok
        print("   %s: %s %s holds %.1f A, the chip's limit is %.1f A at the most: %s" % (u, r, e.get("mpn", "?"), isat, LIMIT[v], "ok" if ok else "TOO SMALL"))
    if n < 2:
        print("coil_limit: FAILED: %d converters found, 2 expected" % n)
        bad += 1
    print("coil_limit: %s" % ("FAILED" if bad else "ok"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
