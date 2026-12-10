#!/usr/bin/env python3
"""S5: what runs beside the quiet analog nodes: the synthesizers' charge pumps, loop filters and tuning pins, their
noise and bias filters, the VCXO's control and the analog loop's integrator (2026-12-08). A report, not a gate;
it writes hardware/checks/loop_pickup.json, which sim/loop_filter_pickup.py reads.

    python3 tools/loop_pickup.py [board.kicad_pcb]

Each sensitive net's tracks and pads sampled every 0.1 mm; every other net's track, pad or via (not GND) within 0.5 mm
edge to edge on the same layer, or across In4 and In5 (no plane between them), summed per pair with the closest gap.
A pad is taken as a track along its long axis as wide as its short side, the length of its long side; a via as a
point as wide as its land, on every layer. (Pads and vias since 2026-12-09: on build/capF5 HK_SCL ran 0.17 mm along
the pads of CP_TX's two filter resistors, and CP_TX had no track there for this check to see.)
"""
import math
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if __name__ == "__main__" and "--inside" not in sys.argv:
    sys.path.insert(0, HERE)
    import kienv
    sys.exit(subprocess.call(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:], cwd=ROOT))
import pcbnew
sys.path.insert(0, os.path.join(ROOT, 'gen'))
import board_info as BI
args = [a for a in sys.argv[1:] if not a.startswith('--')]
b = pcbnew.LoadBoard(args[0] if args else BI.PCB)
mm = pcbnew.ToMM
SENS = re.compile(r"^(CP_|TUNE_|LF_|NF_|VC_|INT_SUM|BF_)")
FACING = {"In4.Cu": ("In4.Cu", "In5.Cu"), "In5.Cu": ("In4.Cu", "In5.Cu")}
COPPER = [b.GetLayerName(L) for L in b.GetEnabledLayers().CuStack()]
segs = {}           # layer -> [(net, layer, a, b, width, length it stands for)]
sens = []
lens = {}           # each sensitive net's track length (its pads not counted)


def put(s):
    segs.setdefault(s[1], []).append(s)
    if SENS.match(s[0]):
        sens.append(s)


for t in b.GetTracks():
    if t.GetClass() == "PCB_VIA":
        p, w = (mm(t.GetPosition().x), mm(t.GetPosition().y)), mm(t.GetWidth(pcbnew.F_Cu))
        for L in COPPER:
            segs.setdefault(L, []).append((t.GetNetname(), L, p, p, w, 0.0))     # a neighbour only
        continue
    a, e = t.GetStart(), t.GetEnd()
    a, e = (mm(a.x), mm(a.y)), (mm(e.x), mm(e.y))
    put((t.GetNetname(), t.GetLayerName(), a, e, mm(t.GetWidth()), math.hypot(e[0] - a[0], e[1] - a[1])))
    if SENS.match(t.GetNetname()):
        lens[t.GetNetname()] = lens.get(t.GetNetname(), 0) + math.hypot(e[0] - a[0], e[1] - a[1])
for fp in b.GetFootprints():
    for p in fp.Pads():
        n = p.GetNetname()
        if not n:
            continue
        bb = p.GetBoundingBox()
        x0, y0, x1, y1 = mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())
        w, h = x1 - x0, y1 - y0
        if w >= h:
            a, e, wid, ln = (x0 + h / 2, (y0 + y1) / 2), (x1 - h / 2, (y0 + y1) / 2), h, w
        else:
            a, e, wid, ln = ((x0 + x1) / 2, y0 + w / 2), ((x0 + x1) / 2, y1 - w / 2), w, h
        for L in COPPER:
            if p.IsOnLayer(b.GetLayerID(L)):
                put((n, L, a, e, wid, ln))
def dseg(p, a, b_):
    dx, dy = b_[0] - a[0], b_[1] - a[1]; L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)
run = {}
for n, L, a, b_, w, ln in sens:
    k = max(1, int(ln / 0.1))
    for i in range(k):
        p = (a[0] + (b_[0] - a[0]) * (i + .5) / k, a[1] + (b_[1] - a[1]) * (i + .5) / k)
        best = {}
        for L2 in FACING.get(L, (L,)):
            for m, _, c, d, w2, _ in segs.get(L2, ()):
                if m == n or m == "GND":
                    continue
                g = dseg(p, c, d) - w / 2 - w2 / 2
                if g < 0.5 and (m not in best or g < best[m][0]):
                    best[m] = (g, L2)
        for m, (g, L2) in best.items():
            key = (n, m, L, L2)
            r = run.setdefault(key, [0.0, 9.0])
            r[0] += ln / k; r[1] = min(r[1], g)
print("sensitive nets' copper:", {k: round(v, 1) for k, v in sorted(lens.items())})
rows = []
for (n, m, L, L2), (l, g) in sorted(run.items(), key=lambda kv: -kv[1][0]):
    if l >= 0.3:
        print("  %-10s %-6s beside %-14s on %-6s %4.1f mm, closest %.2f mm" % (n, L, m, L2, l, g))
        rows.append(dict(net=n, layer=L, neighbour=m, neighbour_layer=L2, mm=round(l, 2), closest_mm=round(g, 3)))
# for sim/loop_filter_pickup.py, which takes the synthesizers' couplings from here (2026-12-09: it had carried the
# board of 2026-11-27's, by hand, through four routes from scratch)
import json
out = os.path.join(BI.CHECKS, "loop_pickup.json")
json.dump(dict(board=os.path.relpath(args[0] if args else BI.PCB, ROOT), within_mm=0.5, lengths=
               {k: round(v, 2) for k, v in sorted(lens.items())}, rows=rows), open(out, "w"), indent=1)
print("wrote %s" % os.path.relpath(out, ROOT))
