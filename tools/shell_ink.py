#!/usr/bin/env python3
"""A coat of silkscreen ink between each coaxial jack's grounded metal body and the tracks that run under it.

    python3 tools/shell_ink.py [board]            lays the coat, then checks it; exits 1 on a fault
    python3 tools/shell_ink.py --check [board]    checks only

The jacks (BWSMA-KE-Z001 and BWSMA-KWE-Z001) sit with a 6.4 mm square of grounded metal on the board, and the router ran tracks of other nets
under seven of them: solder mask alone would keep PA_EN, the SPI clock and others from ground, and one scratch or a shell pressed on a via's
rim would join them (ai-pcb-design: "No track of another net under a connector's metal shell"). Moving them needs a new
route. The ink adds a second insulating coat. It stays CLEAR from every opening in the mask. A new route should keep the squares free.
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

JACKS = ("SMA_Vertical_THT", "SMA_BWSMA")      # how the footprints' names begin. By whole name, rev C's J650 and J670 (..._Slim) were passed over in silence
OTHERS = ("SMA_EndLaunch",)                    # SMA jacks with no metal lying on the board's face: the body stands at the edge, its legs on ground lands
HALF = 3.2          # half the body's square, mm
# Metal that is not ground and lies on the board: the footprint, its pin, and the metal: a strip from its square end (x, y) to the footprint's middle,
# where it ends round, and its half width, mm, with 0.15 for the play in its slots (0.25 at most; beside terminal 1 the foot is only 2.5 wide).
# XKB DC-012-5A-2.0: the centre pin is riveted through the back plate over terminal 1's flat foot, 3.5 mm wide and 0.4 mm proud: the jack stands on it
# (the drawing's side view; the photographs of the back at LCSC and JLCPCB, C381117, looked at 2026-12-26). No other net's copper may lie there.
FEET = {"BarrelJack_XKB_DC-012-5A-2.0_Vertical": ("1", (-3.7, 0.0), 1.9)}
CLEAR = 0.15        # ink to any mask opening, mm (JLCPCB asks for 0.15)
MASK = 0.05         # how far a mask opening reaches past its pad, mm


def jacks(board):
    name = lambda f: str(f.GetFPID().GetLibItemName())                                                 # noqa: E731
    new = sorted({name(f) for f in board.GetFootprints() if "SMA_" in name(f) and "D_SMA" not in name(f) and not name(f).startswith(JACKS + OTHERS)})
    assert not new, "SMA jacks that this tool does not know: %s" % ", ".join(new)
    return [f for f in board.GetFootprints() if name(f).startswith(JACKS)]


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
    """Every track and via that is not ground under a jack's square, on the jack's own face, has ink over all that the square covers,
    but for what lies in the ring round a pad where no ink may be printed. The jack's own signal counts: its body is ground (DroneSAR, 2026-12-26)."""
    ink = {pcbnew.F_SilkS: pcbnew.SHAPE_POLY_SET(), pcbnew.B_SilkS: pcbnew.SHAPE_POLY_SET()}
    for d in board.GetDrawings():
        if is_coat(d):
            ink[d.GetLayer()].Append(d.GetPolyShape())
    bad, nets, n, left = [], set(), 0, 0.0
    ring = {f.GetReference(): rings(board, f, 0.02) for f in jacks(board)}
    for f in jacks(board):
        cu, silk, _ = layers(f)
        sq = square(f)
        for t in board.GetTracks():
            via = t.Type() == pcbnew.PCB_VIA_T
            if t.GetNetname() == "GND" or (not via and t.GetLayer() != cu):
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


def feet(board):
    """[(a net, mm2)] of copper on the jack's face under metal that is another net."""
    bad, n = [], 0
    for f in board.GetFootprints():
        name = str(f.GetFPID().GetLibItemName())
        if name not in FEET:
            continue
        pin, line, half = FEET[name]
        n += 1
        own, c, cu = f.FindPadByNumber(pin).GetNetname(), f.GetPosition(), layers(f)[0]
        foot = pcbnew.SHAPE_POLY_SET()
        foot.NewOutline()
        far, r = math.hypot(*line), math.atan2(line[1], line[0])
        rim = [(far, half), (far, -half)] + [(half * math.cos(math.radians(k)), half * math.sin(math.radians(k))) for k in range(270, 89, -5)]
        for u, v in rim:                                                       # u along the strip, v across it
            x, y = u * math.cos(r) - v * math.sin(r), u * math.sin(r) + v * math.cos(r)
            x, w = -x if f.IsFlipped() else x, f.GetOrientation().AsRadians()                       # y points down: KiCad turns the other way
            foot.Append(int(c.x + pcbnew.FromMM(x * math.cos(w) + y * math.sin(w))), int(c.y + pcbnew.FromMM(y * math.cos(w) - x * math.sin(w))))
        assert abs(foot.Area() / 1e12 - (2 * half * far + math.pi * half ** 2 / 2)) < 0.05, "the foot's outline"
        area = {}

        def look(net, s):
            s.BooleanIntersection(foot)
            if s.Area() > 0:
                area[net or "no net"] = area.get(net or "no net", 0) + s.Area() / 1e12
        for t in board.GetTracks():
            if t.GetNetname() != own and t.IsOnLayer(cu):
                s = pcbnew.SHAPE_POLY_SET(); t.TransformShapeToPolygon(s, cu, 0, pcbnew.FromMM(0.005), pcbnew.ERROR_OUTSIDE); look(t.GetNetname(), s)
        for g in board.GetFootprints():
            for p in g.Pads():
                if p.GetNetname() != own and p.IsOnLayer(cu):
                    s = pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(s, cu, 0, pcbnew.FromMM(0.005), pcbnew.ERROR_OUTSIDE); look(p.GetNetname(), s)
        for z in board.Zones():
            if not z.GetIsRuleArea() and z.GetNetname() != own and z.IsOnLayer(cu):
                look(z.GetNetname(), pcbnew.SHAPE_POLY_SET(z.GetFilledPolysList(cu)))
        bad += ["%s, %.2f mm2, under the %s foot of %s" % (k, v, own, f.GetReference()) for k, v in sorted(area.items())]
    return n, bad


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
    print("shell_ink: %d tracks and vias of %d nets under grounded jack bodies, %.2f mm2 of them bare in the rings round the pads, %d bare elsewhere: %s"
          % (n, len(nets), left, len(bad), "FAILED: " + "; ".join(bad[:8]) if bad else "ok"))
    m, under = feet(b)
    print("shell_ink: %d parts stand on metal that is not ground: %s" % (m, "FAILED: " + "; ".join(under) if under else "no other net's copper under it"))
    sys.exit(1 if bad or under else 0)
