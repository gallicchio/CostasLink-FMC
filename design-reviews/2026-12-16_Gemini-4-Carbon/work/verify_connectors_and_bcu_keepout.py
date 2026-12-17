#!/usr/bin/env python3
"""Verify connector datasheets, EasyEDA footprints, KiCad courtyards/silk, B.Cu heights, and ZCU102 UG1182."""
import json
import os
import subprocess
import sys

REPO = "~/pcbs/CostasLink-FMC"
sys.path.insert(0, os.path.join(REPO, "mfg"))
import footprint_check as fc

print("=== 1. CONNECTOR COURTYARDS / DRAWINGS IN KICAD PCB + EASYEDA LAND PATTERNS ===")
B = fc.read_board_full(os.path.join(REPO, "hardware", "CostasLink-FMC.kicad_pcb"))
conn_refs = {"J101", "J350", "J650", "J670", "J1300", "J1350", "J1400", "J1000", "J1020"}

with open(os.path.join(REPO, "hardware", "CostasLink-FMC.kicad_pcb"), encoding="utf-8") as f:
    pcb_text = f.read()

for head, chunk in fc.top_forms(pcb_text):
    if head != "footprint":
        continue
    node = fc.sexp(chunk)[0]
    ref = ""
    for pr in fc.kids(node, "property"):
        if len(pr) > 2 and pr[1] == "Reference":
            ref = pr[2]
    if ref not in conn_refs:
        continue
    at = fc.nums(fc.kid(node, "at"), 3)
    lay = fc.kid(node, "layer")[1]
    print(f"\n--- {ref} ({node[1]}) at={at} layer={lay} ---")
    for g in node:
        if isinstance(g, list) and g and g[0].startswith("fp_"):
            glay = fc.kid(g, "layer")
            glay_s = glay[1] if glay else ""
            if glay_s in ("F.CrtYd", "B.CrtYd", "F.Fab", "B.Fab", "F.SilkS", "B.SilkS"):
                pts = fc._shape_points(g, at, lay) if g[0] != "fp_text" else []
                if pts:
                    xs = [p[0] for p in pts]
                    ys = [p[1] for p in pts]
                    print(f"  {g[0]} {glay_s}: X=[{min(xs):.3f}..{max(xs):.3f}] Y=[{min(ys):.3f}..{max(ys):.3f}]")
                elif g[0] == "fp_text":
                    print(f"  fp_text {glay_s}: {g[1:3]}")

print("\n=== 2. EASYEDA CACHE FOR CONNECTORS ===")
fcache = json.load(open(os.path.join(REPO, "mfg", "jlc_footprint_cache.json")))
jcache = json.load(open(os.path.join(REPO, "tools", "jlc_cache.json")))
for code in ["C2830435", "C381116", "C496551", "C496549", "C42394535", "C32713270"]:
    jc = jcache.get(code, {})
    print(f"\nCode {code}: MPN={jc.get('mpn')} Mfr={jc.get('manufacturer')} Pkg={jc.get('package')} Stock={jc.get('stock')} Price={jc.get('price')}")
    if "describe" in jc or "description" in jc:
        print(f"  desc={jc.get('describe') or jc.get('description')}")
    print(f"  keys={sorted(jc.keys())}")
    if code in fcache:
        lp, _ = fc.land_pattern(code, refresh=False)
        if lp:
            print(f"  EasyEDA pkg={lp['package']} origin={lp['origin']} holes={lp['holes']}")
            for p in lp["pads"]:
                print(f"    pad '{p['number']}': pos=({p['x']:.3f},{p['y']:.3f}) size=({p['w']:.3f}x{p['h']:.3f}) drill={p['drill']:.3f} layer={p['layer']}")

print("\n=== 3. B.Cu PARTS INSIDE CARRIER ZONE (u <= 80 mm, i.e., X <= 105 mm) ===")
for fp in sorted(B["fps"], key=lambda x: x["at"][0]):
    if fp["layer"] == "B.Cu" and fp["at"][0] <= 105.0:
        u = fp["at"][0] - 25.0
        v = 93.75 - fp["at"][1]
        if not fp["short"].startswith(("C_0402", "R_0402")):
            print(f"  {fp['ref']:6s} ({fp['value']:16s}) {fp['short']:45s} X={fp['at'][0]:6.2f} Y={fp['at'][1]:6.2f} (u={u:5.2f}, v={v:5.2f})")

print("\n=== 4. THT PARTS INSIDE CARRIER ZONE (X <= 105 mm) PROTRUDING THROUGH B.Cu ===")
for fp in sorted(B["fps"], key=lambda x: x["at"][0]):
    has_th = any(p["drill"] > 0 and p["type"] != "np_thru_hole" for p in fp["pads"])
    if has_th and fp["at"][0] <= 105.0:
        u = fp["at"][0] - 25.0
        v = 93.75 - fp["at"][1]
        print(f"  {fp['ref']:6s} ({fp['value']:16s}) {fp['short']:45s} X={fp['at'][0]:6.2f} Y={fp['at'][1]:6.2f} (u={u:5.2f}, v={v:5.2f})")

print("\n=== 5. PDFTOTEXT ON END-LAUNCH & SMA DATASHEETS ===")
for pdf in [
    "datasheets/rf/end_launch/amphenol_132322_C42394535.pdf",
    "datasheets/rf/end_launch/batwireless_bwsma-ke-p001_C496550.pdf",
]:
    full = os.path.join(REPO, pdf)
    if os.path.exists(full):
        out = subprocess.run(["pdftotext", "-layout", full, "-"], capture_output=True, text=True)
        print(f"\n--- {pdf} (exit={out.returncode}) ---")
        for ln in out.stdout.splitlines()[:60]:
            if ln.strip():
                print("  " + ln)
