#!/usr/bin/env python3
"""The ground under every 50 ohm line on an outer layer (2026-12-08): In1 under the top's lines, In6 under the back's.

    python3 tools/ref_plane.py [board.kicad_pcb]        default the project's board (zones as filled in the file)

Each RF net's track (gen/netclass.py RF_NETS) on F.Cu or B.Cu sampled every 0.1 mm: is the next layer's ground fill
under its centre, and 0.2 mm beyond each edge? A sample at a pad of the board is skipped (the planes are cut under
the RF parts' pads on purpose, against their capacitance; the as-laid model has those cuts). Fails (exit 1) where a
receive or transmit chain's line (sim/aslaid/cascade.py's nets but the monitor and self-test taps) has no ground
under its centre anywhere off a pad; the other RF nets' gaps are printed (a jack's leg, a tap's run past one).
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
import netclass as NCL                                                  # noqa: E402

STEP, BESIDE, AT_PAD = 0.1, 0.2, 0.35
CHAIN = {"RX_ANT", "RX_IN", "RX_L_OUT", "RX_A1", "RX_A2", "RX_G_IN", "RX_G_OUT", "RX_G_PAD", "RX_DEM", "BAL_1", "BAL_2", "DEM_RFP",
         "DEM_RFN", "TX_MOD", "TX_A1", "TX_A2", "TX_D_IN", "TX_D_OUT", "TX_P_IN", "TX_P_OUT", "TX_OUT", "TX_ANT"}
UNDER = {"F.Cu": "In1.Cu", "B.Cu": "In6.Cu"}


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    b = pcbnew.LoadBoard(args[0] if args else BI.PCB)
    mm, MM = pcbnew.ToMM, pcbnew.FromMM
    planes, pads = {}, {}
    for top, below in UNDER.items():
        ps = pcbnew.SHAPE_POLY_SET()
        L = b.GetLayerID(below)
        for z in b.Zones():
            if z.IsOnLayer(L) and z.GetNetname() == "GND" and z.HasFilledPolysForLayer(L):
                ps.BooleanAdd(z.GetFilledPolysList(L))
        ps.BuildBBoxCaches()
        planes[top] = ps
        pads[top] = [p for fp in b.GetFootprints() for p in fp.Pads() if p.IsOnLayer(b.GetLayerID(top))]

    def on_pad(L, x, y):
        v = pcbnew.VECTOR2I(MM(x), MM(y))
        return any(p.HitTest(v, MM(AT_PAD)) for p in pads[L])

    under, beside, total = {}, {}, {}
    for t in b.GetTracks():
        if t.GetClass() != "PCB_TRACK" or t.GetNetname() not in NCL.RF_NETS or t.GetLayerName() not in UNDER:
            continue
        L, n = t.GetLayerName(), t.GetNetname()
        a, e = t.GetStart(), t.GetEnd()
        x0, y0, x1, y1 = mm(a.x), mm(a.y), mm(e.x), mm(e.y)
        ln = math.hypot(x1 - x0, y1 - y0)
        if ln < 1e-6:
            continue
        ux, uy = (x1 - x0) / ln, (y1 - y0) / ln
        off = mm(t.GetWidth()) / 2 + BESIDE
        k = max(1, int(ln / STEP))
        for i in range(k):
            s = (i + 0.5) * ln / k
            cx, cy = x0 + ux * s, y0 + uy * s
            total[n] = total.get(n, 0.0) + ln / k
            cov = [planes[L].Contains(pcbnew.VECTOR2I(MM(px), MM(py)))
                   for px, py in ((cx, cy), (cx - uy * off, cy + ux * off), (cx + uy * off, cy - ux * off))]
            if all(cov) or on_pad(L, cx, cy):
                continue
            d = under if not cov[0] else beside
            d.setdefault(n, []).append((cx, cy, ln / k))
    bad = []
    for n in sorted(set(under) | set(beside)):
        u = sum(s[2] for s in under.get(n, ()))
        w = sum(s[2] for s in beside.get(n, ()))
        fail = n in CHAIN and u > 0
        if fail:
            bad.append(n)
        at = (under.get(n) or beside.get(n))[0]
        print("%s %-12s %5.1f mm of line: %.1f mm with no ground under it, %.1f mm with none beside it (first at %.1f, %.1f)"
              % ("FAIL" if fail else "    ", n, total[n], u, w, at[0], at[1]))
    print("ref_plane: %d RF nets' outer-layer lines, %.0f mm; %d chain nets with no ground under them somewhere"
          % (len(total), sum(total.values()), len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
