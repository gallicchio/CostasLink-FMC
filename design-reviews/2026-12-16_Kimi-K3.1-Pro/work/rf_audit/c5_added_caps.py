#!/usr/bin/env python3
"""Test one new grounded 0402 capacitor at each DSA RF pin as a C5 correction candidate."""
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
import circuit as C
import devices as D
import match_search as MS

OUT = Path(__file__).with_name("c5_added_caps.json")
F = CA.F_ALL
CORE = (F >= 4.9e9) & (F <= 6.0001e9)


def add_cap(base, node, value, mpn, ground_nH=0.15):
    c = copy.deepcopy(base)
    zf, desc = D.part_z("NEW", value, "C_0402", mpn=mpn)
    c.z2(node, "NEW_GND", zf)
    c.z2("NEW_GND", "0", C.z_l(ground_nH * 1e-9))
    return c


def evaluate(chain, c, load, floor, baseline):
    g = CA.rx_gain(c, load) if chain == "rx" else CA.tx_gain(c)
    delta = g - floor
    return {"margin_db": float(delta[CORE].min()), "margin_ghz": float(F[CORE][np.argmin(delta[CORE])] / 1e9),
            "gain": {f"{x / 1e9:.2f}": float(g[np.argmin(abs(F - x))])
                     for x in (4.9e9, 5.0e9, 5.1e9, 5.15e9, 5.2e9, 5.5e9, 5.8e9, 6.0e9)},
            "max_abs_change_db": float(np.max(np.abs(g - baseline)))}


def main():
    out = {}
    for chain, pins in (("rx", ("U820.5", "U820.14")), ("tx", ("U750.5", "U750.14"))):
        if chain == "rx":
            c, load, info = CA.rx_aslaid()
            baseline = CA.rx_gain(c, load)
        else:
            c, info = CA.tx_aslaid()
            load = None
            baseline = CA.tx_gain(c)
        floor = MS.floor(chain)
        rows = {}
        for pin in pins:
            node = info["pad"][pin]
            rows[pin] = {"baseline": evaluate(chain, c, load, floor, baseline)}
            for value, mpn in MS.caps(0.1, 4.7):
                print(f"evaluating {chain} {pin} shunt {value}", flush=True)
                cc = add_cap(c, node, value, mpn)
                rows[pin][value] = evaluate(chain, cc, load, floor, baseline)
        out[chain] = rows
        for pin, values in rows.items():
            best = sorted(((k, v) for k, v in values.items() if k != "baseline"),
                          key=lambda kv: kv[1]["margin_db"], reverse=True)[:5]
            print(f"BEST {chain} {pin}", json.dumps(best), flush=True)
    OUT.write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
