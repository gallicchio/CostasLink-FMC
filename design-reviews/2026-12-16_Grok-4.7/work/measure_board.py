#!/usr/bin/env python3
"""Measure placed CostasLink-FMC outline, holes, and tall parts. Review scratch only."""
import json
import os
import pcbnew

PCB = "~/pcbs/CostasLink-FMC/design-reviews/2026-12-16_Grok-4.7/project/hardware/CostasLink-FMC.kicad_pcb"
OUT = "~/pcbs/CostasLink-FMC/design-reviews/2026-12-16_Grok-4.7/work/extract/board_measure.json"

MM = pcbnew.ToMM


def xy(v):
    return (round(MM(v.x), 4), round(MM(v.y), 4))


def bbox_of(shape):
    if shape is None or shape.IsNull():
        return None
    bb = shape.BBox()
    return (round(MM(bb.GetLeft()), 3), round(MM(bb.GetTop()), 3),
            round(MM(bb.GetRight()), 3), round(MM(bb.GetBottom()), 3))


board = pcbnew.LoadBoard(PCB)

# Edge.Cuts
edges = []
xs, ys = [], []
for d in board.GetDrawings():
    if d.GetLayer() != pcbnew.Edge_Cuts:
        continue
    s = d.GetShape()
    rec = {"shape": str(s)}
    if hasattr(d, "GetStart") and hasattr(d, "GetEnd"):
        rec["start"] = xy(d.GetStart())
        rec["end"] = xy(d.GetEnd())
        xs += [rec["start"][0], rec["end"][0]]
        ys += [rec["start"][1], rec["end"][1]]
    edges.append(rec)

# also board outline bbox if available
try:
    bb = board.GetBoardEdgesBoundingBox()
    outline_bb = (round(MM(bb.GetLeft()), 4), round(MM(bb.GetTop()), 4),
                  round(MM(bb.GetRight()), 4), round(MM(bb.GetBottom()), 4))
except Exception as e:
    outline_bb = str(e)

fps = []
for fp in board.GetFootprints():
    ref = fp.GetReference()
    pos = xy(fp.GetPosition())
    layer = fp.GetLayerName() if hasattr(fp, "GetLayerName") else str(fp.GetLayer())
    # KiCad: F.Cu is top. Flipped boards use bottom layer for the footprint anchor.
    on_bottom = fp.IsFlipped() if hasattr(fp, "IsFlipped") else ("B." in layer)
    fpid = fp.GetFPID().GetLibItemName() if hasattr(fp, "GetFPID") else ""
    value = fp.GetValue()
    desc = ""
    try:
        desc = fp.GetDescription() or ""
    except Exception:
        pass
    props = {}
    try:
        for field in fp.GetFields():
            n = field.GetName()
            if n and n not in ("Reference", "Value", "Datasheet", "Footprint"):
                props[n] = field.GetText()
    except Exception:
        pass
    models = []
    try:
        for m in fp.Models():
            models.append(m.m_Filename if hasattr(m, "m_Filename") else str(m))
    except Exception:
        pass
    pads = []
    for pad in fp.Pads():
        drill = pad.GetDrillSize()
        size = pad.GetSize()
        pads.append({
            "num": pad.GetNumber(),
            "shape": str(pad.GetShape()),
            "size": (round(MM(size.x), 3), round(MM(size.y), 3)),
            "drill": (round(MM(drill.x), 3), round(MM(drill.y), 3)),
            "at": xy(pad.GetPosition()),
            "layer": str(pad.GetLayerSet().CuStack()) if hasattr(pad.GetLayerSet(), "CuStack") else "",
        })
    cy_f = cy_b = None
    try:
        cy_f = bbox_of(fp.GetCourtyard(pcbnew.F_CrtYd))
    except Exception:
        pass
    try:
        cy_b = bbox_of(fp.GetCourtyard(pcbnew.B_CrtYd))
    except Exception:
        pass
    # graphical bbox of the footprint
    try:
        gbb = fp.GetBoundingBox(False, False)
        gbox = (round(MM(gbb.GetLeft()), 3), round(MM(gbb.GetTop()), 3),
                round(MM(gbb.GetRight()), 3), round(MM(gbb.GetBottom()), 3))
    except Exception:
        gbox = None
    fps.append({
        "ref": ref,
        "value": value,
        "fp": str(fpid),
        "at": pos,
        "rot": round(fp.GetOrientationDegrees(), 2) if hasattr(fp, "GetOrientationDegrees") else None,
        "layer": layer,
        "bottom": bool(on_bottom),
        "desc": desc[:240],
        "props": props,
        "models": models[:4],
        "pads": pads[:12],
        "cy_f": cy_f,
        "cy_b": cy_b,
        "gbox": gbox,
    })

data = {
    "n_fp": len(fps),
    "thickness_mm": MM(board.GetThickness()) if hasattr(board, "GetThickness") else None,
    "outline_bb": outline_bb,
    "edges": edges,
    "footprints": fps,
}
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w") as f:
    json.dump(data, f)
print("wrote", OUT, "n", len(fps), "outline", outline_bb, "edges", len(edges))
