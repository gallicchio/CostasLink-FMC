#!/usr/bin/env python3
"""Verify every placed active/oscillator/RF/power part's pinout citations, power rails, and equations."""
import json
import glob
import os
import re
import collections

ROOT = "~/pcbs/CostasLink-FMC"
PROJ = "~/pcbs/CostasLink-FMC/design-reviews/2026-12-16_Gemini-4-Carbon/project"
WORK = "~/pcbs/CostasLink-FMC/design-reviews/2026-12-16_Gemini-4-Carbon/work"

# 1. Verify every gen/parts/*.json pin citation against datasheets/txt/*.txt
part_files = sorted(glob.glob(os.path.join(ROOT, "gen/parts/*.json")))
print(f"Total gen/parts/*.json files: {len(part_files)}")

cite_mismatches = []
part_defs = {}
for pf in part_files:
    d = json.load(open(pf))
    part_defs[d["key"]] = d
    ds_txt_rel = d.get("datasheet", {}).get("text")
    if not ds_txt_rel:
        print(f"  NOTE: {d['key']} has no datasheet.text")
        continue
    ds_path = os.path.join(ROOT, ds_txt_rel)
    if not os.path.exists(ds_path):
        cite_mismatches.append((d["key"], "MISSING_TXT", ds_txt_rel))
        continue
    lines = open(ds_path, errors="replace").read().splitlines()
    for p in d.get("pins", []):
        cites = p.get("cite", [])
        if isinstance(cites, str):
            cites = [cites]
        for c in cites:
            m = re.match(r"L(\d+):\s*(.*)", c)
            if m:
                ln = int(m.group(1))
                snip = m.group(2).strip()
                if ln < 1 or ln > len(lines):
                    cite_mismatches.append((d["key"], p["num"], p["name"], f"L{ln} out of range"))
                else:
                    # Check nearby lines (+/- 2) for snippet words
                    window = " ".join(lines[max(0, ln-2):min(len(lines), ln+2)])
                    words = [w for w in re.findall(r"[A-Za-z0-9+_-]+", snip) if len(w) >= 2][:3]
                    if words and not all(w.lower() in window.lower() for w in words):
                        cite_mismatches.append((d["key"], p["num"], p["name"], c, lines[ln-1].strip()[:80]))

print(f"Pin citation mismatches across all {len(part_files)} part JSONs: {len(cite_mismatches)}")
for cm in cite_mismatches[:25]:
    print("  CITE:", cm)

# 2. Load netlist and check every placed U*, Y*, T*, Q*, D*
net_txt = open(os.path.join(PROJ, "hardware/checks/netlist.net")).read()
sch_pads = collections.defaultdict(dict)
net_nodes = collections.defaultdict(list)
for nm in re.finditer(r'\(net\s+\(code\s+"[^"]+"\)\s+\(name\s+"([^"]+)"\)(.*?)\n\s{4}\)', net_txt, re.S):
    nname = nm.group(1).lstrip("/")
    body = nm.group(2)
    for pm in re.finditer(r'\(node\s+\(ref\s+"([^"]+)"\)\s+\(pin\s+"([^"]+)"\)(?:\s+\(pinfunction\s+"([^"]*)"\))?', body):
        ref, pin, fn = pm.group(1), pm.group(2), pm.group(3) or ""
        sch_pads[ref][pin] = (nname, fn)
        net_nodes[nname].append((ref, pin, fn))

binput = json.load(open(os.path.join(PROJ, "build/board_input.json")))["parts"]

# Group U* and Y* by value and verify identical power/ground/EP pin nets across instances
print("\n=== Power / Ground / Reference / EP Pin Summary for Every Active IC & Oscillator ===")
by_val = collections.defaultdict(list)
for ref in sorted(binput.keys()):
    if re.match(r"^(U|Y|T)\d+$", ref):
        by_val[binput[ref]["value"]].append(ref)

out_lines = []
for val, refs in sorted(by_val.items()):
    out_lines.append(f"\n### {val} ({len(refs)}: {', '.join(refs)})")
    for ref in refs:
        pins_str = []
        for pnum, (nname, fn) in sorted(sch_pads[ref].items(), key=lambda x: (0, int(x[0])) if x[0].isdigit() else (1, x[0])):
            if nname.startswith("unconnected-"):
                nname = "OPEN"
            pins_str.append(f"{pnum}({fn})={nname}")
        out_lines.append(f"  {ref}: " + ", ".join(pins_str))

open(os.path.join(WORK, "all_active_pins_compact.txt"), "w").write("\n".join(out_lines))
print(f"Wrote {len(out_lines)} lines to work/all_active_pins_compact.txt")

# 3. Check every regulator's exact output voltage, UVLO, OVLO, soft-start, current limit, and headroom
print("\n=== Regulator Equations & Margins ===")
# TPS259470A (U200, U350, U1301, U1351, U1400):
# V_UVLO(rising) = 1.20V, R_top, R_bot; ILIM = 1110 / R_ILM (A) -> check datasheet exact K_ILM!
# TPS7A4700 (U210): ANY-OUT pins! Check exact pin straps!
for ref in ("U200", "U350", "U1301", "U1351", "U1400", "U210", "U220", "U230", "U240", "U250", "U1160",
            "U260", "U270", "U280", "U290", "U300", "U310", "U320", "U330", "U340"):
    print(f"  {ref} ({binput[ref]['value']}):")
    for pnum, (nname, fn) in sorted(sch_pads[ref].items(), key=lambda x: (0, int(x[0])) if x[0].isdigit() else (1, x[0])):
        print(f"    pin {pnum:3s} ({fn:10s}) -> {nname}")
