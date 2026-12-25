#!/usr/bin/env python3
"""A coat of silkscreen ink between each coaxial jack's grounded metal body and the tracks that run under it.

    python3 tools/shell_ink.py [board]            lays the coat, then checks it; exits 1 on a fault
    python3 tools/shell_ink.py --check [board]    checks only

The jacks (BWSMA-KE-Z001 and BWSMA-KWE-Z001) sit with a 6.4 mm square of grounded metal on the board, and the router ran tracks of other nets
under seven of them: solder mask alone would keep PA_EN, the SPI clock and others from ground, and one scratch or a shell pressed on a via's
rim would join them (ai-pcb-design: "No track of another net under a connector's metal shell"). Moving them needs a new
route. The ink adds a second insulating coat. It stays CLEAR from every opening in the mask. A new route should keep the squares free.
"""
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

JACKS = ("SMA_Vertical_THT_Universal", "SMA_BWSMA-KWE-Z001")
HALF = 3.2          # half the body's square, mm
CLEAR = 0.15        # ink to any mask opening, mm (JLCPCB asks for 0.15)
MASK = 0.05         # how far a mask opening reaches past its pad, mm


def jacks(board):
    return [f for f in board.GetFootprints() if str(f.GetFPID().GetLibItemName()) in JACKS]


def square(f):
    c = [p for p in f.Pads() if p.GetNumber() == "1"][0].GetPosition()
    h = pcbnew.FromMM(HALF)
    s = pcbnew.SHAPE_POLY_SET()
    s.NewOutline()
    for dx, dy in ((-h, -h), (h, -h), (h, h), (-h, h)):
        s.Append(int(c.x + dx), int(c.y + dy))
    return s


def layers(f):
    return (pcbnew.B_Cu, pcbnew.B_SilkS, pcbnew.B_Mask) if f.IsFlipped() else (pcbnew.F_Cu, pcbnew.F_SilkS, pcbnew.F_Mask)


def rings(board, f, more=0.0):
    """Where no ink may be: every pad near the jack with its mask opening and CLEAR round it (vias are under the mask)."""
    cu, _, mask = layers(f)
    all_ = pcbnew.SHAPE_POLY_SET()
    box = square(f).BBox()
    box.Inflate(pcbnew.FromMM(1.0))
    for g in board.GetFootprints():
        for p in g.Pads():
            if box.Intersects(p.GetBoundingBox()) and (p.IsOnLayer(mask) or p.IsOnLayer(cu)):
                hole = pcbnew.SHAPE_POLY_SET()
                p.TransformShapeToPolygon(hole, cu, pcbnew.FromMM(CLEAR + MASK + 0.01 + more), pcbnew.FromMM(0.01), pcbnew.ERROR_OUTSIDE)
                all_.BooleanAdd(hole)
    return all_


def coat(board, f):
    s = square(f)
    s.BooleanSubtract(rings(board, f))
    s.Simplify()
    return s


def is_coat(d):
    return d.GetClass() == "PCB_SHAPE" and d.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS) and d.GetShape() == pcbnew.SHAPE_T_POLY and \
        d.IsSolidFill() and d.GetBoundingBox().GetWidth() > pcbnew.FromMM(5.5) and d.GetBoundingBox().GetHeight() > pcbnew.FromMM(5.5)


def lay(board):
    for d in [d for d in board.GetDrawings() if is_coat(d)]:
        board.Delete(d)
    n = 0
    for f in jacks(board):
        s = coat(board, f)
        s.Fracture()
        for i in range(s.OutlineCount()):
            one = pcbnew.SHAPE_POLY_SET(s.Outline(i))
            d = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_POLY)
            d.SetPolyShape(one)
            d.SetLayer(layers(f)[1])
            d.SetFilled(True)
            d.SetWidth(0)
            board.Add(d)
        n += 1
    return n


def check(board):
    """Every track and via of another net under a jack's square, on the jack's own face, has ink over all that the square covers,
    but for what lies in the ring round a pad where no ink may be printed."""
    ink = {pcbnew.F_SilkS: pcbnew.SHAPE_POLY_SET(), pcbnew.B_SilkS: pcbnew.SHAPE_POLY_SET()}
    for d in board.GetDrawings():
        if is_coat(d):
            ink[d.GetLayer()].Append(d.GetPolyShape())
    bad, nets, n, left = [], set(), 0, 0.0
    ring = {f.GetReference(): rings(board, f, 0.02) for f in jacks(board)}
    for f in jacks(board):
        cu, silk, _ = layers(f)
        own = {p.GetNetname() for p in f.Pads()}
        sq = square(f)
        for t in board.GetTracks():
            via = t.Type() == pcbnew.PCB_VIA_T
            if t.GetNetname() in own or t.GetNetname() == "GND" or (not via and t.GetLayer() != cu):
                continue
            s = pcbnew.SHAPE_POLY_SET()
            t.TransformShapeToPolygon(s, cu, 0, pcbnew.FromMM(0.005), pcbnew.ERROR_INSIDE)
            s.BooleanIntersection(sq)
            if s.Area() == 0:
                continue
            n += 1
            nets.add(t.GetNetname())
            whole = s.Area()
            s.BooleanSubtract(ink[silk])
            left += s.Area()
            s.BooleanSubtract(ring[f.GetReference()])
            if s.Area() > 0.02 * whole:
                bad.append("%s under %s: %.0f %% of it bare" % (t.GetNetname(), f.GetReference(), 100 * s.Area() / whole))
    return n, nets, bad, left / 1e12


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    path = os.path.join(ROOT, a[0] if a else BI.PCB)
    b = pcbnew.LoadBoard(path)
    if "--check" not in sys.argv:
        k = lay(b)
        pcbnew.SaveBoard(path, b)
        b = pcbnew.LoadBoard(path)
        print("shell_ink: ink laid under %d jacks' bodies" % k)
    n, nets, bad, left = check(b)
    print("shell_ink: %d tracks and vias of %d other nets under grounded jack bodies, %.2f mm2 of them bare in the rings round the pads, %d bare elsewhere: %s"
          % (n, len(nets), left, len(bad), "FAILED: " + "; ".join(bad[:8]) if bad else "ok"))
    sys.exit(1 if bad else 0)
