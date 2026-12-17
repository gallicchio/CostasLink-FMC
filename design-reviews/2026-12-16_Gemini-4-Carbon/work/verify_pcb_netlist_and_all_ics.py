#!/usr/bin/env python3
"""Complete PCB pad-vs-netlist parity + active-part datasheet/pinout audit helper."""
import json
import glob
import os
import re
import collections

PROJ = "~/pcbs/CostasLink-FMC/design-reviews/2026-12-16_Gemini-4-Carbon/project"
PCB = os.path.join(PROJ, "hardware/CostasLink-FMC.kicad_pcb")
NET = os.path.join(PROJ, "hardware/checks/netlist.net")
MODEL = "~/pcbs/CostasLink-FMC/build/model.json"
WORK = "~/pcbs/CostasLink-FMC/design-reviews/2026-12-16_Gemini-4-Carbon/work"

# 1. Parse KiCad 10 PCB top-level nets and footprints
pcb_txt = open(PCB).read()
# Top-level net declarations appear near the top before footprints: (net <id> "<name>")
pcb_nets = {}
for m in re.finditer(r'^\t\(net\s+(\d+)\s+"([^"]*)"\)', pcb_txt, re.M):
    pcb_nets[int(m.group(1))] = m.group(2)
print(f"Top-level PCB nets parsed: {len(pcb_nets)}")

# Parse footprints using balanced parens
fps = {}
idx = 0
while True:
    pos = pcb_txt.find("\t(footprint ", idx)
    if pos == -1:
        break
    depth = 0
    i = pos + 1
    in_str = False
    while i < len(pcb_txt):
        ch = pcb_txt[i]
        if ch == '"' and pcb_txt[i-1] != '\\':
            in_str = not in_str
        elif not in_str:
            if ch == '(':
                depth += 1
            elif ch == ')':
                depth -= 1
                if depth == 0:
                    break
        i += 1
    blk = pcb_txt[pos+1:i+1]
    idx = i + 1
    rm = re.search(r'\(property\s+"Reference"\s+"([^"]+)"', blk)
    lm = re.search(r'\(layer\s+"([^"]+)"\)', blk)
    am = re.search(r'\(at\s+([-\d.]+)\s+([-\d.]+)(?:\s+([-\d.]+))?\)', blk)
    fm = re.match(r'\(footprint\s+"([^"]+)"', blk)
    if not rm:
        continue
    ref = rm.group(1)
    pads = collections.defaultdict(set)
    # Extract pads inside blk
    pidx = 0
    while True:
        ppos = blk.find("\t\t(pad ", pidx)
        if ppos == -1:
            break
        pdepth = 0
        pi = ppos + 2
        pin_str = False
        while pi < len(blk):
            ch = blk[pi]
            if ch == '"' and blk[pi-1] != '\\':
                pin_str = not pin_str
            elif not pin_str:
                if ch == '(':
                    pdepth += 1
                elif ch == ')':
                    pdepth -= 1
                    if pdepth == 0:
                        break
            pi += 1
        pblk = blk[ppos+2:pi+1]
        pidx = pi + 1
        pm = re.match(r'\(pad\s+"([^"]*)"\s+(\S+)', pblk)
        if not pm:
            continue
        pnum, ptype = pm.group(1), pm.group(2)
        if pnum == "" or ptype == "np_thru_hole":
            continue
        nm = re.search(r'\(net\s+(\d+)(?:\s+"([^"]*)")?\)', pblk)
        if nm:
            nid = int(nm.group(1))
            nname = nm.group(2) if nm.group(2) is not None else pcb_nets.get(nid, f"?{nid}")
        else:
            nname = ""
        pads[pnum].add(nname)
    fps[ref] = {
        "fp": fm.group(1) if fm else "",
        "layer": lm.group(1) if lm else "",
        "at": (float(am.group(1)), float(am.group(2)), float(am.group(3) or 0)) if am else (0,0,0),
        "pads": {k: sorted(v) for k, v in pads.items()},
    }

print(f"Total PCB footprints parsed: {len(fps)}")

# 2. Parse schematic netlist.net
net_txt = open(NET).read()
sch_pads = collections.defaultdict(dict)
for nm in re.finditer(r'\(net\s+\(code\s+"[^"]+"\)\s+\(name\s+"([^"]+)"\)(.*?)\n\s{4}\)', net_txt, re.S):
    nname = nm.group(1)
    body = nm.group(2)
    for pm in re.finditer(r'\(node\s+\(ref\s+"([^"]+)"\)\s+\(pin\s+"([^"]+)"\)', body):
        sch_pads[pm.group(1)][pm.group(2)] = nname

def norm_net(n):
    if not n or n.startswith("unconnected-"):
        return ""
    return n.lstrip("/")

mismatches = []
for ref, f in sorted(fps.items()):
    sp = sch_pads.get(ref, {})
    all_pins = set(f["pads"].keys()) | set(sp.keys())
    for p in sorted(all_pins):
        pcb_ns = set(norm_net(x) for x in f["pads"].get(p, []))
        sch_n = norm_net(sp.get(p, ""))
        if pcb_ns != {sch_n} and not (pcb_ns == set() and sch_n == ""):
            mismatches.append((ref, p, sorted(pcb_ns), sch_n))

print(f"PCB-vs-schematic pad net mismatches: {len(mismatches)}")
for m in mismatches[:30]:
    print("  MISMATCH:", m)

# 3. Check bypass capacitor placement side and distance for LMG1025 (U1101..U1151) and other critical ICs
print("\n=== LMG1025 (U1101..U1151) & Bypass Cap Side/Distance Check ===")
for k in range(6):
    b = 1100 + 10 * k
    uref = f"U{b+1}"
    c1 = f"C{b+2}"
    c2 = f"C{b+3}"
    r_ser = f"R{b+2}"
    jref = f"J{b}"
    xlt = f"U{b}"
    for r in (xlt, uref, c1, c2, r_ser, jref):
        d = fps[r]
        dist = ((d["at"][0] - fps[uref]["at"][0])**2 + (d["at"][1] - fps[uref]["at"][1])**2)**0.5
        print(f"  {r:6s} layer={d['layer']:5s} at=({d['at'][0]:6.2f},{d['at'][1]:6.2f}) dist_to_{uref}={dist:5.2f}mm fp={d['fp']}")

# 4. List all placed U*, Y*, T*, Q*, D*, J* grouped by part type
binput = json.load(open(os.path.join(PROJ, "build/board_input.json")))["parts"]
parts_by_val = collections.defaultdict(list)
for ref, p in sorted(binput.items()):
    pfx = re.match(r"[A-Z]+", ref).group(0)
    if pfx in ("U", "Y", "T", "Q", "D", "J"):
        parts_by_val[(pfx, p["value"], p.get("mpn", ""), p.get("lcsc", ""))].append(ref)

print(f"\n=== Unique Active/Oscillator/Connector/Diode/FET Types ({len(parts_by_val)}) ===")
total_active = 0
for (pfx, val, mpn, lcsc), refs in sorted(parts_by_val.items()):
    total_active += len(refs)
    layers = collections.Counter(fps[r]["layer"] for r in refs if r in fps)
    print(f"  {pfx:2s} | {val:18s} | {mpn:24s} | {lcsc:10s} | n={len(refs):2d} | {dict(layers)} | {','.join(refs)}")
print(f"Total U/Y/T/Q/D/J parts: {total_active}")

