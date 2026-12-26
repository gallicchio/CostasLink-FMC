#!/usr/bin/env python3
"""The ground's own check of the built board, on the filled copper: what KiCad's rule check does not ask.

    ~/.local/micromamba/envs/em/bin/python tools/ground_check.py [board]      exits 1 on a fault

1. No ground copper stands alone: every filled piece has a via, a plated hole, a pad or a track on it.
2. A piece over AREA on one via only is counted and the largest printed (a figure, not a fault).
3. Every part that shunts a 5 to 6 GHz net to ground has a ground via at its own pad, within REACH of the pad's middle.
4. Beside every 50 ohm line of the radio ground stands at the solved gap on both sides; no stretch longer than BARE without it.
5. At both antenna jacks the strip of In1 at the board's edge is there and as wide as it was solved (gen/launch_geom.py STRIP_TO), the
   other inner planes open: a strip under the zone's least width is left out of the fill without a word.
6. That ground hangs on vias of its own: from any place beside a line, on each side, one within OWN along the copper that stands there. A
   via across the line does not count: such a strip rang at 4.1 GHz with 19 mm between its vias (BenchRF's sim/field/NOTES.md).
From BenchRF's tool of the same name (2026-12-23), brought here 2026-12-24.
"""
import collections
import json
import math
import os
import sys

from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, "gen"), os.path.join(ROOT, "sim", "em_lib"), HERE]
import board_geom                                                       # noqa: E402
import board_info as BI                                                 # noqa: E402
import launch_geom as LG                                                # noqa: E402
import netclass as NC                                                   # noqa: E402

FILLS = ("F.Cu", "In2.Cu", "In4.Cu", "In5.Cu", "B.Cu")  # the layers whose ground is a filling, not a plane
LINE_W, LINE_GAP = NC.RF_W, NC.RF_GAP
RADIO = NC.RF_NETS - NC.PULSE_NETS                      # what carries 5 to 6 GHz
AREA = 1.0                                              # mm2
REACH = 0.90                                            # mm from the ground pad's middle to a via's: 0.5 nH at most
BARE = 3.0                                              # mm: a sixteenth of a wave at 6 GHz is 1.8, an eighth 3.5
ALLOWED = {"ST_LINE": 3.5}                              # the self-test's line at (160.4, 52.0): 3.3 mm on one side, and its level is -30 dB
OWN = 4.0                                               # mm: 8 between two vias are half a wave at 9.7 GHz


def pieces(B):
    """[(layer, polygon, vias and plated holes on it, whether an SMD pad or a track is)] of the ground's fills off the planes."""
    holes = [Point(v[0], v[1]) for v in B.items["vias"] if v[4] == "GND"] + [Point(p[7]) for p in B.items["pads"] if p[2] == "GND" and p[5]]
    ht = STRtree(holes)
    out = []
    for layer in FILLS:
        # a plated pad counts by its copper: the spokes of its thermal relief end at the pad's rim, far from the hole's middle
        flat = [p[4] for p in B.items["pads"] if p[2] == "GND" and (p[5] or layer in p[3])] + \
               [LineString([(t[2], t[3]), (t[4], t[5])]).buffer(t[6] / 2) for t in B.items["tracks"] if t[0] == layer and t[1] == "GND"]
        ft = STRtree(flat)
        for l, n, g in B.items["fills"]:
            if l == layer and n == "GND":
                for q in getattr(g, "geoms", [g]):
                    near = q.buffer(0.24)
                    out.append((layer, q, [holes[i] for i in ht.query(near) if near.contains(holes[i])], any(q.intersects(flat[i]) for i in ft.query(q))))
    return out


def shunts():
    """Every fitted two-pin part from a net of the radio to ground."""
    parts = json.load(open(os.path.join(ROOT, "build", "board_input.json")))["parts"]
    for ref, p in sorted(parts.items()):
        nets = [n for n in p["pins"].values() if n]
        if p["npins"] == 2 and not p["dnp"] and "GND" in nets and set(nets) & RADIO:
            yield ref


def beside(B):
    """{net: [(longest stretch, whole length) without ground at the gap, one side at a time]} for the 50 ohm lines."""
    gnd = {l: unary_union([g for (L, n, g) in B.items["fills"] if L == l and n == "GND"]
                          + [p[4] for p in B.items["pads"] if p[2] == "GND" and l in p[3]]) for l in ("F.Cu", "B.Cu")}
    ends = [Point(v[0], v[1]).buffer(0.9) for v in B.items["vias"] if v[4] in RADIO]
    pads = [p[4].buffer(0.5) for p in B.items["pads"] if p[2] != "GND" and any(x in p[3] for x in ("F.Cu", "B.Cu"))]
    mouth = [box(x - LG.VOID_LEN - 1.0, y - LG.VOID_W / 2, x + 1, y + LG.VOID_W / 2) for x, y in jacks(B).values()]
    free = unary_union(ends + pads + mouth)             # a line's ends: solved with their via, pad or launch
    out = collections.defaultdict(list)
    for (lay, net, xa, ya, xb, yb, w) in B.items["tracks"]:
        if abs(w - LINE_W) > 1e-3 or net not in RADIO or lay not in gnd:
            continue
        L = math.hypot(xb - xa, yb - ya)
        ux, uy = ((xb - xa) / L, (yb - ya) / L) if L else (0, 0)
        for s in (-1, 1):
            d = s * (w / 2 + LINE_GAP + 0.06)
            q = LineString([(xa - d * uy, ya + d * ux), (xb - d * uy, yb + d * ux)])
            bare = q.difference(gnd[lay]).difference(free)
            ls = [g.length for g in getattr(bare, "geoms", [bare])]
            if ls and max(ls) > 0:
                out[net].append((max(ls), sum(ls), lay, [round(v, 1) for v in max(getattr(bare, "geoms", [bare]), key=lambda g: g.length).centroid.coords[0]]))
    return out


def jacks(B):
    """{ref: (x of the board's edge, y of the axis)} of the five end launches; their footprint's origin is on the edge."""
    out = {}
    for p in B.items["pads"]:
        if p[0] in ("J1300", "J1350", "J1615", "J1616", "J1617") and p[1] == "1":
            x0, y0, x1, y1 = p[4].bounds
            out[p[0]] = (x1, (y0 + y1) / 2)
    return out


def strips(B):
    """What is not as solved at the antenna jacks, read off the filled planes on the pad's axis and on both sides of it."""
    planes = {l: unary_union([g for (L, n, g) in B.items["fills"] if L == l and n == "GND"]) for l in LG.VOID_LAYERS}
    for name, (x, y) in sorted(jacks(B).items()):
        for l in LG.VOID_LAYERS:
            for dy in (-1.2, 0.0, 1.2):
                g = LineString([(x, y + dy), (x - LG.VOID_LEN + 0.1, y + dy)]).intersection(planes[l])
                got = sorted(round(abs(v - x), 2) for v in (g.bounds[0], g.bounds[2])) if not g.is_empty else None
                want = [LG.EDGE_CLEAR, LG.STRIP_TO[l]] if l in LG.STRIP_TO else None
                if (got is None) != (want is None) or got and max(abs(a - b) for a, b in zip(got, want)) > 0.015:
                    yield "%s: %s has ground from %s mm at the edge, %s wanted" % (name, l, got, want)


def own_vias(B, far=6.5):
    """[(mm to the nearest ground via on the ground's own copper, at most `far`, net, layer, place)]: the worst place on each side of each RF line."""
    vias = [Point(v[0], v[1]) for v in B.items["vias"] if v[4] == "GND"] + [Point(p[7]) for p in B.items["pads"] if p[2] == "GND" and p[5]]
    vt, worst = STRtree(vias), {}
    for lay in ("F.Cu", "B.Cu"):
        # a tongue under AREA between two pads is too short to ring
        ps = [q for (L, n, g) in B.items["fills"] if L == lay and n == "GND" for q in getattr(g, "geoms", [g]) if q.area > AREA]
        pt = STRtree(ps)
        for (l, net, xa, ya, xb, yb, w) in B.items["tracks"]:
            L = math.hypot(xb - xa, yb - ya)
            if l != lay or net not in RADIO or abs(w - LINE_W) > 1e-3 or L < 0.3:
                continue
            ux, uy = (xb - xa) / L, (yb - ya) / L
            for s in (-1, 1):
                d = s * (w / 2 + LINE_GAP + 0.08)
                for k in range(int(L) + 1):
                    a = min(L, 0.5 + k)
                    p = Point(xa + ux * a - d * uy, ya + uy * a + d * ux)
                    on = next((ps[i] for i in pt.query(p) if ps[i].contains(p)), None)
                    if on is None:
                        continue
                    here = on.intersection(p.buffer(far, 8))
                    here = next((g for g in getattr(here, "geoms", [here]) if g.contains(p)), here)
                    m = min([vias[i].distance(p) for i in vt.query(p.buffer(far)) if here.distance(vias[i]) < 0.24] + [far])
                    if m > worst.get((net, lay, s), (0,))[0]:
                        worst[(net, lay, s)] = (m, net, lay, [round(p.x, 1), round(p.y, 1)])
    return sorted(worst.values(), reverse=True)


def main(argv):
    B = board_geom.Board(argv[0] if argv else BI.PCB)
    bad = []
    ps = pieces(B)
    alone = [(l, round(q.area, 3), [round(v, 2) for v in q.centroid.coords[0]]) for l, q, h, s in ps if not h and not s]
    bad += ["ground copper joined to nothing: %s, %.3f mm2 at %s" % a for a in alone]
    one = [(l, round(q.area, 1), [round(v, 1) for v in h[0].coords[0]]) for l, q, h, s in ps if len(h) == 1 and q.area > AREA]
    print("ground: %d pieces off the planes; %d joined to nothing; %d over %.0f mm2 on one via" % (len(ps), len(alone), len(one), AREA))
    for o in sorted(one, key=lambda t: -t[1])[:6]:
        print("   one via: %s, %.1f mm2, via at %s" % o)
    vias = [(v[0], v[1]) for v in B.items["vias"] if v[4] == "GND"] + [p[7] for p in B.items["pads"] if p[2] == "GND" and p[5]]
    far = []
    for ref in shunts():
        g = next((p for p in B.items["pads"] if p[0] == ref and p[2] == "GND"), None)
        if g is None:
            bad.append("%s: no ground pad on the board" % ref)
            continue
        d = min(math.dist(g[7], v) for v in vias)
        far.append((d, ref))
        if d > REACH:
            bad.append("%s: its ground via is %.2f mm from its pad" % (ref, d))
    print("shunts: %d parts from the radio's nets to ground, the farthest from its via %s" % (len(far), ", ".join("%s %.2f mm" % (r, d) for d, r in sorted(far, reverse=True)[:4])))
    side = beside(B)
    worst = sorted(((m, net, lay, at) for net, v in side.items() for m, t, lay, at in v), reverse=True)
    print("beside the lines: the longest stretches with no ground at the gap on one side: %s"
          % ("; ".join("%s %.1f mm %s at %s" % (net, m, lay, at) for m, net, lay, at in worst[:6]) or "none"))
    bad += ["%s: %.1f mm with no ground beside it, %s, at %s" % (net, m, lay, at) for m, net, lay, at in worst if m > ALLOWED.get(net, BARE)]
    own = own_vias(B)
    print("the ground beside the lines is farthest from a via of its own: %s" % "; ".join("%s %.1f mm %s at %s" % (n, m, l, at) for m, n, l, at in own[:5]))
    bad += ["%s: the ground beside it has no via of its own within %.1f mm, %s, at %s" % (n, m, l, at) for m, n, l, at in own if m > OWN]
    odd = list(strips(B))
    print("launches: %d faults at the mouths of %d jacks" % (len(odd), len(jacks(B))))
    bad += odd
    for b in bad:
        print("  FAULT " + b)
    print("ground check: %d faults" % len(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
