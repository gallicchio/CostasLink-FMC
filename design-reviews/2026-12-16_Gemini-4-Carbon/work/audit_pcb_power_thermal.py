#!/usr/bin/env python3
"""Comprehensive PCB Stackup, Return-Path, Decoupling, Power-Budget, Thermal, and Testability Audit
(Groups E1-E6 and G1-G4).
"""
import collections
import json
import math
import os
import subprocess
import sys
import numpy as np

WORK = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(WORK, "..", "project"))
sys.path.insert(0, os.path.join(ROOT, "gen"))
sys.path.insert(0, os.path.join(ROOT, "sim"))
sys.path.insert(0, os.path.join(ROOT, "sim", "aslaid"))
sys.path.insert(0, os.path.join(ROOT, "mfg"))
os.chdir(ROOT)

import build_model
import geom as G
import netclass as NC
import stack as ST
import footprint_check as FC

print("=================================================================")
print("1. POWER TREE & REGULATOR BUDGET (TYPICAL + WORST-CASE ANALYSIS)")
print("=================================================================")
c = build_model.build()
tree = c.tree(build_model.PENDING_LOADS)

# Print every rail in c.rails and c.regs
print(f"Total rails={len(c.rails)}, regulators={len(c.regs)}")
for rail, r in sorted(c.rails.items()):
    reg = c.regs.get(rail)
    t = tree.get(rail, {})
    tot = t.get("total", 0.0)
    direct = t.get("direct", [])
    children = t.get("children", [])
    if reg:
        imax = reg.get("imax")
        pct = f"{100.0*tot/imax:5.1f}%" if imax else "  n/a "
        print(f"  {rail:12s} nom={r.nom:+6.2f}V  src={reg['ref']:5s} ({reg['kind']:8s} from {reg['parent']:8s}) "
              f"I_typ={tot:7.1f} mA  I_max_reg={str(imax):>6s} mA ({pct})")
    else:
        print(f"  {rail:12s} nom={r.nom:+6.2f}V  src=INPUT RAIL                         I_typ={tot:7.1f} mA")
    for ref, sname, ma in sorted(direct):
        part_name = c.parts[ref].type.name if ref in c.parts else "?"
        print(f"      load: {ref:6s} ({part_name:14s}) .{sname:8s} = {ma:6.2f} mA")

# Check per-rail decoupling caps and distances on PCB!
print("\n=================================================================")
print("2. DECOUPLING CAPACITOR DISTANCE & LAYER AUDIT (ALL ACTIVE ICS)")
print("=================================================================")
B = G.load()
bi = json.load(open(os.path.join(ROOT, "build", "board_input.json")))["parts"]

# Group capacitor pads by rail (where the OTHER pad of the 2-pin C is GND or a complementary rail)
cap_pads_by_net = collections.defaultdict(list)
pads_by_ref = collections.defaultdict(list)
for p in B["pad"]:
    pads_by_ref[p["ref"]].append(p)

for ref, plist in pads_by_ref.items():
    if not ref.startswith("C") or bi.get(ref, {}).get("dnp", False):
        continue
    nets = {p["net"] for p in plist}
    if "GND" in nets and len(plist) == 2:
        for p in plist:
            if p["net"] != "GND":
                lay = "F.Cu" if "F.Cu" in p["layers"] else ("B.Cu" if "B.Cu" in p["layers"] else ",".join(p["layers"]))
                cap_pads_by_net[p["net"]].append((ref, p["x"], p["y"], lay, bi.get(ref, {}).get("value", "?")))

sup_nets = set(c.rails.keys()) | set(c.derived.keys())
far_bypasses = []
opp_side_bypasses = []
for ref in sorted(pads_by_ref.keys()):
    if not (ref.startswith("U") or ref.startswith("Y")):
        continue
    if bi.get(ref, {}).get("dnp", False):
        continue
    for p in pads_by_ref[ref]:
        n = p["net"]
        if n not in sup_nets or n == "GND":
            continue
        ic_lay = "F.Cu" if "F.Cu" in p["layers"] else ("B.Cu" if "B.Cu" in p["layers"] else "THT")
        cands = cap_pads_by_net.get(n, [])
        if not cands:
            far_bypasses.append((999.0, ref, p["num"], n, ic_lay, "NONE", "NONE", ""))
            continue
        # Nearest overall and nearest same-layer
        dists = sorted((math.hypot(cx - p["x"], cy - p["y"]), cref, clay, cval) for cref, cx, cy, clay, cval in cands)
        d_min, cref_min, clay_min, cval_min = dists[0]
        same = [x for x in dists if x[2] == ic_lay]
        d_same = same[0][0] if same else 999.0
        if d_min > 3.5:
            far_bypasses.append((d_min, ref, p["num"], n, ic_lay, cref_min, clay_min, cval_min))
        elif clay_min != ic_lay and d_same > 4.0:
            opp_side_bypasses.append((d_min, d_same, ref, p["num"], n, ic_lay, cref_min, clay_min, cval_min))

print(f"Supply pins with nearest bypass cap > 3.5 mm: {len(far_bypasses)}")
for d_min, ref, pnum, n, ic_lay, cref, clay, cval in sorted(far_bypasses, reverse=True):
    print(f"  {ref:6s}.{pnum:3s} ({bi[ref]['value']:14s} on {ic_lay}) net={n:12s} -> nearest {cref} ({cval}) on {clay} at {d_min:.2f} mm")

print(f"\nSupply pins whose local bypass cap is on opposite PCB side (same-side > 4.0 mm): {len(opp_side_bypasses)}")
for d_min, d_same, ref, pnum, n, ic_lay, cref, clay, cval in sorted(opp_side_bypasses, reverse=True):
    print(f"  {ref:6s}.{pnum:3s} ({bi[ref]['value']:14s} on {ic_lay}) net={n:12s} -> {cref} ({cval}) on {clay} at {d_min:.2f} mm (nearest {ic_lay}: {d_same:.1f} mm)")

print("\n=================================================================")
print("3. 8-LAYER STACKUP, SIGNAL LAYERS, IN5/IN4 SPLITS & RETURN VIAS")
print("=================================================================")
# Track lengths by layer and class
len_by_layer = collections.defaultdict(float)
fast_len_by_layer = collections.defaultdict(float)
rf_len_by_layer = collections.defaultdict(float)
in5_fast_nets = collections.defaultdict(float)
in4_sig_nets = collections.defaultdict(float)

for x0, y0, x1, y1, w, lay, net in B["seg"]:
    L = math.hypot(x1 - x0, y1 - y0)
    len_by_layer[lay] += L
    if net in NC.RF_NETS:
        rf_len_by_layer[lay] += L
    if NC.is_fast(net) or net in NC.PULSE_NETS or net in NC.REF_NETS or net.startswith("ADC_"):
        fast_len_by_layer[lay] += L
        if lay == "In5.Cu":
            in5_fast_nets[net] += L
    if lay == "In4.Cu" and net not in sup_nets and net != "GND":
        in4_sig_nets[net] += L

print("Total routed track length by layer (mm):")
for lay in ST.COPPER:
    print(f"  {lay:8s}: total={len_by_layer[lay]:8.1f} mm | RF={rf_len_by_layer[lay]:6.1f} mm | fast/LVDS/clk/ADC={fast_len_by_layer[lay]:7.1f} mm")

print(f"\nNon-supply signal nets routed on In4.Cu (power layer): {len(in4_sig_nets)}")
for n, L in sorted(in4_sig_nets.items(), key=lambda x: -x[1])[:20]:
    print(f"  {n:16s}: {L:.2f} mm on In4.Cu")

print(f"\nFast / LVDS / clock / ADC nets routed on In5.Cu (adjacent to In4.Cu power splits!): {len(in5_fast_nets)}")
for n, L in sorted(in5_fast_nets.items(), key=lambda x: -x[1])[:25]:
    print(f"  {n:16s}: {L:.2f} mm on In5.Cu")

# Check on In5.Cu: how much of In5.Cu fast-net length sits over non-GND on In4.Cu (either a supply rail or an inter-pour gap)!
in4_gnd_polys = B["fill"].get(("In4.Cu", "GND"), [])
in4_all_polys = [(n, polys) for (l, n), polys in B["fill"].items() if l == "In4.Cu"]
in5_pts = []
in5_meta = []
for x0, y0, x1, y1, w, lay, net in B["seg"]:
    if lay == "In5.Cu" and net in in5_fast_nets:
        L = math.hypot(x1 - x0, y1 - y0)
        if L > 0.05:
            mx, my = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
            in5_pts.append((mx, my))
            in5_meta.append((net, L, mx, my))
if in5_pts:
    pts_arr = np.array(in5_pts)
    over_gnd = G.inside(pts_arr, in4_gnd_polys) if in4_gnd_polys else np.zeros(len(pts_arr), bool)
    over_any = np.zeros(len(pts_arr), bool)
    for n, polys in in4_all_polys:
        over_any |= G.inside(pts_arr, polys)
    len_tot = sum(m[1] for m in in5_meta)
    len_gnd = sum(m[1] for m, og in zip(in5_meta, over_gnd) if og)
    len_sup = sum(m[1] for m, og, oa in zip(in5_meta, over_gnd, over_any) if (not og and oa))
    len_void = sum(m[1] for m, oa in zip(in5_meta, over_any) if not oa)
    print(f"\nIn5.Cu fast-signal upper-reference (In4.Cu) breakdown across {len_tot:.1f} mm:")
    print(f"  Over In4.Cu GND fill   : {len_gnd:7.1f} mm ({100*len_gnd/len_tot:.1f}%)")
    print(f"  Over In4.Cu supply rail: {len_sup:7.1f} mm ({100*len_sup/len_tot:.1f}%)")
    print(f"  Over In4.Cu void / gap : {len_void:7.1f} mm ({100*len_void/len_tot:.1f}%)")

# Check RF_NETS over In1.Cu!
in1_gnd_polys = B["fill"].get(("In1.Cu", "GND"), [])
rf_void_segs = []
for x0, y0, x1, y1, w, lay, net in B["seg"]:
    if net in NC.RF_NETS:
        mx, my = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
        ok = bool(G.inside(np.array([[mx, my]]), in1_gnd_polys)[0])
        if not ok:
            rf_void_segs.append((net, lay, w, mx, my, math.hypot(x1 - x0, y1 - y0)))
print(f"\nRF_NETS track segments whose midpoint has NO In1.Cu GND beneath: {len(rf_void_segs)}")
for net, lay, w, mx, my, L in rf_void_segs[:20]:
    print(f"  {net:12s} ({lay}, w={w:.2f}mm, L={L:.2f}mm) at ({mx:.2f}, {my:.2f})")

# Signal via to nearest GND via distance!
gnd_vias = np.array([(v[0], v[1]) for v in B["via"] if v[4] == "GND"] +
                    [(p["x"], p["y"]) for p in B["pad"] if p["net"] == "GND" and p["drill"] > 0])
sig_via_dists = []
fast_via_dists = []
for v in B["via"]:
    vx, vy, drill, size = v[0], v[1], v[2], v[3]
    net = v[4]
    if net == "GND" or not net:
        continue
    d = float(np.sqrt(((gnd_vias - (vx, vy)) ** 2).sum(1)).min())
    sig_via_dists.append((d, net, vx, vy))
    if NC.is_fast(net) or net in NC.PULSE_NETS or net in NC.REF_NETS or net.startswith("ADC_"):
        fast_via_dists.append((d, net, vx, vy))
    if net in NC.RF_NETS:
        print(f"  WARNING: RF net {net} has a signal via at ({vx:.2f}, {vy:.2f})!")

d_all = [x[0] for x in sig_via_dists]
d_fast = [x[0] for x in fast_via_dists]
print(f"\nTotal vias: {len(B['via'])} (GND vias={sum(1 for v in B['via'] if v[4]=='GND')}, non-GND vias={len(sig_via_dists)}, fast/LVDS/clk/ADC vias={len(fast_via_dists)})")
print(f"All signal/rail vias -> nearest GND via: median={np.median(d_all):.2f} mm, p95={np.percentile(d_all,95):.2f} mm, max={max(d_all):.2f} mm")
print(f"Fast/LVDS/clk/ADC vias -> nearest GND via: median={np.median(d_fast):.2f} mm, p95={np.percentile(d_fast,95):.2f} mm, max={max(d_fast):.2f} mm")
for d, net, vx, vy in sorted(fast_via_dists, reverse=True)[:15]:
    print(f"  farthest fast via: {net:16s} at ({vx:6.2f}, {vy:5.2f}) -> nearest GND via {d:.2f} mm")

print("\n=================================================================")
print("4. THERMAL SIMULATION & TESTABILITY (TP*) AUDIT")
print("=================================================================")
out_th_12 = subprocess.check_output(["python3", "sim/thermal.py", "--list"], text=True)
print("--- sim/thermal.py --list (12V default) ---")
print(out_th_12)
out_th_15 = subprocess.check_output(["python3", "sim/thermal.py", "--jack", "15"], text=True)
print("--- sim/thermal.py --jack 15 ---")
print(out_th_15)

# List all TP* footprints on the PCB
tps = []
for p in B["pad"]:
    if p["ref"].startswith("TP"):
        lay = "F.Cu" if "F.Cu" in p["layers"] else ("B.Cu" if "B.Cu" in p["layers"] else ",".join(p["layers"]))
        tps.append((p["ref"], p["net"], p["x"], p["y"], p["sx"], p["sy"], lay))
print(f"Total TP* test points on PCB: {len(tps)}")
tp_nets = {t[1] for t in tps}
for ref, net, x, y, sx, sy, lay in sorted(tps, key=lambda z: int(z[0][2:]) if z[0][2:].isdigit() else 9999):
    print(f"  {ref:6s}: net={net:16s} at ({x:6.2f}, {y:5.2f}) size={sx:.2f}x{sy:.2f}mm on {lay}")
missing_rail_tps = sorted(set(c.rails.keys()) - tp_nets)
print(f"Power rails WITHOUT a dedicated TP* pad: {missing_rail_tps}")
