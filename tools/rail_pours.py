#!/usr/bin/env python3
"""Widen every supply rail on the supplies' layer into a pour, on a routed eight-layer board.

    python3 tools/rail_pours.py <board.kicad_pcb> [--pad 1.0]

The router lays each rail on In4 as a track (0.3 mm; the buses 0.8 mm), from the regulator to a via at every pin. In4
carries nothing else, so the copper beside each track is free: this adds, for each rail, a zone on In4 covering its
own tracks and vias there and `pad` mm either side of them. KiCad's filler keeps each pour off the other rails'
copper; where two overlap the buses outrank the other rails, and among those a rail with less copper outranks one with
more; ground fills what is left, and a piece of pour that reaches none of its rail's copper is cut out. Nothing the router laid is changed, so the board stays
connected as it was; the pours only lower each rail's resistance and inductance (tools/rail_drop.py reads zones).
Run before DRC (tools/final_checks.py does). Does nothing on a six-layer board, where In3 is shared with signals.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))

if "--inside" not in sys.argv:
    import subprocess
    import kienv
    r = subprocess.run(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:], cwd=ROOT, text=True,
                       capture_output=True)
    sys.stdout.write("\n".join(ln for ln in r.stdout.splitlines() if ln.strip() and "Font '" not in ln) + "\n")
    if r.returncode:
        sys.stderr.write(r.stderr[-3000:])
    sys.exit(r.returncode)

import pcbnew                                                           # noqa: E402
import stack as ST                                                      # noqa: E402

NAME = "rail pour "
BUSES = ("12V_BUS", "5V5_SW", "3V8_SW")         # gen/copper.py's, the rails laid 0.8 mm wide


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    pad = float(sys.argv[sys.argv.index("--pad") + 1]) if "--pad" in sys.argv else 1.0
    pcb = os.path.abspath(args[0])
    if ST.N != 8:
        print("rail_pours: a six-layer board has no layer for the supplies alone; nothing done")
        return 0
    board = pcbnew.LoadBoard(pcb)
    if board.GetCopperLayerCount() != 8:
        print("rail_pours: %s has %d copper layers; nothing done" % (os.path.relpath(pcb, ROOT), board.GetCopperLayerCount()))
        return 0
    layer = board.GetLayerID(ST.ROUTE[ST.POWER])
    sup = set(json.load(open(os.path.join(ROOT, "build", "board_input.json")))["supplies"]) - {"GND"}
    mm, to = pcbnew.FromMM, pcbnew.ToMM
    for z in list(board.Zones()):                      # a second run replaces the first's pours
        if z.GetZoneName().startswith(NAME):
            board.Delete(z)
    bb = board.GetBoardEdgesBoundingBox()
    bx0, by0, bx1, by1 = to(bb.GetX()) + 0.5, to(bb.GetY()) + 0.5, to(bb.GetRight()) - 0.5, to(bb.GetBottom()) - 0.5
    boxes = {}
    for t in board.GetTracks():
        n = t.GetNetname()
        if n not in sup:
            continue
        if t.GetClass() == "PCB_VIA":
            p = t.GetPosition()
            x0 = x1 = to(p.x)
            y0 = y1 = to(p.y)
        elif t.GetLayer() == layer:
            # a slanted track in pieces of a millimetre: one box round the whole of it would be a square of its length
            a, e = t.GetStart(), t.GetEnd()
            ax, ay, ex, ey = to(a.x), to(a.y), to(e.x), to(e.y)
            k = max(1, int(max(abs(ex - ax), abs(ey - ay)) / 1.0)) if (abs(ex - ax) > 0.05 and abs(ey - ay) > 0.05) else 1
            for q in range(k):
                x0, x1 = sorted((ax + (ex - ax) * q / k, ax + (ex - ax) * (q + 1) / k))
                y0, y1 = sorted((ay + (ey - ay) * q / k, ay + (ey - ay) * (q + 1) / k))
                boxes.setdefault(n, []).append((max(bx0, x0 - pad), max(by0, y0 - pad), min(bx1, x1 + pad), min(by1, y1 + pad)))
            continue
        else:
            continue
        boxes.setdefault(n, []).append((max(bx0, x0 - pad), max(by0, y0 - pad), min(bx1, x1 + pad), min(by1, y1 + pad)))
    polys = {}
    for n, bl in boxes.items():
        if not any(t.GetNetname() == n and t.GetClass() != "PCB_VIA" and t.GetLayer() == layer for t in board.GetTracks()):
            continue                                   # a rail with nothing on In4: its vias alone make no pour
        ps = pcbnew.SHAPE_POLY_SET()
        for (x0, y0, x1, y1) in bl:
            if x1 - x0 < 0.3 or y1 - y0 < 0.3:
                continue
            ps.NewOutline()
            for (x, y) in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
                ps.Append(mm(x), mm(y))
        try:
            ps.Simplify()
        except TypeError:
            ps.Simplify(pcbnew.SHAPE_POLY_SET.PM_FAST)
        outs = []
        for o in range(ps.OutlineCount()):
            ol = ps.COutline(o)
            pts = [(ol.CPoint(q).x, ol.CPoint(q).y) for q in range(ol.PointCount())]
            area = abs(sum(pts[q][0] * pts[q - 1][1] - pts[q - 1][0] * pts[q][1] for q in range(len(pts)))) / 2e12
            if area >= 1.0:
                outs.append((area, pts))
        if outs:
            polys[n] = outs
    # the buses first (gen/copper.py's BUSES: the 12 V bus carries the whole module's current, near 1 A), then the
    # least copper first: the highest priority. (Until 2026-12-09 by copper alone, so the 12 V bus, the rail with the
    # most, gave way to every rail it met: a milliamp rail's pour could cut the bus's off from its vias.)
    order = sorted(polys, key=lambda n: (n not in BUSES, sum(a for a, _ in polys[n])))
    made = 0
    for rank, n in enumerate(order):
        ni = board.GetNetsByName()[n]
        for k, (area, pts) in enumerate(polys[n]):
            z = pcbnew.ZONE(board)
            z.SetLayer(layer)
            z.SetNet(ni)
            z.SetZoneName("%s%s %d" % (NAME, n, k))
            # each pour its own priority: two outlines of one rail can lie one inside a hole of the other, and KiCad
            # calls two zones of one priority that overlap an error whatever their nets (2026-11-27: 12V_BUS)
            z.SetAssignedPriority(100 + 40 * (len(order) - rank) + min(k, 39))
            z.SetLocalClearance(mm(0.2))
            z.SetMinThickness(mm(0.2))
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
            ol = z.Outline()
            ol.NewOutline()
            for (x, y) in pts:
                ol.Append(int(x), int(y))
            board.Add(z)
            made += 1
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    # A pour with a piece of fill that none of its rail's vias or tracks on this layer stands in is taken out again
    # (DRC's isolated_copper: two such on build/trialX5, each a pour round a via whose fill the neighbouring rails'
    # pours had cut off from it).
    # Each join is a point and how far from it the fill may lie and still overlap the copper by 0.02 mm: a track's
    # half width, a via's radius (2026-12-09: 3P3VAUX runs 0.4 mm from the board's edge, the pour's strip beside it
    # overlaps the track's side and not its centre line, and the strip was cut out as joined to nothing)
    joins = {}
    for t in board.GetTracks():
        if t.GetNetname() in sup:
            if t.GetClass() == "PCB_VIA":
                joins.setdefault(t.GetNetCode(), []).append((t.GetPosition(), max(0, t.GetWidth(layer) // 2 - mm(0.02))))
            elif t.GetLayer() == layer:
                a_, e_ = t.GetStart(), t.GetEnd()
                k = max(1, int(max(abs(e_.x - a_.x), abs(e_.y - a_.y)) / mm(0.4)))
                acc = max(0, t.GetWidth() // 2 - mm(0.02))
                joins.setdefault(t.GetNetCode(), []).extend(
                    (pcbnew.VECTOR2I(int(a_.x + (e_.x - a_.x) * q / k), int(a_.y + (e_.y - a_.y) * q / k)), acc)
                    for q in range(k + 1))
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() in sup and p.IsOnLayer(layer):
                joins.setdefault(p.GetNetCode(), []).append((p.GetPosition(), 0))
    # Only that piece goes: it is cut out of the pour's outline (0.1 mm wider) and the pours refilled, a few times over;
    # a pour still with such a piece after that, or with no fill, is taken out whole. (Until 2026-12-09 any such piece
    # took the whole pour with it: on the fan header's route, 3P3VAUX's 220 mm2 along its 100 mm track went for one
    # stray piece, and the rail read 820 mOhm to the EEPROM.)
    dropped = cut = 0
    for rnd in range(4):
        changed = False
        for z in list(board.Zones()):
            if not z.GetZoneName().startswith(NAME):
                continue
            fill = z.GetFilledPolysList(layer)
            pts = joins.get(z.GetNetCode(), [])
            bad = [i for i in range(fill.OutlineCount()) if not any(fill.Contains(q, i, acc) for q, acc in pts)]
            if fill.OutlineCount() == 0 or (bad and rnd == 3):
                board.Delete(z)
                dropped += 1
                changed = True
            elif bad:
                hole = pcbnew.SHAPE_POLY_SET()
                for i in bad:
                    o = hole.AddOutline(fill.Outline(i))
                    for h in range(fill.HoleCount(i)):
                        hole.AddHole(fill.CHole(i, h), o)
                hole.Inflate(mm(0.1), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, mm(0.005))
                z.Outline().BooleanSubtract(hole)
                cut += len(bad)
                changed = True
        if not changed:
            break
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(pcb)
    print("rail_pours: %d pours for %d rails on %s (%.1f mm either side of each track and via)%s%s" % (
        made - dropped, len(order), ST.ROUTE[ST.POWER], pad,
        ("; %d pieces of fill joined to nothing cut out" % cut) if cut else "",
        ("; %d taken out again, with no fill or such a piece left" % dropped) if dropped else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
