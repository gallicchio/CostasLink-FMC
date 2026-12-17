import json
import sys
import pcbnew

NM = 1_000_000.0
board = pcbnew.LoadBoard(sys.argv[1])
bbox = board.GetBoardEdgesBoundingBox()
edge_points = []
for drawing in board.GetDrawings():
    if board.GetLayerName(drawing.GetLayer()) == "Edge.Cuts":
        edge_points.extend((drawing.GetStart(), drawing.GetEnd()))
origin = (min(p.x for p in edge_points), min(p.y for p in edge_points))
outline_max = (max(p.x for p in edge_points), max(p.y for p in edge_points))

def xy(p):
    return [round(p.x / NM, 6), round(p.y / NM, 6)]

def local(p):
    return [round((p.x - origin[0]) / NM, 6), round((p.y - origin[1]) / NM, 6)]

def layers(obj):
    return [board.GetLayerName(i) for i in obj.GetLayerSet().Seq()]

def pad_data(p):
    return {
        "number": p.GetNumber(),
        "net": p.GetNetname(),
        "absolute_mm": xy(p.GetPosition()),
        "board_mm": local(p.GetPosition()),
        "size_mm": xy(p.GetSize()),
        "drill_mm": xy(p.GetDrillSize()),
        "local_solder_paste_margin_mm": round((p.GetLocalSolderPasteMargin() or 0) / NM, 6),
        "shape": str(p.GetShape()),
        "attribute": str(p.GetAttribute()),
        "layers": layers(p),
        "orientation_deg": round(p.GetOrientationDegrees(), 6),
    }

selected = []
all_models = []
for fp in board.GetFootprints():
    ref = fp.GetReference()
    fpid = fp.GetFPIDAsString()
    models = [m.m_Filename for m in fp.Models()]
    if models:
        all_models.append({"reference": ref, "board_mm": local(fp.GetPosition()), "side": board.GetLayerName(fp.GetLayer()), "models": models})
    if ref.startswith("J") or ref.startswith("H") or ref == "J101":
        selected.append({
            "reference": ref,
            "value": fp.GetValue(),
            "footprint": fpid,
            "absolute_mm": xy(fp.GetPosition()),
            "board_mm": local(fp.GetPosition()),
            "orientation_deg": round(fp.GetOrientationDegrees(), 6),
            "side": board.GetLayerName(fp.GetLayer()),
            "flipped": fp.IsFlipped(),
            "attributes": int(fp.GetAttributes()),
            "models": models,
            "pads": [pad_data(p) for p in fp.Pads()],
        })

out = {
    "board": sys.argv[1],
    "edge_stroke_bbox_absolute_mm": [round(bbox.GetX()/NM, 6), round(bbox.GetY()/NM, 6), round(bbox.GetWidth()/NM, 6), round(bbox.GetHeight()/NM, 6)],
    "outline_centerline_absolute_mm": [round(origin[0]/NM, 6), round(origin[1]/NM, 6), round((outline_max[0]-origin[0])/NM, 6), round((outline_max[1]-origin[1])/NM, 6)],
    "board_thickness_mm": round(board.GetDesignSettings().GetBoardThickness()/NM, 6),
    "copper_layers": board.GetCopperLayerCount(),
    "connectors_and_holes": sorted(selected, key=lambda f: f["reference"]),
    "models": sorted(all_models, key=lambda f: f["reference"]),
}
json.dump(out, sys.stdout, indent=2, sort_keys=True)
print()
