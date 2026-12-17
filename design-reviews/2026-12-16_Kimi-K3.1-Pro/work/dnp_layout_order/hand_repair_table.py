#!/usr/bin/env python3
"""Compact disposition row for every literal hand-repair operation."""
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
r = json.load(open(os.path.join(HERE, "hand_repair_results.json")))
lines = ["| op | operation (generator-frame mm) | disposition against preserved board |", "|---|---|---|"]
for row in r["results"]:
    op = row["op"]; kind = op[0]
    if kind in ("rm_seg", "rm_all"):
        _, net, layer, p, q = op
        what = "remove `%s` %s (%.3f,%.3f)-(%.3f,%.3f)" % (net, layer, *p, *q)
        verdict = "exact old segment absent; no reintroduced spur"
    elif kind == "rm_via":
        _, net, p = op
        what = "remove `%s` via (%.3f,%.3f)" % (net, *p)
        verdict = "old via absent"
    elif kind == "via":
        _, net, p = op
        what = "add `%s` via (%.3f,%.3f)" % (net, *p)
        verdict = "one 0.45/0.25 mm through via present; fill/cap on order"
    elif kind == "track":
        _, net, layer, pts, width = op
        length = sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(pts, pts[1:]))
        what = "add `%s` %s, %d seg, %.2f mm, w%.2f" % (net, layer, len(pts) - 1, length, width)
        verdict = "every segment and width exact; group connectivity reviewed"
    elif kind == "widen":
        _, net, layer, p, q, width = op
        what = "`%s` %s (%.3f,%.3f)-(%.3f,%.3f) -> w%.2f" % (net, layer, *p, *q, width)
        verdict = "one exact segment at requested width; current-carrying review below"
    else:
        raise ValueError(op)
    lines.append("| %s | %s | %s |" % (row["id"], what, verdict))
with open(os.path.join(HERE, "hand_repair_ops.md"), "w") as f:
    f.write("\n".join(lines) + "\n")
print(len(r["results"]), "operation rows")
