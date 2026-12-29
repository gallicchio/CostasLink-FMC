"""board_layers.py: the card's copper, sheet by sheet and net by net, for the clip `layers` (anims.py). Run by KiCad's own Python:

    ~/.local/kicad10/AppDir/AppRun python3.11 docs/tutorials/board_layers.py          writes build/layers/copper.json (a few seconds)

Every filled zone, track, pad and via of hardware/CostasLink-FMC.kicad_pcb as polygons in mm, the corner of the board at (0, 0), y down."""
import json
import os

import pcbnew

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SHEETS = ["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "In5.Cu", "In6.Cu", "B.Cu"]
b = pcbnew.LoadBoard(os.path.join(ROOT, "hardware", "CostasLink-FMC.kicad_pcb"))
box = b.GetBoardEdgesBoundingBox()
half = 0
for d in b.GetDrawings():
    if d.GetLayerName() == "Edge.Cuts":
        half = max(half, d.GetWidth() / 2)
X0, Y0 = box.GetLeft() + half, box.GetTop() + half
mm = lambda p: (round((p.x - X0) / 1e6, 3), round((p.y - Y0) / 1e6, 3))        # noqa: E731


def rings(ps):
    out = []
    for i in range(ps.OutlineCount()):
        o = ps.Outline(i)
        r = [[mm(o.CPoint(k)) for k in range(o.PointCount())]]
        for h in range(ps.HoleCount(i)):
            q = ps.Hole(i, h)
            r.append([mm(q.CPoint(k)) for k in range(q.PointCount())])
        out.append(r)
    return out


res = {"edge": [], "sheets": {}}
for d in b.GetDrawings():
    if d.GetLayerName() == "Edge.Cuts":
        res["edge"].append((mm(d.GetStart()), mm(d.GetEnd())))
for name in SHEETS:
    lay = b.GetLayerID(name)
    s = res["sheets"][name] = dict(zones=[], tracks=[], pads=[], vias=[])
    for z in b.Zones():
        if z.IsOnLayer(lay) and not z.GetIsRuleArea():
            ps = z.GetFilledPolysList(lay)
            if ps is not None and ps.OutlineCount():
                s["zones"].append((z.GetNetname(), rings(ps)))
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            s["vias"].append((t.GetNetname(), *mm(t.GetPosition()), round(t.GetWidth(lay) / 1e6, 3)))
        elif t.GetLayer() == lay:
            pts = [mm(t.GetStart()), mm(t.GetEnd())] if t.Type() != pcbnew.PCB_ARC_T else [mm(t.GetStart()), mm(t.GetMid()), mm(t.GetEnd())]
            s["tracks"].append((t.GetNetname(), pts, round(t.GetWidth() / 1e6, 3)))
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.IsOnLayer(lay):
                s["pads"].append((p.GetNetname(), f.GetReference(), rings(p.GetEffectivePolygon(lay))))
os.makedirs(os.path.join(ROOT, "build", "layers"), exist_ok=True)
json.dump(res, open(os.path.join(ROOT, "build", "layers", "copper.json"), "w"))
for n, s in res["sheets"].items():
    print(n, {k: len(v) for k, v in s.items()}, sorted({z[0] for z in s["zones"]})[:14])
