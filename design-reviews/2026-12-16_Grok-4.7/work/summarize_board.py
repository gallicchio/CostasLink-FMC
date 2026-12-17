#!/usr/bin/env python3
"""Summarize board_measure.json into a review scratch file. No KiCad."""
import json
from collections import Counter

SRC = "~/pcbs/CostasLink-FMC/design-reviews/2026-12-16_Grok-4.7/work/extract/board_measure.json"
OUT = "~/pcbs/CostasLink-FMC/design-reviews/2026-12-16_Grok-4.7/work/extract/board_summary.txt"

with open(SRC) as f:
    d = json.load(f)

lines = []
def w(s=""):
    lines.append(s)

w(f"n_fp {d['n_fp']} thickness {d['thickness_mm']} outline_bb {d['outline_bb']}")
w(f"n_edges {len(d['edges'])}")
xs, ys = [], []
for e in d["edges"]:
    w(f"  edge {e}")
    xs += [e["start"][0], e["end"][0]]
    ys += [e["start"][1], e["end"][1]]
w(f"edge endpoints x {min(xs):.4f}..{max(xs):.4f} y {min(ys):.4f}..{max(ys):.4f}")
w(f"span x {max(xs)-min(xs):.4f} y {max(ys)-min(ys):.4f}")
ox, oy = min(xs), min(ys)

def board_xy(at):
    return (round(at[0] - ox, 4), round(at[1] - oy, 4))

# holes and connectors and suspicious tall names
keys = ("MountingHole", "SMA", "Connector", "Jack", "Inductor", "L_", "CP_", "Electrolytic",
        "Header", "Shield", "Can", "Ferrite", "Crystal", "Oscillator")
w("\n=== HOLES AND CONNECTORS ===")
interesting = []
for fp in d["footprints"]:
    name = fp["fp"] + " " + fp["value"] + " " + fp["ref"]
    if fp["ref"].startswith("H") or any(k.lower() in (fp["fp"] + " " + fp["value"]).lower() for k in
                                        ("MountingHole", "SMA", "Connector", "Jack", "Header", "Inductor",
                                         "Electrolytic", "CP_Elec", "Shield", "Can")):
        interesting.append(fp)

for fp in sorted(interesting, key=lambda p: (p["ref"][0], p["at"][0])):
    bx, by = board_xy(fp["at"])
    drills = []
    for p in fp["pads"]:
        if p["drill"][0] or p["drill"][1]:
            drills.append(f"{p['num']}:{p['drill']}/{p['size']}")
    w(f"{fp['ref']:8} {fp['value'][:28]:28} bottom={fp['bottom']} ki({fp['at'][0]:8.3f},{fp['at'][1]:8.3f}) "
      f"bd({bx:8.3f},{by:8.3f}) rot={fp['rot']} fp={fp['fp']}")
    if drills:
        w(f"         drills {drills}")
    if fp["cy_f"] or fp["cy_b"]:
        w(f"         cyF={fp['cy_f']} cyB={fp['cy_b']}")
    if fp["models"]:
        w(f"         models {fp['models']}")
    if fp["props"]:
        w(f"         props {fp['props']}")
    if fp["desc"]:
        w(f"         desc {fp['desc'][:180]}")

w("\n=== BOTTOM PARTS with gbox height-ish or large ===")
# list bottom footprints whose courtyard or gbox is large, in board frame
bottoms = [fp for fp in d["footprints"] if fp["bottom"]]
w(f"bottom count {len(bottoms)} top {d['n_fp']-len(bottoms)}")
# parts whose gbox area is large
def area(box):
    if not box:
        return 0
    return abs((box[2]-box[0]) * (box[3]-box[1]))

large = sorted(d["footprints"], key=lambda p: -area(p["gbox"]))[:40]
w("\n=== 40 largest graphical bboxes ===")
for fp in large:
    bx, by = board_xy(fp["at"])
    box = fp["gbox"]
    if box:
        bboard = (round(box[0]-ox, 2), round(box[1]-oy, 2), round(box[2]-ox, 2), round(box[3]-oy, 2))
    else:
        bboard = None
    w(f"{fp['ref']:8} {'B' if fp['bottom'] else 'F'} bd({bx:7.2f},{by:7.2f}) box={bboard} {fp['value'][:24]} {fp['fp']}")

# bottom parts in x<76.5 (on-carrier region) that are not tiny passives
w("\n=== bottom parts with board-x < 80 whose gbox exceeds 3 mm ===")
for fp in d["footprints"]:
    if not fp["bottom"]:
        continue
    bx, by = board_xy(fp["at"])
    box = fp["gbox"]
    if not box:
        continue
    bw = abs(box[2]-box[0])
    bh = abs(box[3]-box[1])
    if bx < 80 and max(bw, bh) >= 3.0:
        bboard = (round(box[0]-ox, 2), round(box[1]-oy, 2), round(box[2]-ox, 2), round(box[3]-oy, 2))
        w(f"{fp['ref']:8} bd({bx:7.2f},{by:7.2f}) {bw:.2f}x{bh:.2f} box={bboard} {fp['value'][:30]} {fp['fp']}")

w("\n=== ref prefix counts ===")
c = Counter(fp["ref"][:1] for fp in d["footprints"])
w(str(c))

text = "\n".join(lines) + "\n"
with open(OUT, "w") as f:
    f.write(text)
print(text[:8000])
print("\n...\nwrote", OUT, "lines", len(lines))
