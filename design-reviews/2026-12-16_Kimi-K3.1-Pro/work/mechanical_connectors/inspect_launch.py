import json
import sys
import pcbnew

NM = 1_000_000.0
b = pcbnew.LoadBoard(sys.argv[1])

def local(p):
    return [round((p.x-25_000_000)/NM, 6), round((p.y-25_000_000)/NM, 6)]

def near(p, ref):
    x, y = local(p)
    cx, cy = ((168.0, 6.0) if ref == "J1300" else (168.0, 62.5))
    return 159 <= x <= 169 and abs(y-cy) <= 7

def poly_points(poly):
    out = []
    for i in range(poly.OutlineCount()):
        o = poly.Outline(i)
        out.append([local(o.CPoint(j)) for j in range(o.PointCount())])
    return out

results = []
for ref in ("J1300", "J1350"):
    result = {"reference": ref, "shapes": [], "tracks": [], "rule_areas": []}
    for s in b.GetDrawings():
        if not isinstance(s, pcbnew.PCB_SHAPE):
            continue
        wanted_net = (ref == "J1300" and s.GetNetname() == "TX_ANT") or (ref == "J1350" and s.GetNetname() == "RX_ANT")
        if near(s.GetStart(), ref) or (wanted_net and s.GetShape() == pcbnew.SHAPE_T_POLY):
            item = {"shape": str(s.GetShape()), "layer": b.GetLayerName(s.GetLayer()), "net": s.GetNetname(),
                    "fill_mode": str(s.GetFillMode()), "start": local(s.GetStart()), "end": local(s.GetEnd())}
            if s.GetShape() == pcbnew.SHAPE_T_POLY:
                item["polygons"] = poly_points(s.GetPolyShape())
            result["shapes"].append(item)
    for t in b.GetTracks():
        if near(t.GetPosition(), ref) or near(t.GetStart(), ref) or near(t.GetEnd(), ref):
            is_via = isinstance(t, pcbnew.PCB_VIA)
            width = t.GetWidth(pcbnew.F_Cu) if is_via else t.GetWidth()
            item = {"class": t.GetClass(), "layer": b.GetLayerName(t.GetLayer()), "net": t.GetNetname(),
                    "start": local(t.GetStart()), "end": local(t.GetEnd()), "width_mm": round(width/NM, 6)}
            if is_via:
                item.update({"drill_mm": round(t.GetDrill()/NM, 6), "diameter_mm": round(width/NM, 6)})
            result["tracks"].append(item)
    for z in b.Zones():
        name = z.GetZoneName()
        if ref in name:
            result["rule_areas"].append({"name": name, "rule_area": z.GetIsRuleArea(),
                                          "layers": [b.GetLayerName(i) for i in z.GetLayerSet().Seq()],
                                          "polygons": poly_points(z.Outline())})
    results.append(result)
json.dump(results, sys.stdout, indent=2)
print()
