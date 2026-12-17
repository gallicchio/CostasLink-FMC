#!/usr/bin/env python3
"""DNP pad topology, repaired-signal connectivity and pulse-return measurements."""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "project"))
sys.path[:0] = [os.path.join(ROOT, "sim", "aslaid"), os.path.join(ROOT, "tools"), os.path.join(ROOT, "gen")]
import geom as G
import fastpath_lengths as F
import netclass as NC

DNP = ["C775", "C860", "C861", "C862", "C870", "C871", "C872"]
REPAIRED = ["U790_TADJ", "CLKIN1_P", "CLK_SEL_B", "VAC_REF", "IN4_D", "MAST_RX_EN", "EXP_RST_N", "LD_RX", "LD_TX",
            "MOSI", "ADC_D4", "ADC_D5", "ADC_D7", "SIG_BAR3"]


def main():
    b = G.load(os.path.join(HERE, "board_snapshot.kicad_pcb"))
    result = {"dnp": {}, "repaired": {}, "pulse_vias": []}
    for ref in DNP:
        rows = []
        for p in [p for p in b["pad"] if p["ref"] == ref]:
            row = {"pad": p["num"], "net": p["net"], "x": p["x"], "y": p["y"]}
            if p["net"] == "GND":
                row["nearest_ground_via"] = min(math.hypot(p["x"] - v[0], p["y"] - v[1]) for v in b["via"] if v[4] == "GND")
            else:
                adj, pads, chain, total = F._graph(b, p["net"])
                hub = ("P", ref, p["num"])
                dist = F._walk(adj, hub)
                others = sorted((v[0], v[1], q) for q, v in dist.items() if q[0] == "P" and q != hub)
                row["degree"] = len(adj[hub])
                row["nearest_other_pad"] = {"mm": others[0][0], "ps": others[0][1], "pad": others[0][2]}
            rows.append(row)
        result["dnp"][ref] = rows
    for net in REPAIRED:
        adj, pads, chain, total = F._graph(b, net)
        seen, groups = set(), []
        for p in pads:
            if p in seen:
                continue
            stack, group = [p], []
            seen.add(p)
            while stack:
                u = stack.pop()
                if u[0] == "P":
                    group.append(u[1] + "." + u[2])
                for edge in adj[u]:
                    v = edge[0]
                    if v not in seen:
                        seen.add(v)
                        stack.append(v)
            groups.append(sorted(group))
        dangling = [u for u, edges in adj.items() if u[0].endswith(".Cu") and len(edges) == 1]
        result["repaired"][net] = {"total_mm": total, "pad_components": groups, "dangling_track_ends": dangling}
    grounds = [v[:2] for v in b["via"] if v[4] == "GND"]
    for v in b["via"]:
        if v[4] not in NC.PULSE_NETS:
            continue
        d = min(math.hypot(v[0] - x, v[1] - y) for x, y in grounds)
        result["pulse_vias"].append({"net": v[4], "x": v[0], "y": v[1], "nearest_ground_mm": d,
                                    "round_trip_ps_at_7p1": 2 * d * 7.1})
    result["pulse_vias"].sort(key=lambda r: -r["nearest_ground_mm"])
    with open(os.path.join(HERE, "topology_results.json"), "w") as f:
        json.dump(result, f, indent=1)
    print("DNP refs", len(result["dnp"]), "repaired nets", len(result["repaired"]), "pulse vias", len(result["pulse_vias"]))
    print("repaired net problems", {n: r for n, r in result["repaired"].items()
                                    if len(r["pad_components"]) != 1 or r["dangling_track_ends"]})


if __name__ == "__main__":
    main()
