#!/usr/bin/env python3
"""A routed board's copper, holes, keep-outs and outline as JSON, for tools/one_net.py.

    python3 tools/board_geometry.py <board.kicad_pcb> <out.json>

Every track (a segment and its width), every via's land on each layer it flashes on and its hole, every pad's shape
on each copper layer as a polygon (KiCad's own, ERROR_OUTSIDE), every drilled hole, every rule area (the board's and
the footprints') with its flags and outline, the fill of every copper zone that is not ground (a rail's pour, which a
new track must not cut), and the board's outline box. Ground fills are left out: DRC refills them round new copper.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if "--inside" not in sys.argv:
    import subprocess, kienv
    sys.exit(subprocess.call(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:]))
import pcbnew

a = [x for x in sys.argv[1:] if x != "--inside"]
b = pcbnew.LoadBoard(a[0])
mm = pcbnew.ToMM
CU = [l for l in b.GetEnabledLayers().CuStack()]
NAME = {l: b.GetLayerName(l) for l in CU}
out = {"layers": [NAME[l] for l in CU], "items": [], "holes": [], "rules": [], "edge": None}
items = out["items"]


def polyset(ps):
    res = []
    for i in range(ps.OutlineCount()):
        o = ps.Outline(i)
        res.append([(round(mm(o.CPoint(k).x), 4), round(mm(o.CPoint(k).y), 4)) for k in range(o.PointCount())])
    return res


for t in b.GetTracks():
    n = t.GetNetname()
    if t.GetClass() == "PCB_VIA":
        c = t.GetPosition()
        x, y = mm(c.x), mm(c.y)
        top, bot = t.TopLayer(), t.BottomLayer()
        span = [l for l in CU if CU.index(top) <= CU.index(l) <= CU.index(bot)]
        for l in span:
            if t.FlashLayer(l):
                items.append({"l": NAME[l], "n": n, "t": "circ", "p": [x, y, mm(t.GetWidth(l)) / 2], "via": 1})
        out["holes"].append([x, y, mm(t.GetDrillValue()) / 2, n, "via"])
    elif t.GetClass() == "PCB_TRACK":
        s, e = t.GetStart(), t.GetEnd()
        items.append({"l": NAME[t.GetLayer()], "n": n, "t": "seg",
                      "p": [mm(s.x), mm(s.y), mm(e.x), mm(e.y), mm(t.GetWidth())]})
    else:
        sys.exit("unexpected track class " + t.GetClass())

for fp in b.GetFootprints():
    ref = fp.GetReference()
    for p in fp.Pads():
        n = p.GetNetname()
        for l in CU:
            if not p.IsOnLayer(l) or not p.FlashLayer(l):
                continue
            ps = pcbnew.SHAPE_POLY_SET()
            p.TransformShapeToPolygon(ps, l, 0, pcbnew.FromMM(0.002), pcbnew.ERROR_OUTSIDE)
            for poly in polyset(ps):
                items.append({"l": NAME[l], "n": n, "t": "poly", "p": poly, "ref": ref + "." + p.GetNumber()})
        if p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH):
            c = p.GetPosition()
            d = p.GetDrillSize()
            out["holes"].append([mm(c.x), mm(c.y), max(mm(d.x), mm(d.y)) / 2, n, ref + "." + p.GetNumber()])

for z in list(b.Zones()) + [z for fp in b.GetFootprints() for z in fp.Zones()]:
    lays = [NAME[l] for l in z.GetLayerSet().CuStack() if l in NAME]
    if z.GetIsRuleArea():
        out["rules"].append({"name": z.GetZoneName(), "layers": lays, "notrack": bool(z.GetDoNotAllowTracks()),
                             "novia": bool(z.GetDoNotAllowVias()), "nopour": bool(z.GetDoNotAllowZoneFills()),
                             "poly": polyset(z.Outline())})
    elif z.GetNetname() != "GND":
        # a rail's pour: its fill as it stands is copper the new track must keep off (cutting it would split the rail)
        for l in z.GetLayerSet().CuStack():
            if l in NAME and z.HasFilledPolysForLayer(l):
                for poly in polyset(z.GetFilledPolysList(l)):
                    items.append({"l": NAME[l], "n": z.GetNetname(), "t": "poly", "p": poly, "zone": 1})

bb = b.GetBoardEdgesBoundingBox()
out["edge"] = [mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())]
json.dump(out, open(a[1], "w"))
print("export: %d items, %d holes, %d rule areas, edge %s" % (len(items), len(out["holes"]), len(out["rules"]), out["edge"]))
