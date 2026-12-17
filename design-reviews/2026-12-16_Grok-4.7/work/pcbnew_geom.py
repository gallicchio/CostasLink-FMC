#!/usr/bin/env python3
"""Ask pcbnew for the placed positions of J101 pads and the SMA/DC connectors."""
import json
import os
import pcbnew

PCB = os.path.join(os.path.dirname(__file__), "..", "project", "hardware", "CostasLink-FMC.kicad_pcb")
OUT = os.path.join(os.path.dirname(__file__), "pcbnew_geom.json")

board = pcbnew.LoadBoard(os.path.abspath(PCB))
# KiCad 10: GetPosition returns VECTOR2I in nanometres
IU = 1e6  # nm per mm

def mm(v):
    return round(v / IU, 4)

rows = []
for fp in board.GetFootprints():
    ref = fp.GetReference()
    if not (ref.startswith("J") or ref.startswith("H")):
        continue
    pos = fp.GetPosition()
    item = {
        "ref": ref,
        "layer": board.GetLayerName(fp.GetLayer()),
        "x": mm(pos.x),
        "y": mm(pos.y),
        "rot": round(fp.GetOrientationDegrees(), 3),
        "fp": fp.GetFPID().GetLibItemName().wx_str() if hasattr(fp.GetFPID().GetLibItemName(), "wx_str") else str(fp.GetFPID().GetLibItemName()),
    }
    if ref in ("J101", "J1300", "J1350", "J350", "J650", "J670", "J1000", "J1100"):
        pads = []
        for pad in fp.Pads():
            p = pad.GetPosition()
            pads.append({
                "num": pad.GetNumber(),
                "net": pad.GetNetname(),
                "x": mm(p.x),
                "y": mm(p.y),
                "shape": str(pad.GetShape()),
            })
        item["pads"] = pads
    rows.append(item)

json.dump(rows, open(OUT, "w"), indent=1)
j = next(r for r in rows if r["ref"] == "J101")
print("J101", {k: j[k] for k in j if k != "pads"}, "npads", len(j["pads"]))
want = {"C01", "C40", "D01", "D40", "G01", "G39", "G40", "H01", "H40", "C35", "C37", "D32"}
for p in j["pads"]:
    if p["num"] in want or p["num"] == "":
        print(p)
print("wrote", OUT)
