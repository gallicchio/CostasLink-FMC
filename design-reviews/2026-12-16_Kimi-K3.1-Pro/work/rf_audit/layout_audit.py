#!/usr/bin/env python3
"""Read-only measurements of the shipped RF copper for the independent audit."""
import json
import math
import os
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2] / "project"
os.chdir(ROOT)
sys.path.insert(0, str(ROOT / "sim/aslaid"))
sys.path.insert(0, str(ROOT / "gen"))
import geom as G
import extract as X
import gates as GT
import netclass as NC

OUT = Path(__file__).with_name("layout_audit.json")
B = X.board()
RF = set(NC.RF_NETS) - set(NC.PULSE_NETS)
LAMBDA20 = 299.792458 / 5.8 / math.sqrt(3.325) / 20
byref = defaultdict(list)
for p in B["pad"]:
    byref[p["ref"]].append(p)


def track_distance(ref, num, target):
    net = next(p["net"] for p in byref[ref] if p["num"] == num and p["net"] in RF)
    adj, padname = GT.graph(net)
    source = ("PAD", ref, num)
    dest = ("PAD", target.split(".")[0], target.split(".")[1])
    if source not in adj or dest not in adj:
        return None
    return GT.dist(adj, source).get(dest)


def nearest_gnd_via(p):
    gv = B["gnd_vias"]
    d = float(np.sqrt(((gv - (p["x"], p["y"])) ** 2).sum(1)).min())
    edge = d - 0.5 * max(p["sx"], p["sy"])
    L, why = X.gnd_return_L(p)
    return {"centre_mm": d, "edge_mm": edge, "return_nH": L * 1e9, "return_model": why}


def main():
    out = {"lambda20_mm": LAMBDA20, "rf_net_count": len(RF)}
    targets = [
        ("L811", "U810.2"), ("L831", "U830.2"), ("L761", "U760.2"), ("C774", "U770.2"),
        ("C775", "U770.8"), ("L810", "U810.8"), ("L830", "U830.8"), ("L760", "U760.8"),
        ("L770", "U770.8"), ("C1350", "U810.2"), ("C813", "U820.5"), ("C822", "U830.2"),
        ("C833", "T850.1"), ("C850", "U850.22"), ("C851", "U850.21"),
        ("C515", "U850.10"), ("C516", "U850.9"), ("C535", "U740.4"), ("C536", "U740.3"),
        ("L501", "U500.12"), ("L502", "U500.13"), ("L521", "U520.12"), ("L522", "U520.13"),
    ]
    rows = []
    for ref, target in targets:
        candidates = [p for p in byref[ref] if p["net"] in RF]
        if not candidates:
            continue
        target_ref, target_num = target.split(".")
        target_pad = next(q for q in byref[target_ref] if q["num"] == target_num)
        p = next((p for p in candidates if p["net"] == target_pad["net"]), candidates[0])
        rows.append({"part": ref, "pad": p["num"], "net": p["net"], "target": target,
                     "fitted": ref in B["bom"], "track_mm": track_distance(ref, p["num"], target),
                     "centre_distance_mm": math.dist((p["x"], p["y"]), next(
                         (q["x"], q["y"]) for q in byref[target.split('.')[0]] if q["num"] == target.split('.')[1]))})
    out["matching_to_ic"] = rows

    shunts = []
    for ref, pads in sorted(byref.items()):
        if ref[0] not in "CLR":
            continue
        for p in pads:
            if p["net"] not in RF:
                continue
            others = [q for q in pads if q is not p and q["net"] == "GND"]
            for q in others:
                shunts.append({"part": ref, "rf_net": p["net"], "fitted": ref in B["bom"],
                               "ground_pad_xy": [q["x"], q["y"]], **nearest_gnd_via(q)})
    out["rf_shunt_grounds"] = shunts

    chokes = []
    for ref, pads in sorted(byref.items()):
        if not ref.startswith("L"):
            continue
        for p in pads:
            if p["net"] not in RF:
                if p["net"] not in ("MRX_RF", "MTX_RF") or any(q["net"] in RF for q in pads):
                    continue
            for q in pads:
                if q is p or q["net"] in ("GND", p["net"]):
                    continue
                cold = q["net"]
                caps = [c for c in B["pad"] if c["net"] == cold and c["ref"].startswith("C")]
                capd = sorted((math.dist((c["x"], c["y"]), (q["x"], q["y"])), c["ref"]) for c in caps)
                vias = [v for v in B["via"] if v[4] == cold]
                viad = min((math.dist((v[0], v[1]), (q["x"], q["y"])) for v in vias), default=None)
                chokes.append({"part": ref, "rf_net": p["net"], "cold_net": cold, "cold_xy": [q["x"], q["y"]],
                               "nearest_caps_mm": capd[:4], "cold_via_mm": viad})
    out["choke_cold_ends"] = chokes

    line_rows = []
    for s in B["seg"]:
        x0, y0, x1, y1, w, layer, net = s
        if net not in RF:
            continue
        length = math.dist((x0, y0), (x1, y1))
        if length < 0.3:
            continue
        k = max(2, int(length / 0.2))
        t = (np.arange(k) + 0.5) / k
        pts = np.c_[x0 + (x1 - x0) * t, y0 + (y1 - y0) * t]
        refs = X.ref_at(pts, layer)
        under = defaultdict(float)
        for h, rn in refs:
            under[str(rn)] += length / k
        ux, uy = (x1 - x0) / length, (y1 - y0) / length
        rel = B["gnd_vias"] - (x0, y0)
        along, perp = rel @ (ux, uy), rel @ (-uy, ux)
        nearby = (along >= 0) & (along <= length) & (abs(perp) >= 0.35) & (abs(perp) <= 1.6)
        projections = sorted(along[nearby].tolist())
        gaps = [b - a for a, b in zip([0.0] + projections, projections + [length])]
        edges = G.edges(X.fills(layer, "GND"), (pts[:, 0].min() - 2, pts[:, 1].min() - 2,
                                               pts[:, 0].max() + 2, pts[:, 1].max() + 2))
        gaps_to_pour = G.dist_to_edges(pts, edges) - w / 2
        line_rows.append({"net": net, "layer": layer, "xy": [x0, y0, x1, y1], "width_mm": w,
                          "length_mm": length, "under_mm": dict(under),
                          "ground_fraction": under.get("GND", 0.0) / length,
                          "coplanar_gap_max_mm": float(np.max(gaps_to_pour)),
                          "fence_count": len(projections), "max_stitch_gap_mm": max(gaps) if gaps else length})
    out["rf_lines"] = line_rows

    via_rows = []
    for v in B["via"]:
        if v[4] not in RF:
            continue
        d = float(np.sqrt(((B["gnd_vias"] - (v[0], v[1])) ** 2).sum(1)).min())
        via_rows.append({"net": v[4], "xy": v[:2], "nearest_gnd_via_mm": d})
    out["rf_signal_vias"] = via_rows

    launches = {}
    for ref in ("J1300", "J1350"):
        fp = B["fp"][ref]
        pads = [dict(num=p["num"], layers=p["layers"], xy=[p["x"], p["y"]], size=[p["sx"], p["sy"]], net=p["net"])
                for p in byref[ref]]
        sig = next(p for p in byref[ref] if p["num"] == "1")
        h, rn = X.ref_at(np.array([[sig["x"], sig["y"]]]), "F.Cu")[0]
        net = sig["net"]
        segs = [s for s in B["seg"] if s[6] == net and math.dist(s[:2], (fp[0], fp[1])) < 10]
        launches[ref] = {"fp_xy_rot": fp[:3], "pads": pads, "signal_reference": [h, rn], "nearby_segments": segs}
    out["launches"] = launches

    OUT.write_text(json.dumps(out, indent=2))
    print(f"RF nets {len(RF)}; lambda/20 = {LAMBDA20:.3f} mm at 5.8 GHz")
    print("\nMatching/bias part to IC (track; >0.5 mm shunt, >1 mm bias flagged):")
    for r in rows:
        d = r["track_mm"]
        flag = d is None or (d > 0.5 and r["part"] in ("L811", "L831", "L761", "C774", "C775")) or (d is not None and d > 1.0)
        print(f" {'FLAG' if flag else 'ok':4} {r['part']:5} -> {r['target']:8} {r['net']:12} {d if d is not None else 'open'} mm")
    print("\nShunt ground returns (>0.3 mm from pad edge flagged):")
    for r in shunts:
        print(f" {'FLAG' if r['edge_mm'] > 0.3 else 'ok':4} {r['part']:5} {r['rf_net']:12} edge {r['edge_mm']:.3f} mm; model {r['return_nH']:.3f} nH")
    print("\nChoke cold ends:")
    for r in chokes:
        print(f" {r['part']:5} {r['rf_net']:10} -> {r['cold_net']:14} caps {r['nearest_caps_mm'][:2]} via {r['cold_via_mm']}")
    print("\nRF lines without >=90% GND reference, with non-GND reference, or stitching gap > lambda/20 + 0.2 mm:")
    for r in line_rows:
        nongnd = {k: v for k, v in r["under_mm"].items() if k not in ("GND", "None")}
        flag = r["ground_fraction"] < 0.9 or nongnd or (r["length_mm"] > 2 and r["max_stitch_gap_mm"] > LAMBDA20 + 0.2)
        if flag:
            print(f" {r['net']:12} {r['layer']:5} {r['length_mm']:5.2f} mm GND {r['ground_fraction']:.2f} "
                  f"nonGND {nongnd} stitch {r['max_stitch_gap_mm']:.2f} fence {r['fence_count']} xy {r['xy']}")
    print("\nRF signal vias whose nearest ground via exceeds lambda/20:")
    for r in via_rows:
        if r["nearest_gnd_via_mm"] > LAMBDA20:
            print(r)
    print("\nLaunch references and pads:")
    for ref, r in launches.items():
        print(ref, "reference", r["signal_reference"], "fp", r["fp_xy_rot"])
        for p in r["pads"]:
            print(" ", p)


if __name__ == "__main__":
    main()
