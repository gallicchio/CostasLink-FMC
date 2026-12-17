#!/usr/bin/env python3
"""List same-net, same-layer pour-island intersections on the exact reviewed board."""
import json
import os
import sys
from shapely.geometry import Polygon

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "project"))
sys.path.insert(0, os.path.join(ROOT, "sim", "aslaid"))
import geom as G

board = os.path.join(os.path.dirname(__file__), "board_f66d640.kicad_pcb")
B = G.load(board)
rows = []
for key, polygons in sorted(B["fill"].items()):
    shapes = [Polygon(p).buffer(0) for p in polygons]
    for i in range(len(shapes)):
        for j in range(i + 1, len(shapes)):
            intersection = shapes[i].intersection(shapes[j])
            if not intersection.is_empty:
                rows.append(dict(layer=key[0], net=key[1], islands=[i, j],
                                 area_mm2=intersection.area, geometry=intersection.geom_type,
                                 bounds=intersection.bounds))
result = dict(pour_groups=len(B["fill"]), islands=sum(map(len, B["fill"].values())),
              intersecting_pairs=rows)
with open(os.path.join(os.path.dirname(__file__), "island_audit.json"), "w") as f:
    json.dump(result, f, indent=1)
print(json.dumps(result, indent=1))
