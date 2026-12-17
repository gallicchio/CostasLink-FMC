#!/usr/bin/env python3
"""Nearest non-ground copper neighbours of selected sensitive nets; no project writes."""
import collections
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "project"))
sys.path.insert(0, os.path.join(ROOT, "sim", "aslaid"))
import geom as G

TARGETS = ["ADC_OSC", "ADC_CLKP", "ADC_CLKN", "ADC_VREF", "ADC_VCM", "ADC_AP", "ADC_AN", "ADC_BP", "ADC_BN",
           "VCXO_VC", "VC_SW", "INT_SUM", "REF_CLK_P", "REF_CLK_N", "CLK0_LINE", "CLK1_LINE", "REF_TX", "REF_RX",
           "TCXO_OUT", "VCXO_OUT", "CP_TX", "CP_RX", "TUNE_TX", "TUNE_RX", "IN4_P", "IN4_N", "TXI1_P", "TXI1_N"]
LAYERS = ["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "In5.Cu", "In6.Cu", "B.Cu"]
FACING = {"In4.Cu": ("In4.Cu", "In5.Cu"), "In5.Cu": ("In4.Cu", "In5.Cu")}


def dseg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    ll = dx * dx + dy * dy
    t = 0.0 if ll == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / ll))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def put(grid, obj):
    net, layer, a, b, w, ln = obj
    x0, x1 = sorted((a[0], b[0])); y0, y1 = sorted((a[1], b[1]))
    for x in range(math.floor(x0 - 1), math.floor(x0 + 1) + 2):
        for y in range(math.floor(y0 - 1), math.floor(y0 + 1) + 2):
            grid[(layer, x, y)].append(obj)


def main():
    b = G.load(os.path.join(HERE, "board_snapshot.kicad_pcb"))
    grid = collections.defaultdict(list)
    targets = []
    for x0, y0, x1, y1, w, layer, net in b["seg"]:
        obj = (net, layer, (x0, y0), (x1, y1), w, math.hypot(x1 - x0, y1 - y0))
        put(grid, obj)
        if net in TARGETS:
            targets.append(obj)
    for p in b["pad"]:
        if not p["net"]:
            continue
        x, y, sx, sy = p["x"], p["y"], p["sx"], p["sy"]
        if sx >= sy:
            a, bb, w, ln = (x - (sx - sy) / 2, y), (x + (sx - sy) / 2, y), sy, sx
        else:
            a, bb, w, ln = (x, y - (sy - sx) / 2), (x, y + (sy - sx) / 2), sx, sy
        lays = LAYERS if p["drill"] or "*.Cu" in p["layers"] else [x for x in p["layers"] if x.endswith(".Cu")]
        for layer in lays:
            obj = (p["net"], layer, a, bb, w, ln)
            put(grid, obj)
            if p["net"] in TARGETS:
                targets.append(obj)
    for x, y, dia, drill, net, layers in b["via"]:
        for layer in LAYERS:
            put(grid, (net, layer, (x, y), (x, y), dia, 0.0))
    runs = {}
    for net, layer, a, bb, w, ln in targets:
        k = max(1, int(ln / 0.20))
        for i in range(k):
            p = (a[0] + (bb[0] - a[0]) * (i + 0.5) / k, a[1] + (bb[1] - a[1]) * (i + 0.5) / k)
            best = {}
            for lay2 in FACING.get(layer, (layer,)):
                cx, cy = math.floor(p[0]), math.floor(p[1])
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        for other, _, c, d, w2, _ in grid.get((lay2, cx + dx, cy + dy), ()):
                            if other == net or other == "GND":
                                continue
                            gap = dseg(p, c, d) - w / 2 - w2 / 2
                            if gap < 0.5 and (other not in best or gap < best[other][0]):
                                best[other] = (gap, lay2)
            for other, (gap, lay2) in best.items():
                key = (net, other, layer, lay2)
                row = runs.setdefault(key, [0.0, 9.0])
                row[0] += ln / k
                row[1] = min(row[1], gap)
    rows = [dict(net=n, neighbour=o, layer=l, neighbour_layer=l2, mm=round(v[0], 3), closest_mm=round(v[1], 4))
            for (n, o, l, l2), v in runs.items() if v[0] >= 0.15]
    rows.sort(key=lambda r: (TARGETS.index(r["net"]), -r["mm"]))
    with open(os.path.join(HERE, "neighbor_results.json"), "w") as f:
        json.dump(rows, f, indent=1)
    for n in TARGETS:
        rr = [r for r in rows if r["net"] == n]
        print(n)
        for r in rr[:6]:
            print("  %-14s %-12s %7.2f mm closest %.3f (%s)" % (r["neighbour"], r["neighbour_layer"], r["mm"], r["closest_mm"], r["layer"]))


if __name__ == "__main__":
    main()
