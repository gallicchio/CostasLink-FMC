#!/usr/bin/env python3
"""Comprehensive audit of:
  - Group A: FMC J101 geometry, VITA 57.1 envelope, carrier pin maps, XDC files, FRU EEPROM binary
  - Section 4.3 & Group D: Every connector footprint, pad/hole/paste, board-edge alignment, SMA wrench pitch, J1400/J350 pinouts
  - Section 4.4: Every DNP component in model, schematic, PCB copper, BOM, and CPL
"""
import csv
import json
import math
import os
import re
import struct
import sys

REPO = "~/pcbs/CostasLink-FMC"
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "gen"))
sys.path.insert(0, os.path.join(REPO, "tools"))

import pcbnew
import build_model
import fmc_pins

c = build_model.build()
board = pcbnew.LoadBoard(os.path.join(REPO, "hardware", "CostasLink-FMC.kicad_pcb"))

def mm(v):
    return v / 1e6

# 1. Board outline (Edge.Cuts)
edge_pts = []
for d in board.GetDrawings():
    if board.GetLayerName(d.GetLayer()) == "Edge.Cuts":
        bb = d.GetBoundingBox()
        edge_pts.append((mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom()), d.GetShapeStr()))
min_x = min(p[0] for p in edge_pts)
min_y = min(p[1] for p in edge_pts)
max_x = max(p[2] for p in edge_pts)
max_y = max(p[3] for p in edge_pts)
print(f"=== 1. BOARD OUTLINE (Edge.Cuts) ===")
print(f"  X: {min_x:.3f} .. {max_x:.3f} mm (width = {max_x - min_x:.3f} mm)")
print(f"  Y: {min_y:.3f} .. {max_y:.3f} mm (height = {max_y - min_y:.3f} mm)")
for p in edge_pts:
    print(f"    seg/shape: ({p[0]:.3f}, {p[1]:.3f}) .. ({p[2]:.3f}, {p[3]:.3f}) {p[4]}")

# Mounting holes / NPTH
print("\n=== 2. MOUNTING HOLES & MECHANICAL FEATURES ===")
for fp in sorted(board.GetFootprints(), key=lambda f: f.GetReference()):
    ref = fp.GetReference()
    if ref.startswith(("H", "MH", "FID", "J")):
        pos = fp.GetPosition()
        layer = board.GetLayerName(fp.GetLayer())
        rot = fp.GetOrientationDegrees()
        lib_id = str(fp.GetFPID().GetUniStringLibId())
        val = fp.GetValue()
        print(f"  {ref:8s} ({val:22s}) lib={lib_id:45s} side={layer:4s} pos=({mm(pos.x):.3f}, {mm(pos.y):.3f}) rot={rot:.1f}")

# Detailed pad dump for all connectors (J*)
print("\n=== 3. DETAILED CONNECTOR PAD / HOLE / PASTE / EDGE AUDIT ===")
for fp in sorted(board.GetFootprints(), key=lambda f: f.GetReference()):
    ref = fp.GetReference()
    if not ref.startswith("J"):
        continue
    pos = fp.GetPosition()
    layer = board.GetLayerName(fp.GetLayer())
    rot = fp.GetOrientationDegrees()
    print(f"\n--- {ref} ({fp.GetValue()}) side={layer} pos=({mm(pos.x):.3f}, {mm(pos.y):.3f}) rot={rot:.1f} ---")
    pads = list(fp.Pads())
    if ref == "J101":
        # Summarize J101 row/col coordinates
        sample = ["C01", "C40", "D01", "D40", "G01", "G02", "G03", "G39", "G40", "H01", "H04", "H05", "H40", "C1", "G2", "H4"]
        pmap = {p.GetNumber(): p for p in pads}
        print(f"  Total pads: {len(pads)}, pad numbers sample: {sorted(pmap.keys())[:12]}")
        paste_cnt = sum(1 for p in pads if p.IsOnLayer(board.GetLayerID("F.Paste")) or p.IsOnLayer(board.GetLayerID("B.Paste")))
        print(f"  Pads with Paste: {paste_cnt}")
        for s in sample:
            if s in pmap:
                p = pmap[s]
                pp = p.GetPosition()
                sz = p.GetSize()
                layers = [board.GetLayerName(lid) for lid in p.GetLayerSet().Seq()]
                print(f"    Pad {s:4s}: pos=({mm(pp.x):.3f}, {mm(pp.y):.3f}) rel_edge=({mm(pp.x)-min_x:.3f}, {mm(pp.y)-min_y:.3f}) size=({mm(sz.x):.3f}x{mm(sz.y):.3f}) net={p.GetNetname()} layers={layers}")
        for p in pads:
            if p.GetNumber() not in pmap or p.GetDrillSize().x > 0:
                pp, dr = p.GetPosition(), p.GetDrillSize()
                print(f"    NPTH/TH '{p.GetNumber()}': pos=({mm(pp.x):.3f}, {mm(pp.y):.3f}) drill=({mm(dr.x):.3f}x{mm(dr.y):.3f})")
        c1_key = "C01" if "C01" in pmap else "C1"
        c2_key = "C02" if "C02" in pmap else "C2"
        d1_key = "D01" if "D01" in pmap else "D1"
        h1_key = "H01" if "H01" in pmap else "H1"
        c1 = pmap[c1_key].GetPosition()
        c2 = pmap[c2_key].GetPosition()
        d1 = pmap[d1_key].GetPosition()
        h1 = pmap[h1_key].GetPosition()
        print(f"  C1->C2 dx={mm(c2.x-c1.x):.4f} dy={mm(c2.y-c1.y):.4f}")
        print(f"  C1->D1 dx={mm(d1.x-c1.x):.4f} dy={mm(d1.y-c1.y):.4f}")
        print(f"  C1->H1 dx={mm(h1.x-c1.x):.4f} dy={mm(h1.y-c1.y):.4f}")
    else:
        for p in pads:
            pp = p.GetPosition()
            sz = p.GetSize()
            dr = p.GetDrillSize()
            layers = [board.GetLayerName(lid) for lid in p.GetLayerSet().Seq()]
            attr = p.GetAttribute()
            print(f"    Pad '{p.GetNumber()}': pos=({mm(pp.x):.3f}, {mm(pp.y):.3f}) size=({mm(sz.x):.3f}x{mm(sz.y):.3f}) drill=({mm(dr.x):.3f}x{mm(dr.y):.3f}) attr={attr} net={p.GetNetname()} layers={layers}")

# Check SMA center-to-center spacing for all SMAs
print("\n=== 4. SMA-TO-SMA CENTER-TO-CENTER SPACING (WRENCH CLEARANCE) ===")
smas = []
for fp in board.GetFootprints():
    ref = fp.GetReference()
    if ref.startswith("J") and ref not in ("J101", "J350", "J1400"):
        pos = fp.GetPosition()
        smas.append((ref, fp.GetValue(), mm(pos.x), mm(pos.y)))
smas.sort(key=lambda x: (x[2], x[3]))
for i in range(len(smas)):
    for j in range(i + 1, len(smas)):
        dx = smas[i][2] - smas[j][2]
        dy = smas[i][3] - smas[j][3]
        d = math.hypot(dx, dy)
        if d < 20.0:
            print(f"  {smas[i][0]:6s} ({smas[i][2]:.2f},{smas[i][3]:.2f}) <-> {smas[j][0]:6s} ({smas[j][2]:.2f},{smas[j][3]:.2f}) : dist = {d:.3f} mm (dx={abs(dx):.2f}, dy={abs(dy):.2f})")

# Check B.Cu components (carrier-facing side!)
print("\n=== 5. ALL COMPONENTS ON B.Cu (CARRIER-FACING SIDE IN VITA 57.1!) ===")
b_fps = [fp for fp in board.GetFootprints() if board.GetLayerName(fp.GetLayer()) == "B.Cu"]
print(f"  Total footprints on B.Cu: {len(b_fps)}")
by_lib = {}
for fp in b_fps:
    lid = str(fp.GetFPID().GetUniStringLibId())
    by_lib.setdefault(lid, []).append((fp.GetReference(), fp.GetValue(), mm(fp.GetPosition().x), mm(fp.GetPosition().y)))
for lid, items in sorted(by_lib.items()):
    print(f"  {lid:55s}: {len(items):3d} parts, e.g. {items[:5]}")

# 6. DNP components audit
print("\n=== 6. ALL DNP COMPONENTS IN MODEL, PCB, BOM, AND CPL ===")
dnp_refs = sorted([r for r, inst in c.parts.items() if inst.dnp])
print(f"  Model DNP parts ({len(dnp_refs)}): {dnp_refs}")
fp_by_ref = {fp.GetReference(): fp for fp in board.GetFootprints()}
bom_refs = set()
with open(os.path.join(REPO, "mfg", "release", "CostasLink-FMC_revB_bom.csv")) as f:
    for row in csv.DictReader(f):
        for r in row["Designator"].split(","):
            bom_refs.add(r.strip())
cpl_refs = set()
with open(os.path.join(REPO, "mfg", "release", "CostasLink-FMC_revB_cpl.csv")) as f:
    for row in csv.DictReader(f):
        cpl_refs.add(row["Designator"].strip())

for r in dnp_refs:
    inst = c.parts[r]
    fp = fp_by_ref.get(r)
    pos = fp.GetPosition() if fp else None
    side = board.GetLayerName(fp.GetLayer()) if fp else None
    in_bom = r in bom_refs
    in_cpl = r in cpl_refs
    pads_info = [(p.GetNumber(), p.GetNetname(), round(mm(p.GetPosition().x), 3), round(mm(p.GetPosition().y), 3)) for p in fp.Pads()] if fp else []
    print(f"  {r:6s} val={inst.value or inst.type.value:8s} side={side} pos=({mm(pos.x):.3f},{mm(pos.y):.3f}) in_BOM={in_bom} in_CPL={in_cpl} dnp_attr={bool(fp.GetAttributes() & pcbnew.FP_DNP) if fp else None} pads={pads_info}")

# 7. FRU EEPROM Binary Audit
print("\n=== 7. FRU EEPROM BINARY AUDIT (hardware/fru/CostasLink-FMC_fru.bin) ===")
fru = open(os.path.join(REPO, "hardware", "fru", "CostasLink-FMC_fru.bin"), "rb").read()
print(f"  Size: {len(fru)} bytes")
hdr = fru[:8]
print(f"  Common Header: {[hex(b) for b in hdr]} sum_mod256={sum(hdr) & 0xFF}")
ia_off, ch_off, ba_off, pa_off, mr_off = hdr[1]*8, hdr[2]*8, hdr[3]*8, hdr[4]*8, hdr[5]*8
if ba_off:
    ba_len = fru[ba_off + 1] * 8
    ba = fru[ba_off:ba_off + ba_len]
    print(f"  Board Area: offset={ba_off}, len={ba_len}, sum_mod256={sum(ba) & 0xFF}")
if mr_off:
    idx = mr_off
    rec_num = 0
    while idx < len(fru):
        rtype, eol_ver, rlen, rck, hck = fru[idx:idx+5]
        hsum = (rtype + eol_ver + rlen + rck + hck) & 0xFF
        payload = fru[idx+5:idx+5+rlen]
        dsum = (sum(payload) + rck) & 0xFF
        eol = bool(eol_ver & 0x80)
        print(f"  MultiRecord #{rec_num}: type=0x{rtype:02X} ver={eol_ver & 0x0F} eol={eol} len={rlen} hdr_sum={hsum} data_sum={dsum}")
        if rtype == 0x02:  # DC Load
            out_num = payload[0] & 0x0F
            nom_mv = struct.unpack_from("<H", payload, 1)[0] * 10
            min_mv = struct.unpack_from("<H", payload, 3)[0] * 10
            max_mv = struct.unpack_from("<H", payload, 5)[0] * 10
            rip_mv = struct.unpack_from("<H", payload, 7)[0]
            min_ma = struct.unpack_from("<H", payload, 9)[0] * 10
            max_ma = struct.unpack_from("<H", payload, 11)[0] * 10
            print(f"    DC Load output #{out_num}: nom={nom_mv} mV, min={min_mv} mV, max={max_mv} mV, ripple={rip_mv} mV, min_I={min_ma} mA, max_I={max_ma} mA")
        elif rtype == 0xFA:  # OEM (VITA 57.1)
            mfg_id = payload[0] | (payload[1] << 8) | (payload[2] << 16)
            subtype = payload[3] >> 4
            ver = payload[3] & 0x0F
            print(f"    OEM mfg_id=0x{mfg_id:06X} (expect 0x0012A2 VITA) subtype={subtype} ver={ver} bytes={[hex(x) for x in payload[4:]]}")
        idx += 5 + rlen
        rec_num += 1
        if eol:
            break

# 8. Carrier XDC & Clock-Capable Pin Audit
print("\n=== 8. CARRIER CLOCK & BANK AUDIT (fmc_carriers.json + XDCs) ===")
carriers = json.load(open(os.path.join(REPO, "build", "fmc_carriers.json")))
for site, sdata in carriers.items():
    print(f"\n  Site: {site} (family={sdata.get('family')}, vadj={sdata.get('vadj')})")
    for fpin in ("CLK0_M2C_P", "CLK0_M2C_N", "CLK1_M2C_P", "CLK1_M2C_N", "LA00_P", "LA01_P", "LA17_P", "LA18_P"):
        pinfo = sdata["pins"].get(fpin)
        print(f"    {fpin:12s}: {pinfo}")
