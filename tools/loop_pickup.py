#!/usr/bin/env python3
"""S5: what runs beside the quiet analog nodes: the synthesizers' charge pumps, loop filters and tuning pins, their
noise and bias filters, the VCXO's control and the analog loop's integrator (2026-12-08). A report, not a gate.

    python3 tools/loop_pickup.py [board.kicad_pcb]

Each sensitive net's tracks sampled every 0.1 mm; every other net's track (not GND) within 0.5 mm edge to edge on the
same layer, or across In4 and In5 (no plane between them), summed per pair with the closest gap.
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
segs = {}
sens = []
for t in b.GetTracks():
    if t.GetClass() != "PCB_TRACK":
        continue
    a, e = t.GetStart(), t.GetEnd()
    s = (t.GetNetname(), t.GetLayerName(), (mm(a.x), mm(a.y)), (mm(e.x), mm(e.y)), mm(t.GetWidth()))
    segs.setdefault(s[1], []).append(s)
    if SENS.match(s[0]):
        sens.append(s)
def dseg(p, a, b_):
    dx, dy = b_[0] - a[0], b_[1] - a[1]; L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)
run = {}
lens = {}
for n, L, a, b_, w in sens:
    ln = math.hypot(b_[0] - a[0], b_[1] - a[1]); lens[n] = lens.get(n, 0) + ln
    k = max(1, int(ln / 0.1))
    for i in range(k):
        p = (a[0] + (b_[0] - a[0]) * (i + .5) / k, a[1] + (b_[1] - a[1]) * (i + .5) / k)
        best = {}
        for L2 in FACING.get(L, (L,)):
            for m, _, c, d, w2 in segs.get(L2, ()):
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
for (n, m, L, L2), (l, g) in sorted(run.items(), key=lambda kv: -kv[1][0]):
    if l >= 0.3:
        print("  %-10s %-6s beside %-14s on %-6s %4.1f mm, closest %.2f mm" % (n, L, m, L2, l, g))
