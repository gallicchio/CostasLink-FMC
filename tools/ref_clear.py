#!/usr/bin/env python3
"""The reference clocks' copper against the transmit baseband's (rev A's REVB row 5: +-25 MHz sidebands on the
carrier, traced to a reference trace 0.14 mm from a drive-ladder net; rev B's first routed board had REF_TX 4.6 mm
beside TXQ_JP at 0.25 mm on In5, found by hand on 2026-12-02).

    python3 tools/ref_clear.py [board.kicad_pcb]        default the project's board

Every track of a reference net (gen/netclass.py REF_NETS) sampled every 0.1 mm; at each sample, the nearest track of
a baseband net (TXBB_PATTERNS) on the same layer, or across In4 and In5, which have no plane between them. Fails
(exit 1) where the two come within REF_FROM_TXBB, copper edge to copper edge, for 0.3 mm or more of reference copper.
"""
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))

if __name__ == "__main__" and "--inside" not in sys.argv:
    import kienv
    sys.exit(subprocess.call(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:], cwd=ROOT))

import pcbnew                                                           # noqa: E402
import board_info as BI                                                 # noqa: E402
from netclass import REF_NETS, REF_FROM_TXBB, is_txbb                   # noqa: E402

STEP = 0.1
MIN_RUN = 0.3                       # mm of reference copper inside the distance before it fails
FACING = {"In4.Cu": ("In4.Cu", "In5.Cu"), "In5.Cu": ("In4.Cu", "In5.Cu")}


def dseg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = dx * dx + dy * dy
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    board = pcbnew.LoadBoard(args[0] if args else BI.PCB)
    mm = pcbnew.ToMM
    refs, bbs = [], {}
    for t in board.GetTracks():
        if t.GetClass() != "PCB_TRACK":
            continue
        n, L = t.GetNetname(), t.GetLayerName()
        a, e = t.GetStart(), t.GetEnd()
        seg = (n, L, (mm(a.x), mm(a.y)), (mm(e.x), mm(e.y)), mm(t.GetWidth()))
        if n in REF_NETS:
            refs.append(seg)
        elif is_txbb(n):
            bbs.setdefault(L, []).append(seg)
    run, worst = {}, {}
    for n, L, a, b, w in refs:
        k = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / STEP))
        for i in range(k):
            p = (a[0] + (b[0] - a[0]) * (i + 0.5) / k, a[1] + (b[1] - a[1]) * (i + 0.5) / k)
            near = None
            for L2 in FACING.get(L, (L,)):
                for m, _, c, d, w2 in bbs.get(L2, ()):
                    g = dseg(p, c, d) - w / 2 - w2 / 2
                    if g < REF_FROM_TXBB and (near is None or g < near[0]):
                        near = (g, m, L2)
            if near:
                key = (n, near[1], L, near[2])
                run[key] = run.get(key, 0.0) + math.hypot(b[0] - a[0], b[1] - a[1]) / k
                worst[key] = min(worst.get(key, 9.0), near[0])
    bad = {k: v for k, v in run.items() if v >= MIN_RUN}
    for k, v in sorted(run.items(), key=lambda kv: -kv[1]):
        print("%s %-10s on %-6s %.1f mm within %.2f mm of %s on %s (closest %.2f mm)"
              % ("FAIL" if k in bad else "    ", k[0], k[2], v, REF_FROM_TXBB, k[1], k[3], worst[k]))
    print("ref_clear: %d reference nets' copper, %d stretches within %.2f mm of the transmit baseband, %d over %.1f mm"
          % (len({r[0] for r in refs}), len(run), REF_FROM_TXBB, len(bad), MIN_RUN))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
