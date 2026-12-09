#!/usr/bin/env python3
"""Ground vias inside each chip's exposed paddle that has fewer than it should (S1, 2026-12-08: the PA's 1.45 mm
paddle had none and the three gain blocks' one each, where Mini-Circuits' own layout, 98-PL-706, puts nine 0.2 mm
plugged vias in it; the generator's tab_vias() offers a small paddle 2 x 2 at +-0.45 mm and the cells were taken).

    python3 tools/paddle_vias.py [board.kicad_pcb] [--dry-run]       default the project's board, in place

A paddle is a chip's (U*) largest pad, on GND, SMD, with each side 0.6 mm or more. One with fewer than MIN_VIAS of
its own vias gets a grid at PITCH (the board's 0.25 / 0.45 mm via, 0.25 mm drill to drill, KiCad's and JLCPCB's
limit), each via wholly inside the paddle and kept where KiCad's own shapes clear every other net's copper (pads,
tracks, vias) on every layer by CLEAR, every drill by HOLE_HOLE, and no rule area forbids a via. The zones are
refilled by the caller (tools/post_fixups.py) and filled-and-capped vias are on the order (docs/ORDER_NOTES.md).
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

VIA_D, VIA_DRILL = 0.45, 0.25
PITCH = 0.50
CLEAR = 0.10
HOLE_HOLE = 0.25
MIN_SIDE = 0.6
MIN_VIAS = 4


def paddles(board):
    out = []
    for fp in board.GetFootprints():
        if not fp.GetReference().startswith("U"):
            continue
        pads = [p for p in fp.Pads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and
                (p.IsOnLayer(pcbnew.F_Cu) or p.IsOnLayer(pcbnew.B_Cu))]
        if not pads:
            continue
        big = max(pads, key=lambda p: p.GetSize(pcbnew.F_Cu).x * p.GetSize(pcbnew.F_Cu).y)
        if big.GetNetname() != "GND":
            continue
        sz = big.GetSize(pcbnew.F_Cu)
        w, h = pcbnew.ToMM(sz.x), pcbnew.ToMM(sz.y)
        if min(w, h) < MIN_SIDE:
            continue
        out.append((fp, big, w, h))
    return out


def inside(pad, x, y):
    """the via's pad wholly inside the paddle's copper (its outline tested at eight points round it)"""
    r = VIA_D / 2 - 0.005
    pts = [(x, y)] + [(x + r * math.cos(a * math.pi / 4), y + r * math.sin(a * math.pi / 4)) for a in range(8)]
    return all(pad.HitTest(pcbnew.VECTOR2I(pcbnew.FromMM(px), pcbnew.FromMM(py))) for px, py in pts)


def add(board, dry=False, log=print):
    mm, MM = pcbnew.ToMM, pcbnew.FromMM
    gnd = board.FindNet("GND")
    cu = list(board.GetEnabledLayers().CuStack())
    tracks = list(board.GetTracks())
    allpads = [p for f in board.GetFootprints() for p in f.Pads()]
    rules = [z for z in board.Zones() if z.GetIsRuleArea() and z.GetDoNotAllowVias()]
    drills = [(mm(t.GetPosition().x), mm(t.GetPosition().y), mm(t.GetDrillValue()) / 2) for t in tracks
              if t.GetClass() == "PCB_VIA"]
    drills += [(mm(p.GetPosition().x), mm(p.GetPosition().y), mm(p.GetDrillSize().x) / 2) for p in allpads
               if p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)]
    made, report = 0, []
    for fp, pad, w, h in paddles(board):
        have = [t for t in tracks if t.GetClass() == "PCB_VIA" and pad.HitTest(t.GetPosition())]
        if len(have) >= MIN_VIAS:
            continue
        cx, cy = mm(pad.GetPosition().x), mm(pad.GetPosition().y)
        ang = math.radians(pad.GetOrientation().AsDegrees())
        cands = []
        for hw, hh in ((w / 2, h / 2),):
            nx = max(1, int((2 * hw - VIA_D) / PITCH + 1e-6) + 1)
            ny = max(1, int((2 * hh - VIA_D) / PITCH + 1e-6) + 1)
            for i in range(nx):
                for j in range(ny):
                    lx, ly = (i - (nx - 1) / 2) * PITCH, (j - (ny - 1) / 2) * PITCH
                    cands.append((cx + lx * math.cos(ang) + ly * math.sin(ang), cy - lx * math.sin(ang) + ly * math.cos(ang)))
        box = pad.GetBoundingBox()
        box.Inflate(MM(1.0))
        near = [o for o in tracks + allpads if o.GetNetCode() != gnd.GetNetCode() and o.GetBoundingBox().Intersects(box)]
        got, why = [], {}
        for x, y in cands:
            if not inside(pad, x, y):
                why["outside"] = why.get("outside", 0) + 1
                continue
            if any(math.hypot(x - dx, y - dy) < VIA_DRILL / 2 + r + HOLE_HOLE - 1e-6 for dx, dy, r in
                   drills + [(gx, gy, VIA_DRILL / 2) for gx, gy in got]):
                why["drill"] = why.get("drill", 0) + 1
                continue
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
            v.SetWidth(MM(VIA_D))
            v.SetDrill(MM(VIA_DRILL))
            v.SetNet(gnd)
            hit = None
            for L in cu:
                sh = v.GetEffectiveShape(L)
                for o in near:
                    if o.IsOnLayer(L) and o.GetEffectiveShape(L).Collide(sh, MM(CLEAR)):
                        hit = "%s on %s" % (o.GetNetname(), board.GetLayerName(L))
                        break
                if hit:
                    break
            if not hit and any(z.Outline().Contains(pcbnew.VECTOR2I(MM(x), MM(y))) for z in rules):
                hit = "a rule area"
            if hit:
                why[hit] = why.get(hit, 0) + 1
                continue
            got.append((x, y))
            if not dry:
                board.Add(v)
                drills.append((x, y, VIA_DRILL / 2))
        made += len(got)
        report.append("%-6s %-14s paddle %.2f x %.2f: had %d, %s %d of %d%s" % (
            fp.GetReference(), fp.GetValue()[:14], w, h, len(have), "would add" if dry else "added", len(got), len(cands),
            ("; kept out by " + ", ".join("%s x%d" % kv for kv in sorted(why.items()))) if why else ""))
    for r in report:
        log("paddle_vias: " + r)
    return made


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    import board_info as BI
    path = args[0] if args else BI.PCB
    board = pcbnew.LoadBoard(path)
    n = add(board, dry)
    if not dry and n:
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        board.Save(path)
    print("paddle_vias: %d vias %s" % (n, "would be added (dry run)" if dry else "added"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
