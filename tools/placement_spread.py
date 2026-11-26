#!/usr/bin/env python3
"""How far each two-pin part sits from the nearest other part on any of its signal nets (supplies and ground left
out): a placement that strands its passives makes long nets the router cannot fit.

    python3 tools/placement_spread.py [build/<dir>/placement.json]

Prints the parts by 5 mm bins, the 20 furthest, and how many sit on the back.
"""
import collections
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "build", "placement.json")
    pl = json.load(open(path))
    d = json.load(open(os.path.join(ROOT, "build", "board_input.json")))
    parts, sup = d["parts"], set(d["supplies"])
    bynet = collections.defaultdict(list)
    for r, p in parts.items():
        for n in p["pins"].values():
            if n:
                bynet[n].append(r)
    far = []
    for r, p in parts.items():
        if p["npins"] != 2 or r not in pl:
            continue
        best = None
        for n in p["pins"].values():
            if not n or n == "GND" or n in sup:
                continue
            for q in bynet[n]:
                if q != r and q in pl:
                    dd = math.hypot(pl[q]["x"] - pl[r]["x"], pl[q]["y"] - pl[r]["y"])
                    if best is None or dd < best[0]:
                        best = (dd, q, n)
        if best:
            far.append((best[0], r) + best[1:])
    far.sort(reverse=True)
    bins = collections.Counter(min(int(x[0] // 5) * 5, 30) for x in far)
    back = sum(1 for r, v in pl.items() if v["side"] == "B" and parts.get(r, {}).get("npins") == 2)
    print("two-pin parts by distance to their nearest same-net part (mm bin: count): %s" %
          ", ".join("%d+: %d" % kv for kv in sorted(bins.items())))
    print("over 5 mm: %d of %d; on the back: %d" % (sum(1 for x in far if x[0] > 5), len(far), back))
    print("furthest: " + ", ".join("%s %.1f (%s, %s)" % (r, dd, q, n) for dd, r, q, n in far[:20]))


if __name__ == "__main__":
    main()
