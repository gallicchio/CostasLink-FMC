import json
import math
import sys
import pcbnew

NM = 1_000_000.0
board = pcbnew.LoadBoard(sys.argv[1])
origin = (25_000_000, 25_000_000)

def mm(v):
    return round(v / NM, 6)

def local(p):
    return ((p.x-origin[0])/NM, (p.y-origin[1])/NM)

def bbox_distance(bb, x, y):
    dx = max(bb.GetX()-x, 0, x-(bb.GetX()+bb.GetWidth()))
    dy = max(bb.GetY()-y, 0, y-(bb.GetY()+bb.GetHeight()))
    return math.hypot(dx, dy)

holes = []
for fp in board.GetFootprints():
    if fp.GetReference() not in {f"H{i}" for i in range(1, 8)}:
        continue
    x, y = fp.GetPosition().x, fp.GetPosition().y
    nearby = []
    for other in board.GetFootprints():
        if other == fp:
            continue
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            poly = other.GetCourtyard(layer)
            if poly.OutlineCount():
                nearby.append((bbox_distance(poly.BBox(), x, y), other.GetReference(), board.GetLayerName(layer)))
    holes.append({
        "reference": fp.GetReference(),
        "board_mm": [round(v, 6) for v in local(fp.GetPosition())],
        "pads": [{"drill_mm": [mm(p.GetDrillSize().x), mm(p.GetDrillSize().y)],
                  "size_mm": [mm(p.GetSize().x), mm(p.GetSize().y)], "net": p.GetNetname()} for p in fp.Pads()],
        "nearest_courtyard_bboxes": [{"distance_mm": mm(d), "reference": ref, "side": side}
                                      for d, ref, side in sorted(nearby)[:5]],
    })

over = []
for fp in board.GetFootprints():
    if fp.GetReference().startswith("H"):
        continue
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        poly = fp.GetCourtyard(layer)
        if not poly.OutlineCount():
            continue
        bb = poly.BBox()
        x0, y0 = local(pcbnew.VECTOR2I(bb.GetX(), bb.GetY()))
        x1, y1 = local(pcbnew.VECTOR2I(bb.GetX()+bb.GetWidth(), bb.GetY()+bb.GetHeight()))
        if y0 < 0 or y1 > 68.5:
            over.append({"reference": fp.GetReference(), "side": board.GetLayerName(layer),
                         "courtyard_bbox_board_mm": [round(x0, 6), round(y0, 6), round(x1, 6), round(y1, 6)]})
json.dump({"holes": holes, "long_edge_courtyard_crossings": over}, sys.stdout, indent=2)
print()
