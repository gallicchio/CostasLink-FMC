#!/usr/bin/env python3
"""A ring of bare grounded copper round the station clock (oscillator Y1510 and buffer U1520), for a hand-soldered can.

    python3 tools/revc_ring.py IN.kicad_pcb OUT.kicad_pcb

Openings in the top mask only: no copper moves. A band 1 mm wide, cut to the ground fill less 0.15 mm, 0.35 mm off every pad and 0.25 mm off every
other opening. Each side of the rectangle slides to where most of it is ground. Where a track crosses, the mask stays: a can needs a notch there.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
if "--inside" not in sys.argv:
    import subprocess
    import kienv
    r = subprocess.run(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:], text=True, capture_output=True)
    sys.stdout.write("\n".join(ln for ln in r.stdout.splitlines() if ln.strip() and "Font '" not in ln) + "\n")
    sys.stderr.write(r.stderr[-3000:] if r.returncode else "")
    sys.exit(r.returncode)

import pcbnew                                                           # noqa: E402

nm = pcbnew.FromMM
O, BAND, STEP = 25.0, 1.0, 0.1
RANGE = dict(L=(167.0, 170.4), R=(182.4, 194.0), T=(24.0, 31.4), B=(38.6, 46.0))        # where each side's middle line may lie, board frame
ERR, CORNER = nm(0.005), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS


def rect(x0, y0, x1, y1):
    s = pcbnew.SHAPE_POLY_SET()
    s.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        s.Append(nm(x + O), nm(y + O))
    return s


def cut(poly, other):
    p = pcbnew.SHAPE_POLY_SET(poly)
    p.BooleanIntersection(other)
    return p


def main(src, out):
    b = pcbnew.LoadBoard(src)
    zone = pcbnew.SHAPE_POLY_SET()
    for z in b.Zones():
        if z.GetNetname() == "GND" and z.IsOnLayer(pcbnew.F_Cu) and not z.GetIsRuleArea():
            zone.BooleanAdd(z.GetFilledPolysList(pcbnew.F_Cu))
    zone.Deflate(nm(0.15), CORNER, ERR)
    keep = pcbnew.SHAPE_POLY_SET()
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.IsOnLayer(pcbnew.F_Cu) or p.IsOnLayer(pcbnew.F_Mask):
                p.TransformShapeToPolygon(keep, pcbnew.F_Cu, nm(0.35), ERR, pcbnew.ERROR_OUTSIDE)
        for g in f.GraphicalItems():
            if g.IsOnLayer(pcbnew.F_Mask):
                g.TransformShapeToPolygon(keep, pcbnew.F_Mask, nm(0.25), ERR, pcbnew.ERROR_OUTSIDE)
    for g in b.GetDrawings():
        if g.IsOnLayer(pcbnew.F_Mask):
            g.TransformShapeToPolygon(keep, pcbnew.F_Mask, nm(0.25), ERR, pcbnew.ERROR_OUTSIDE)
    keep.Simplify()
    zone.BooleanSubtract(keep)
    h = BAND / 2

    def best(side):
        lo, hi = RANGE[side]
        t, got = lo, []
        while t <= hi + 1e-6:
            r = rect(t - h, 30.0, t + h, 40.0) if side in "LR" else rect(170.0, t - h, 184.0, t + h)
            got.append((cut(zone, r).Area() / 1e12, -t))
            t += STEP
        return -max(got)[1]
    L, R, T, B = (best(s) for s in "LRTB")
    ring = rect(L - h, T - h, R + h, B + h)
    ring.BooleanSubtract(rect(L + h, T + h, R - h, B - h))
    whole = ring.Area() / 1e12
    ring.BooleanIntersection(zone)
    ring.Deflate(nm(0.1), CORNER, ERR)                                  # slivers under 0.2 mm go
    ring.Inflate(nm(0.1), CORNER, ERR)
    ring.Fracture()
    n = 0
    area = 0.0
    for i in range(ring.OutlineCount()):
        one = pcbnew.SHAPE_POLY_SET(ring.Outline(i))
        if one.Area() / 1e12 < 0.3:
            continue
        s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_POLY)
        s.SetPolyShape(one)
        s.SetLayer(pcbnew.F_Mask)
        s.SetFilled(True)
        s.SetWidth(0)
        b.Add(s)
        n += 1
        area += one.Area() / 1e12
    b.Save(out)
    print("ring: middle lines x %.1f and %.1f, y %.1f and %.1f; %d openings, %.1f of %.1f mm2 bare (%.0f %%)" % (L, R, T, B, n, area, whole, 100 * area / whole))


if __name__ == "__main__":
    main(*[a for a in sys.argv[1:] if a != "--inside"][:2])
