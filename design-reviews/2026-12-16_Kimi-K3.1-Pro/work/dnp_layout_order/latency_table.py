#!/usr/bin/env python3
"""Render the per-net latency audit from the preserved snapshot and its fastpath result."""
import collections
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "project"))
sys.path.insert(0, os.path.join(ROOT, "sim", "aslaid"))
import geom as G


def category(n):
    if re.match(r"^DEM_[IQ](HI|LO)_S$", n):
        return "D0: ADL5380 25 Ω/leg to its R22; no branch"
    if re.match(r"^DEM_[IQ](HI|LO)$", n):
        return "D1: 47 Ω/leg back-match to R200; DNP differential C; far load 400 Ω diff"
    if re.match(r"^[IQ]_IN[PN]$", n):
        return "D2: after R200 into THS summing node/R402; DNP Cf; high-Z, no line termination"
    if re.match(r"^[IQ]_AMP[PN]$", n):
        return "A0: THS low-Z; R22, R402, ADC divider and DNP Cf branches (Q also 10 kΩ loop tap)"
    if re.match(r"^[IQ]_OUT[PN]$", n):
        return "A1: THS +22 Ω isolation into high-Z comparator fan-out; no far termination"
    if re.match(r"^IN\d_JACK$", n):
        return "J0: external 50 Ω source to R24.9; switchable 50 Ω/AC termination follows"
    if re.match(r"^IN\d_TAP$", n):
        return "J1: two R24.9 plus R100 branches; midpoint feed, not a 50 Ω far termination"
    if re.match(r"^IN\d_IN$", n):
        return "J2: R100 into high-Z TLV input/BAV99; no far 50 Ω termination"
    if re.match(r"^OUT\d$", n):
        return "O0: FPGA CMOS (40 Ω model); 10 kΩ pull-down + AXC input; no series/far termination"
    if re.match(r"^OUT\d_3V3$", n):
        return "O1: AXC CMOS; 10 kΩ + LMG input; short, unterminated"
    if re.match(r"^OUT\d_DRV$", n):
        return "O2: LMG low-Z into its R2; short"
    if re.match(r"^OUT\d_JACK$", n):
        return "O3: LMG +2 Ω (not source matched) to SMA/external 50 Ω system"
    if re.match(r"^TX[IQ]\d_[PN]$", n):
        return "T0: FPGA LVDS (40 Ω/leg model) to RN68.1; no 100 Ω far termination by design"
    if re.match(r"^TX[IQ]_J[PN]$", n):
        return "T1: four RN68.1 branches to R174; 0.30 mm inner 35.1 Ω line; distributed, not a lumped node"
    if re.match(r"^BB[IQ][PN]$", n):
        return "T2: R174 into ADL5375 +124 Ω||909 Ω and pin capacitance; very short"
    if re.match(r"^(IN\d|[IQ]W\d|SGN_I)_[PN]$", n):
        return "L0: TLV3801 LVDS to J101; carrier's on-chip differential termination, none on module"
    return "review"


def main():
    b = G.load(os.path.join(HERE, "board_snapshot.kicad_pcb"))
    result = json.load(open(os.path.join(HERE, "fastpath_lengths.json")))
    lines = ["| group | net | path mm / vias / ps | all track copper, layer:mm(width mm) | pads, including branches | driver / termination class |",
             "|---|---|---:|---|---|---|"]
    counts = collections.Counter()
    for group, rows in result.items():
        if group == "transmit pairs, connector to divider":
            continue
        for row in rows:
            n = row["net"]
            counts[group] += 1
            by = collections.defaultdict(lambda: [0.0, set()])
            for x0, y0, x1, y1, w, layer, net in b["seg"]:
                if net == n:
                    by[layer][0] += math.hypot(x1 - x0, y1 - y0)
                    by[layer][1].add(w)
            copper = "; ".join("%s:%.1f(%s)" % (layer.replace(".Cu", ""), v[0],
                                                  "/".join("%g" % x for x in sorted(v[1])))
                               for layer, v in sorted(by.items())) or "none"
            pads = ",".join(sorted(p["ref"] + "." + p["num"] for p in b["pad"] if p["net"] == n))
            lines.append("| %s | `%s` | %.1f / %d / %.0f | %s | %s | %s |" %
                         (group, n, row["mm"], row["vias"], row["ps"], copper, pads, category(n)))
    with open(os.path.join(HERE, "latency_table.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("wrote", sum(counts.values()), "net rows", dict(counts))


if __name__ == "__main__":
    main()
