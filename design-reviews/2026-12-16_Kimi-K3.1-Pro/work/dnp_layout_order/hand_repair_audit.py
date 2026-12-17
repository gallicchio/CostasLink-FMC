#!/usr/bin/env python3
"""Literal hand_repair.py operation accounting against a board snapshot; no pcbnew or project writes."""
import ast
import collections
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "project"))
sys.path.insert(0, os.path.join(ROOT, "sim", "aslaid"))
import geom as G

GROUPS = ["TADJ", "U640", "KNOT", "C1000", "STUBS", "SPURS", "RETURN", "FEEDERS"]
EPS = 0.0021


def close(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1]) <= EPS


def main():
    source = ast.parse(open(os.path.join(ROOT, "tools", "hand_repair.py")).read())
    arrays = {}
    for node in source.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name in GROUPS:
                arrays[name] = ast.literal_eval(node.value)
    board = G.load(os.path.join(HERE, "board_snapshot.kicad_pcb"))
    segs = board["seg"]
    vias = board["via"]

    def matching(net, layer, p, q):
        return [s for s in segs if s[6] == net and s[5] == layer and
                ((close(s[:2], p) and close(s[2:4], q)) or (close(s[:2], q) and close(s[2:4], p)))]

    def vmatching(net, p):
        return [v for v in vias if v[4] == net and close(v[:2], p)]

    results = []
    for group in GROUPS:
        for i, op in enumerate(arrays[group], 1):
            kind = op[0]
            matches = []
            expected = 1
            if kind in ("rm_seg", "rm_all", "widen"):
                _, net, layer, p, q, *rest = op
                matches = matching(net, layer, p, q)
                ok = bool(matches) if kind == "widen" else not matches
                if kind == "widen":
                    ok = len(matches) == 1 and abs(matches[0][4] - rest[0]) <= 0.0001
            elif kind == "rm_via":
                _, net, p = op
                matches = vmatching(net, p)
                ok = not matches
            elif kind == "via":
                _, net, p = op
                matches = vmatching(net, p)
                ok = len(matches) == 1 and abs(matches[0][2] - 0.45) < 0.0001 and abs(matches[0][3] - 0.25) < 0.0001
            elif kind == "track":
                _, net, layer, pts, width = op
                expected = len(pts) - 1
                found = [matching(net, layer, p, q) for p, q in zip(pts, pts[1:])]
                matches = [m[0] if len(m) == 1 else m for m in found]
                ok = all(len(m) == 1 and abs(m[0][4] - width) <= 0.0001 for m in found)
            else:
                raise ValueError(op)
            results.append({"id": "%s.%d" % (group, i), "group": group, "op": op,
                            "expected_pieces": expected, "ok": ok,
                            "actual_pieces": len(matches),
                            "actual_widths": sorted({round(m[4], 4) for m in matches if isinstance(m, tuple) and len(m) == 7})})
    bad = [r for r in results if not r["ok"]]
    for group in GROUPS:
        rr = [r for r in results if r["group"] == group]
        print(group, len(rr), "operations", sum(r["expected_pieces"] for r in rr if r["op"][0] in ("track", "via")),
              "added pieces", len([r for r in rr if not r["ok"]]), "mismatches")
    for r in bad:
        print("MISMATCH", r["id"], r["op"], "matches", r["actual_pieces"], "widths", r["actual_widths"])
    summary = {"operations": len(results), "mismatches": len(bad),
               "by_group": {g: dict(collections.Counter(r["op"][0] for r in results if r["group"] == g)) for g in GROUPS},
               "results": results}
    with open(os.path.join(HERE, "hand_repair_results.json"), "w") as f:
        json.dump(summary, f, indent=1)


if __name__ == "__main__":
    main()
