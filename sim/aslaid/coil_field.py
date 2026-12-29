#!/usr/bin/env python3
"""coil_field.py: the two switching converters' coils near the quiet lines: what their magnetic field puts into them, at most.

    OMP_NUM_THREADS=1 ~/.local/micromamba/envs/em/bin/python sim/aslaid/coil_field.py           (some seconds)

A trace over its ground plane is a loop: its length times its height. A coil's stray field through that loop makes a voltage, field x area x rate of change. sim/supply_spurs.py has the ripple that comes along the
wires and left this out ("not covered", DESIGN_NOTES.md). A bound, not a value:
  the coil      a bare loop of the part's own turns over its whole footprint, with nothing said for its shield (a shielded coil's stray field is some ten times less)
  its field     2 mu0 m / (4 pi r^3), the most a dipole gives in any direction, and twice that for the ground plane, which presses the field flat over the board
  the trace     every stretch of it turned the worst way, and all stretches added
  the layers    no credit for the sheets of ground between: the inner lines are taken as if they lay open
Judged at the comparators for the arms (a step of the threshold's converter is 1.22 mV; the arm's gain included), in Hz of the oscillator for the tuning lines. Writes coil_field.json. Computed, nothing measured."""
import json
import math
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "sim", "em_lib"))
import board_geom                                                       # noqa: E402

MU0, F_SW, L, TURNS = 4e-7 * math.pi, 2.1e6, 4.7e-6, 10.5               # turns: a 4.7 uH coil of 4 x 4 mm, from its kind
HIGH = {"F.Cu": 0.21, "In2.Cu": 0.25, "In4.Cu": 0.25, "In5.Cu": 0.25, "B.Cu": 0.21}       # mm to the nearest sheet of ground, the greater way
GROUPS = [("the receive arms: demodulator to amplifier", r"^DEM_[IQ](HI|LO)(_S)?$", 3.0, "uV"), ("the receive arms: amplifier to comparators", r"^[IQ]_(OUT|AMP)[PN]$|^[IQ]_IN[PN]$", 1.0, "uV"),
          ("the comparators' thresholds", r"^TH_[IQ]W\d(_F)?$", 1.0, "uV"), ("the synthesizers' tuning lines", r"^TUNE_[RT]X$", None, "Hz"), ("the reference oscillator's control", r"^VCXO_VC$|^VC_SW$", None, "Hz")]
KV = {"^TUNE": 100e6, "^VC": 25e6 * 100e-6}                             # Hz/V, both on the high side


def main():
    B = board_geom.Board(os.path.join(ROOT, "hardware", "CostasLink-FMC.kicad_pcb"))
    coils = {}
    for net, volts in (("SW_5V5", 5.52), ("SW_3V8", 3.79)):
        ref = next(p[0] for p in B.items["pads"] if p[2] == net and p[0].startswith("L"))
        pads = [p for p in B.items["pads"] if p[0] == ref]
        xy = np.mean([p[7] for p in pads], 0)
        b = [q for p in pads for q in (p[4].bounds[:2], p[4].bounds[2:])]
        side = max(np.ptp(np.array(b), 0))
        coils[ref] = dict(at=[round(float(v), 1) for v in xy], net=net, side_mm=round(float(side), 1), di_dt=max(12 - volts, volts) / L,
                          ripple=(12 - volts) * volts / 12 / L / F_SW)
        coils[ref]["moment"] = TURNS * (side * 1e-3) ** 2               # per ampere, A m^2
    out = dict(what="sim/aslaid/coil_field.py: an upper bound from the board's own geometry", coils=coils, lines=[])
    for name, rx, gain, unit in GROUPS:
        worst = None
        for net in sorted({t[1] for t in B.items["tracks"] if t[1] and re.match(rx, t[1])}):
            v, f1, near = 0.0, 0.0, 1e9
            for ref, c in coils.items():
                flux = 0.0                                              # Wb per ampere, every stretch the worst way
                for (lay, n, xa, ya, xb, yb, w) in B.items["tracks"]:
                    if n != net:
                        continue
                    k = max(2, int(math.hypot(xb - xa, yb - ya) / 0.2))
                    s = (np.arange(k) + 0.5) / k
                    r = np.hypot(xa + s * (xb - xa) - c["at"][0], ya + s * (yb - ya) - c["at"][1])
                    near = min(near, r.min())
                    r = np.maximum(r, c["side_mm"] / 2) * 1e-3
                    flux += float((2 * 2 * MU0 * c["moment"] / (4 * math.pi * r ** 3)).sum() * math.hypot(xb - xa, yb - ya) / k * 1e-3 * HIGH[lay] * 1e-3)
                v += flux * c["di_dt"]
                f1 += flux * 2 * math.pi * F_SW * c["ripple"] / 2 * 8 / math.pi ** 2
            row = dict(net=net, nearest_coil_mm=round(float(near), 1), peak_uV=round(v * 1e6, 2))
            if gain:
                row["at_the_comparators_uV"] = round(v * gain * 1e6, 2)
            else:
                kv = next(q for p, q in KV.items() if re.match(p, net))
                row["swing_Hz"] = round(f1 * kv, 2)
                row["spur_dBc_at_2.1_MHz"] = round(20 * math.log10(f1 * kv / F_SW / 2), 1)
            if worst is None or v > worst[0]:
                worst = (v, row)
        out["lines"].append(dict(group=name, **worst[1]))
        print("%-44s %s" % (name, json.dumps(worst[1])))
    print({k: (c["at"], c["side_mm"], round(c["ripple"], 2)) for k, c in coils.items()})
    json.dump(out, open(os.path.join(HERE, "coil_field.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
