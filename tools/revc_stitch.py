#!/usr/bin/env python3
"""Ground vias for the routed rev C board: a grid on the tongue, and one beside each via of an RF or fast net that has none near.

    python tools/revc_stitch.py GEO.json OUT.json       needs numpy and shapely; OUT is laid by tools/revc_eco.py lay

A via stands where it keeps, on every layer: 0.10 mm from other copper (0.25 from an RF net's and from a differential pair's, 0.14 from the station clock's, 1.05 from a loop filter's
node), 0.05 mm from every pad of its own net, 0.25 mm hole to hole, 0.2 mm from its ring to any hole; outside every area that forbids vias, 0.6 mm
inside the outline and 2 mm from a fiducial. A pour gives way. Near: 1.5 mm for an RF net's via, 2.5 mm for a fast one's (tools/pair_check.py).
"""
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, "gen")]
from shapely.geometry import LineString, Point, Polygon                 # noqa: E402
from shapely.strtree import STRtree                                     # noqa: E402
import floorplan as F                                                   # noqa: E402
import netclass as NC                                                   # noqa: E402

OX = OY = 25.0
PITCH, VR, HR = 2.0, 0.225, 0.125
model = json.load(open(os.path.join(ROOT, "build", "board_input.json")))
LEGS = {n for p in model["pairs"] for n in p[1:3]} | {"DEM_IHI", "DEM_ILO", "DEM_QHI", "DEM_QLO"}
RF = NC.RF_NETS | {"INJ_LINE", "INJ_ST", "INJ_C", "TR_C", "TR_T", "TR_R", "TR_ANT_JACK", "TR_TX_JACK", "TR_RX_JACK"}


def shape(i):
    p = i["p"]
    if i["t"] == "seg":
        return LineString([(p[0] - OX, p[1] - OY), (p[2] - OX, p[3] - OY)]).buffer(p[4] / 2)
    if i["t"] == "circ":
        return Point(p[0] - OX, p[1] - OY).buffer(p[2])
    return Polygon([(x - OX, y - OY) for x, y in p]).buffer(0)


def main(geo, out):
    g = json.load(open(geo))
    keep = []
    for i in g["items"]:
        if i.get("zone") or (i["n"] == "GND" and "ref" not in i):
            continue
        n = i["n"]
        c = 0.05 if n == "GND" else 1.05 if NC.is_loop_node(n) else 0.14 if re.match(r"(SI|STX|GBT|STF|STT|ECK|DIV|CLKQ|PPSQ|TON)_[PN]$", n) else 0.25 if n in RF or n in LEGS else 0.10
        keep.append(shape(i).buffer(c + VR))
    for x, y, r, n, what in g["holes"]:
        keep.append(Point(x - OX, y - OY).buffer(max(r + 0.25 + HR, 0 if n == "GND" else r + 0.2 + VR)))
    for r in g["rules"]:
        if r["novia"] or r["name"].startswith("antipad "):
            keep += [Polygon([(x - OX, y - OY) for x, y in p]).buffer(VR) for p in r["poly"]]
    keep += [Point(x, y).buffer(2.0) for x, y in list(F.FIDUCIALS) + list(F.FIDUCIALS_B)]
    tree = STRtree(keep)
    board = Polygon(F.OUTLINE).buffer(-0.6)
    made = []

    def free(x, y):
        q = Point(x, y)
        return board.contains(q) and not len(tree.query(q, predicate="intersects")) and all(math.dist(q.coords[0], m) >= 2 * HR + 0.25 for m in made)

    gnd = [(x - OX, y - OY) for x, y, r, n, what in g["holes"] if n == "GND"]
    far = []
    for i in g["items"]:                                                # beside the fast vias first
        if not i.get("via") or i["l"] != "F.Cu" or not (i["n"] in RF or i["n"] in LEGS or NC.is_fast(i["n"])):
            continue
        x, y = i["p"][0] - OX, i["p"][1] - OY
        near = 1.4 if i["n"] in RF and i["n"] not in NC.PULSE_NETS else 2.4
        if min(math.dist((x, y), q) for q in gnd + made) <= near:
            continue
        spots = sorted((math.hypot(a, b) * 0.05, x + a * 0.05, y + b * 0.05) for a in range(-50, 51) for b in range(-50, 51) if math.hypot(a, b) * 0.05 <= near)
        s = next((s for s in spots if free(s[1], s[2])), None)
        if s:
            made.append((round(s[1], 3), round(s[2], 3)))
        else:
            far.append("%s (%.1f, %.1f)" % (i["n"], x, y))
    beside = len(made)
    y = F.TONGUE_Y[0] + 1.0
    while y < F.TONGUE_Y[1]:                                            # the tongue's grid; a place that is taken moves up to 0.6 mm
        x = F.L - 2.0
        while x < F.TONGUE_X:
            if min(math.dist((x, y), q) for q in gnd + made) > 1.2:
                s = next(((x + a, y + b) for a, b in sorted(((i * .2, j * .2) for i in range(-3, 4) for j in range(-3, 4)), key=lambda t: math.hypot(*t)) if free(x + a, y + b)), None)
                if s:
                    made.append((round(s[0], 3), round(s[1], 3)))
            x += PITCH
        y += PITCH
    json.dump({"tracks": [], "vias": [{"net": "GND", "at": list(m)} for m in made]}, open(out, "w"))
    print("stitch: %d ground vias beside fast ones, %d on the tongue's grid; fast vias without a place: %s" % (beside, len(made) - beside, ", ".join(far) or "none"))


if __name__ == "__main__":
    main(*sys.argv[1:3])
