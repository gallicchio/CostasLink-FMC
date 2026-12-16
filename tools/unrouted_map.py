#!/usr/bin/env python3
"""Where a routed board's unjoined nets are: KiCad's own ratsnest of what is left, drawn over the parts.

    python3 tools/unrouted_map.py <board.kicad_pcb> [out.png]

Inside KiCad's Python, the board's connectivity gives every unrouted connection (the ratsnest); each is drawn as a
line between its two ends, over the footprints' outlines, and the nets are counted by region (10 mm squares).
"""
import json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import kienv
args = sys.argv[1:]
pcb = os.path.abspath(args[0])
tmp = os.path.join(ROOT, "build", "unrouted_drc.json")
kienv.run_cli(["pcb", "drc", "--format", "json", "--severity-all", "--units", "mm", "-o", tmp, pcb], ok=(0, 5))
d = json.load(open(tmp))
edges = []
for u in d.get("unconnected_items", []):
    it = u["items"]
    if len(it) == 2 and "GND" not in it[0]["description"]:
        net = it[0]["description"].split("[")[1].split("]")[0] if "[" in it[0]["description"] else "?"
        edges.append((net, (it[0]["pos"]["x"], it[0]["pos"]["y"]), (it[1]["pos"]["x"], it[1]["pos"]["y"])))
import re
txt = open(pcb).read()
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.join(ROOT, "gen"))
import floorplan as F                       # the board's own length and width (120 mm until D+2, 168 since)
fig, ax = plt.subplots(figsize=(16 * F.L / 120, 9.5))
ax.add_patch(plt.Rectangle((0, 0), F.L, F.W, fill=False, lw=1, ec="k"))
for net, (x0, y0), (x1, y1) in edges:
    ax.plot([x0, x1], [y0, y1], lw=0.9, color="#d22")
    ax.plot([x0, x1], [y0, y1], "o", ms=2, color="#d22")
place = os.path.join(os.path.dirname(pcb), "placement.json")
if os.path.exists(place):
    for ref, v in json.load(open(place)).items():
        if ref.startswith(("U", "J", "T", "Y")):
            ax.text(v["x"], v["y"], ref, fontsize=5, color="#36c" if v["side"] == "F" else "#888", ha="center")
ax.set_xlim(-1, F.L + 1); ax.set_ylim(F.W + 1, -1); ax.set_aspect("equal")
nets = sorted({e[0] for e in edges})
ax.set_title("%d unrouted connections in %d nets" % (len(edges), len(nets)))
out = args[1] if len(args) > 1 else os.path.join(ROOT, "build", "view", "unrouted.png")
fig.savefig(out, dpi=110, bbox_inches="tight")
print(out, len(edges), "connections,", len(nets), "nets")
