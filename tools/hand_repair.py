#!/usr/bin/env python3
"""Hand repairs to the routed board of 2026-12-09 (build/capF3: the bucks' input capacitors at their pins, Prompt 69;
the mounting holes' keep-out and the identity EEPROM by the FMC connector, Prompt 70), applied to the router's output
before tools/final_checks.py:

    python3 tools/hand_repair.py build/capF3/CostasLink-FMC.kicad_pcb      in place; prints each change

The router left one net in pieces and one clearance short, both round U790 as on the routes before it (build/fanF1,
Prompt 63, and build/capF1: the parts there did not move); each is a local edit, checked by DRC afterwards. (fanF1's
third repair, U1121's paddle via, has no counterpart on these boards: see git history.)

1. U790_TADJ (the TX detector's temperature trim, U790.6 to R791.1). Pad 6 lies between pad 7 (3V3_A) and pad 5
   (TXDET_V), and every place for a via east of it is taken: TX_TAP's 50 ohm run on In5 and a 3V3_A supply track on
   In4 pass 0.6 mm apart there. TXDET_V's pad 5 is instead joined to pad 4 (the same net) round the south of the
   paddle on the top, which frees its track between C793's pads and its via (104.7, 25.4); U790_TADJ takes both,
   runs north on In4 between the vias to a new via at (104.33, 21.13), beyond TXDET_IN, and on the top to R791.1.
   (On fanF1 and capF1 the run was on In5, to a via at (104.4, 21.05); on capF3 ST_V2's via and track stand on that
   path, and a 3V3_A track on In5 passes 0.35 mm from that via: In4, the supplies' layer, is clear there before
   tools/rail_pours.py, whose pours keep off the track. The new via keeps 0.22 mm from TXDET_IN on the top, the RF
   class's 0.2, and 0.10 mm from the 3V3_A tracks on the back and on In5.) TXDET_V's In2 run back to the west, now
   joining nothing, is taken up, and so is the ground via at (102.0, 26.5) with its track to the paddle, which stood
   in the new run's way (the paddle keeps its own two vias); that via becomes the new one.
2. TX_TAP_B's via at (105.3, 25.1) was 0.117 mm from C792's pad on the back (the RF vias' rule is 0.15 mm): moved
   0.05 mm south with its two tracks.
3. 3V3_A from its regulator U280 to U820 and U840 (capF3 only: on fanF1 it took a shorter way). The router laid it as
   about 50 mm of 0.2 mm track on In5 and In2, where no pour widens it, and tools/rail_drop.py read 269 mOhm to
   U820.3 against its 250 (13 mV at the rail's current). Each segment of that run is widened to 0.3 mm, or 0.25 where
   0.3 would come nearer another net than 0.1 mm (0.2 for an RF net) or a via's hole than 0.2 mm (KiCad's own shapes,
   each segment tried alone; DRC afterwards). The list is that search's output.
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
v.SetPosition(P(104.33, 21.13))
v.SetNet(tadj)
print("   GND via (102.0, 26.5) moved to (104.33, 21.13) as U790_TADJ's")
# pad 5 round the paddle's south side to pad 4
add("TXDET_V", "F.Cu", [(102.05, 25.85), (102.05, 26.35), (101.95, 26.45), (100.65, 26.45), (100.5, 26.3), (100.5, 25.85)])
add("U790_TADJ", "F.Cu", [(102.6, 25.3), (103.5, 25.3)])
# west of the 3V3_A via (104.69, 24.82), between the 3V3_A via (103.5, 24.85) and ST_V2's (104.4, 24.2), then between
# the ground vias (103.8, 22.68) and (104.55, 23.1): 0.39 mm or more from each centre (the hole clearance's 0.375 where
# a via has no land on In4)
add("U790_TADJ", "In4.Cu", [(104.7, 25.4), (104.0, 24.95), (103.98, 23.6), (104.2, 22.9), (104.33, 21.13)])
add("U790_TADJ", "F.Cu", [(104.33, 21.13), (103.4, 21.15)])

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

# 3. 3V3_A's run to U820 and U840 widened
print("3. 3V3_A to U820, U840")
WIDEN_3V3A = [
    ("In2.Cu", (94, 65), (100.5, 65), 0.25), ("In2.Cu", (88.4, 40.7), (87.9, 41.2), 0.30),
    ("In2.Cu", (87.9, 41.2), (87.9, 43.9), 0.30), ("In2.Cu", (88.4, 39.9), (88.427, 39.711), 0.30),
    ("In2.Cu", (101.4, 64.2), (101.6, 64.4), 0.30), ("In2.Cu", (90, 37.5), (90.4, 37.1), 0.30),
    ("In2.Cu", (101.4, 64.2), (101.385, 64), 0.30), ("In2.Cu", (88.4, 39.9), (88.4, 40.7), 0.30),
    ("In2.Cu", (89, 39.4), (90, 38.4), 0.30), ("In2.Cu", (101.6, 64.4), (101.759, 64.402), 0.30),
    ("In2.Cu", (94.8, 32.9), (93.9, 32.9), 0.30), ("In2.Cu", (87.9, 43.9), (87.975, 44.025), 0.30),
    ("In2.Cu", (101.3, 64.2), (101.385, 64), 0.30), ("In2.Cu", (92.9, 63.9), (94, 65), 0.30),
    ("In2.Cu", (93.9, 32.9), (93.7, 32.975), 0.30), ("In2.Cu", (89, 39.4), (88.975, 39.6), 0.30),
    ("In2.Cu", (100.5, 65), (101.3, 64.2), 0.30), ("In2.Cu", (81.6, 63.9), (92.9, 63.9), 0.30),
    ("In5.Cu", (93.7, 33.1), (93.7, 32.975), 0.30), ("In5.Cu", (87.5, 48.6), (87.5, 44.4), 0.30),
    ("In5.Cu", (87.4, 63.9), (87.4, 57.6), 0.30), ("In5.Cu", (90.4, 37.1), (90.4, 36.4), 0.30),
    ("In5.Cu", (93.6, 32.8), (93.7, 32.975), 0.30), ("In5.Cu", (88.6, 49.7), (87.5, 48.6), 0.30),
    ("In5.Cu", (87.5, 44.4), (87.8, 44.1), 0.30), ("In5.Cu", (101.6, 65.6), (101.6, 64.5), 0.30),
    ("In5.Cu", (101.6, 64.5), (101.759, 64.402), 0.30), ("In5.Cu", (101.6, 65.6), (101.761, 65.739), 0.30),
    ("In5.Cu", (90.4, 36.4), (93.7, 33.1), 0.30), ("In5.Cu", (87.8, 44.1), (87.975, 44.025), 0.30),
    ("In5.Cu", (88.6, 56.4), (88.6, 49.7), 0.25), ("In5.Cu", (87.4, 57.6), (88.6, 56.4), 0.30),
]
for layer, a, e, w in WIDEN_3V3A:
    track("3V3_A", layer, a, e).SetWidth(FM(w))
print("   %d segments on In2 and In5 widened to 0.25 or 0.3 mm" % len(WIDEN_3V3A))

for item in GONE:
    b.Delete(item)      # Delete, not Remove: a removed item's wrapper, once collected, corrupts the board (post_fixups.py)
pcbnew.SaveBoard(path, b)
print("saved %s" % path)
