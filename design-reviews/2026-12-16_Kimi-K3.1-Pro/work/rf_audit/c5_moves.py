#!/usr/bin/env python3
"""Analytical C5 placement changes in the existing as-laid cascade; no board files are changed."""
import copy
import json
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2] / "project"
os.chdir(ROOT)
sys.path.insert(0, str(ROOT / "sim/aslaid"))
import cascade as CA
import match_search as MS

OUT = Path(__file__).with_name("c5_moves.json")
F = CA.F_ALL
CORE = (F >= 4.9e9) & (F <= 6.0001e9)


def move_part(c, info, ref, part_pad, ic_pad, move_footprint_cap=True):
    """Move a shunt and optionally its RF-pad capacitance to the served IC pad."""
    c = copy.deepcopy(c)
    source = info["pad"][f"{ref}.{part_pad}"]
    target = info["pad"][ic_pad]
    ground = f"G:{ref}"
    matches = [i for i, (nodes, fn) in enumerate(c.els)
               if set(nodes) == {source, ground} and len(nodes) == 2]
    if len(matches) != 1:
        raise RuntimeError((ref, "part element", matches))
    nodes, fn = c.els[matches[0]]
    c.els[matches[0]] = ((target, ground), fn)
    if move_footprint_cap:
        # The source pad's shunt capacitance is the only single-ended admittance on that exact node.
        candidates = [i for i, (nodes, fn) in enumerate(c.els)
                      if nodes == (source, "0")]
        if len(candidates) != 1:
            raise RuntimeError((ref, "pad capacitance", candidates))
        nodes, fn = c.els[candidates[0]]
        c.els[candidates[0]] = ((target, "0"), fn)
    return c


def metrics(chain, c, load, floor, baseline):
    g = CA.rx_gain(c, load) if chain == "rx" else CA.tx_gain(c)
    delta = g - floor
    return {
        "gain_db": {f"{x / 1e9:.2f}": float(g[np.argmin(abs(F - x))])
                    for x in (4.9e9, 5.0e9, 5.1e9, 5.15e9, 5.2e9, 5.5e9, 5.8e9, 6.0e9)},
        "gate_margin_db": float(delta[CORE].min()),
        "gate_margin_ghz": float(F[CORE][np.argmin(delta[CORE])] / 1e9),
        "change_from_baseline_db": {f"{x / 1e9:.2f}": float((g - baseline)[np.argmin(abs(F - x))])
                                     for x in (4.9e9, 5.0e9, 5.1e9, 5.15e9, 5.2e9, 5.5e9, 5.8e9, 6.0e9)},
        "max_abs_change_db": float(np.max(np.abs(g - baseline))),
    }


def main():
    out = {}
    for chain in ("rx", "tx"):
        if chain == "rx":
            c, load, info = CA.rx_aslaid()
            baseline = CA.rx_gain(c, load)
        else:
            c, info = CA.tx_aslaid()
            load = None
            baseline = CA.tx_gain(c)
        floor = MS.floor(chain)
        cases = {"baseline": (c, info)}
        if chain == "rx":
            both, inf = move_part(c, info, "L811", 1, "U810.2"), None
            both = move_part(both, info, "L831", 1, "U830.2")
            cases = {
                "baseline": (c, info),
                "L811_on_U810_pin": (move_part(c, info, "L811", 1, "U810.2"), info),
                "L831_on_U830_pin": (move_part(c, info, "L831", 1, "U830.2"), info),
                "both_RX_input_shunts_on_pins": (both, info),
                "both_on_pins_part_only": (
                    move_part(move_part(c, info, "L811", 1, "U810.2", False), info,
                              "L831", 1, "U830.2", False), info),
            }
        else:
            both = move_part(c, info, "L761", 1, "U760.2")
            both = move_part(both, info, "C774", 1, "U770.2")
            cases = {
                "baseline": (c, info),
                "L761_on_U760_pin": (move_part(c, info, "L761", 1, "U760.2"), info),
                "C774_on_U770_pin": (move_part(c, info, "C774", 1, "U770.2"), info),
                "both_TX_input_shunts_on_pins": (both, info),
                "C774_on_pin_part_only": (move_part(c, info, "C774", 1, "U770.2", False), info),
            }
        out[chain] = {}
        for name, (cc, inf) in cases.items():
            print(f"evaluating {chain} {name}", flush=True)
            out[chain][name] = metrics(chain, cc, load, floor, baseline)
            m = out[chain][name]
            print(f"  margin {m['gate_margin_db']:+.3f} dB at {m['gate_margin_ghz']:.2f} GHz; "
                  f"gain {m['gain_db']}", flush=True)
    OUT.write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
