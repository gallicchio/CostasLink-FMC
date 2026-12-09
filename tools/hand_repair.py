#!/usr/bin/env python3
"""Hand repairs to the routed board of 2026-12-09 (build/fanF1, the fan header's route, Prompt 63), applied to the
router's output before tools/final_checks.py:

    python3 tools/hand_repair.py build/fanF1/CostasLink-FMC.kicad_pcb      in place; prints each change

The router left one net in pieces and two clearances short; each is a local edit, checked by DRC afterwards:

1. U790_TADJ (the TX detector's temperature trim, U790.6 to R791.1). Pad 6 lies between pad 7 (3V3_A) and pad 5
   (TXDET_V), and every place for a via east of it is taken: TX_TAP's 50 ohm run on In5 and a 3V3_A supply track on
   In4 pass 0.6 mm apart there. TXDET_V's pad 5 is instead joined to pad 4 (the same net) round the south of the
   paddle on the top, which frees its track between C793's pads and its via (104.7, 25.4); U790_TADJ takes both,
   runs north on In5 between the vias to a new via at (104.4, 21.05), beyond TXDET_IN, and on the top to R791.1.
   TXDET_V's In2 run back to the west, now joining nothing, is taken up, and so is the ground via at (102.0, 26.5)
   with its track to the paddle, which stood in the new run's way (the paddle keeps its own two vias).
2. TX_TAP_B's via at (105.3, 25.1) was 0.117 mm from C792's pad on the back (the RF vias' rule is 0.15 mm): moved
   0.05 mm south with its two tracks.
3. U1121's paddle via at (65.15, 31.0) was 0.155 mm from TRIG3_JACK's line on In2 (the RF class keeps 0.2 mm): moved
   to (65.25, 31.05), still in the paddle and in C1122's ground pad on the back.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

if "--inside" not in sys.argv:
    import subprocess
    import kienv
    sys.exit(subprocess.call(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:]))

import pcbnew  # noqa: E402

path = [a for a in sys.argv[1:] if a != "--inside"][0]
b = pcbnew.LoadBoard(path)
mm, FM = pcbnew.ToMM, pcbnew.FromMM
EPS = 2e-3


def P(x, y):
    return pcbnew.VECTOR2I(FM(x), FM(y))


def near(v, x, y):
    return abs(mm(v.x) - x) < EPS and abs(mm(v.y) - y) < EPS


def track(net, layer, a, e):
    """The one track of this net on this layer from a to e (either way round)."""
    L = b.GetLayerID(layer)
    hits = [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK" and t.GetNetname() == net and t.GetLayer() == L
            and ((near(t.GetStart(), *a) and near(t.GetEnd(), *e)) or (near(t.GetStart(), *e) and near(t.GetEnd(), *a)))]
    assert len(hits) == 1, (net, layer, a, e, len(hits))
    return hits[0]


def via(net, x, y):
    hits = [t for t in b.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == net and near(t.GetPosition(), x, y)]
    assert len(hits) == 1, (net, x, y, len(hits))
    return hits[0]


def add(net, layer, pts, w=0.10):
    n = b.FindNet(net)
    for a, e in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(P(*a))
        t.SetEnd(P(*e))
        t.SetWidth(FM(w))
        t.SetLayer(b.GetLayerID(layer))
        t.SetNet(n)
        b.Add(t)
    print("   added %s on %s: %s" % (net, layer, " ".join("(%.2f, %.2f)" % p for p in pts)))


GONE = []


def drop(item, what):
    """Taken off the board at the end: removing items while the board's tracks are still being searched breaks
    KiCad's iterator."""
    GONE.append(item)
    print("   removed %s" % what)


# 1. U790_TADJ
print("1. U790_TADJ")
for a, e in (((102.7, 25.8), (102.8, 25.7)), ((102.8, 25.7), (103.1, 25.7)), ((103.1, 25.7), (103.5, 25.3))):
    drop(track("TXDET_V", "F.Cu", a, e), "TXDET_V F.Cu %s-%s" % (a, e))
for a, e in (((104.7, 25.4), (101.1, 25.4)), ((101.1, 25.4), (100.7, 25.8)), ((100.7, 25.8), (99.6, 25.8)),
             ((99.6, 25.8), (99.404, 25.85))):
    drop(track("TXDET_V", "In2.Cu", a, e), "TXDET_V In2.Cu %s-%s" % (a, e))
tadj = b.FindNet("U790_TADJ")
for a, e in (((103.5, 25.3), (104.6, 25.3)), ((104.6, 25.3), (104.7, 25.4))):
    track("TXDET_V", "F.Cu", a, e).SetNet(tadj)
via("TXDET_V", 104.7, 25.4).SetNet(tadj)
print("   TXDET_V's track (103.5, 25.3) to its via (104.7, 25.4) given to U790_TADJ")
drop(track("GND", "F.Cu", (101.5, 25.1), (101.7, 26.2)), "GND F.Cu paddle to (101.7, 26.2)")
drop(track("GND", "F.Cu", (101.7, 26.2), (102.0, 26.5)), "GND F.Cu (101.7, 26.2) to its via")
v = via("GND", 102.0, 26.5)
v.SetPosition(P(104.4, 21.05))
v.SetNet(tadj)
print("   GND via (102.0, 26.5) moved to (104.4, 21.05) as U790_TADJ's")
# pad 5 round the paddle's south side to pad 4
add("TXDET_V", "F.Cu", [(102.05, 25.85), (102.05, 26.35), (101.95, 26.45), (100.65, 26.45), (100.5, 26.3), (100.5, 25.85)])
add("U790_TADJ", "F.Cu", [(102.6, 25.3), (103.5, 25.3)])
add("U790_TADJ", "In5.Cu", [(104.7, 25.4), (104.1, 24.85), (104.1, 22.95), (104.4, 22.35), (104.4, 21.05)])
add("U790_TADJ", "F.Cu", [(104.4, 21.05), (104.25, 21.15), (103.4, 21.15)])

# 2. TX_TAP_B's via
print("2. TX_TAP_B")
v = via("TX_TAP_B", 105.3, 25.1)
t1 = track("TX_TAP_B", "F.Cu", (105.3, 25.1), (105.3, 27.0))
t2 = track("TX_TAP_B", "In5.Cu", (105.3, 23.1), (105.3, 25.1))
v.SetPosition(P(105.3, 25.15))
for t in (t1, t2):
    if near(t.GetStart(), 105.3, 25.1):
        t.SetStart(P(105.3, 25.15))
    else:
        t.SetEnd(P(105.3, 25.15))
print("   via (105.3, 25.1) and its tracks' ends to (105.3, 25.15)")

# 3. U1121's paddle via
print("3. U1121 paddle via")
via("GND", 65.15, 31.0).SetPosition(P(65.25, 31.05))
print("   GND via (65.15, 31.0) to (65.25, 31.05)")

for item in GONE:
    b.Delete(item)      # Delete, not Remove: a removed item's wrapper, once collected, corrupts the board (post_fixups.py)
pcbnew.SaveBoard(path, b)
print("saved %s" % path)
