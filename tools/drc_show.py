#!/usr/bin/env python3
"""The last DRC report (build/drc/drc.json, tools/drc.py) in short lines, places in the board's own coordinates.

    python3 tools/drc_show.py [type,type to leave out]
"""
import collections
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
d = json.load(open(os.path.join(ROOT, "build", "drc", "drc.json")))
skip = set(sys.argv[1].split(",")) if len(sys.argv) > 1 else set()
print(dict(collections.Counter("%s (%s)" % (v["type"], v["severity"]) for v in d["violations"])), "unconnected:", len(d.get("unconnected_items", [])))
rows = [v for v in d["violations"] + d.get("unconnected_items", []) if v["type"] not in skip]
for v in rows[:60]:
    print(v["type"], v["description"][-60:], [(i["description"][:62], round(i["pos"]["x"] - 25, 2), round(i["pos"]["y"] - 25, 2)) for i in v["items"]])
if len(rows) > 60:
    print("... and %d more" % (len(rows) - 60))
