#!/usr/bin/env python3
"""Test exact manufacturer-reference PMA matching parts against the fitted substitutions."""
import copy
import json
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2] / "project"
os.chdir(ROOT)
sys.path.insert(0, str(ROOT / "sim/aslaid"))
sys.path.insert(0, str(Path(__file__).parent))
import cascade as CA
import devices as D
import match_search as MS
from c5_large_shunts import replace_shunt

OUT = Path(__file__).with_name("c5_vendor_parts.json")
F = CA.F_ALL
CORE = (F >= 4.9e9) & (F <= 6.0001e9)


def replace_bias(c, info, ref, value, mpn):
    c = copy.deepcopy(c)
    source, supply = info["pad"][ref + ".1"], "S:" + ref
    hits = [i for i, (nodes, fn) in enumerate(c.els)
            if len(nodes) == 2 and set(nodes) == {source, supply}]
    if len(hits) != 1:
        raise RuntimeError((ref, hits))
    nodes, oldfn = c.els[hits[0]]
    row = MS.X.board()["bom"][ref]
    zf, desc = D.part_z(ref, value, row[2], mpn=mpn)
    def element(f, zf=zf):
        y = 1 / zf(f)
        return np.array([[y, -y], [-y, y]])
    c.els[hits[0]] = (nodes, element)
    return c


def evaluate(chain, c, load, floor, baseline):
    g = CA.rx_gain(c, load) if chain == "rx" else CA.tx_gain(c)
    delta = g - floor
    return {"core_margin_db": float(delta[CORE].min()), "core_margin_ghz": float(F[CORE][np.argmin(delta[CORE])] / 1e9),
            "wide_margin_db": float(delta.min()), "wide_margin_ghz": float(F[np.argmin(delta)] / 1e9),
            "gain": {f"{x / 1e9:.2f}": float(g[np.argmin(abs(F - x))])
                     for x in (3.9e9, 4.9e9, 5.0e9, 5.1e9, 5.15e9, 5.2e9, 5.5e9, 5.8e9, 6.0e9, 6.95e9, 7.2e9)},
            "max_abs_change_db": float(np.max(np.abs(g - baseline)))}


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
        cases = {"baseline": c}
        if chain == "rx":
            ci = replace_shunt(c, info, "L811", "18n", "LQG15HS18NJ02D")[0]
            ci = replace_shunt(ci, info, "L831", "18n", "LQG15HS18NJ02D")[0]
            co = replace_bias(c, info, "L810", "39n", "0402CS-39NXGLW")
            co = replace_bias(co, info, "L830", "39n", "0402CS-39NXGLW")
            cb = replace_bias(ci, info, "L810", "39n", "0402CS-39NXGLW")
            cb = replace_bias(cb, info, "L830", "39n", "0402CS-39NXGLW")
            cases = {"baseline": c, "vendor_input_shunts": ci, "vendor_output_chokes": co, "all_vendor_chokes": cb}
        else:
            ci = replace_shunt(c, info, "L761", "18n", "LQG15HS18NJ02D")[0]
            co = replace_bias(c, info, "L760", "39n", "0402CS-39NXGLW")
            cp = replace_bias(c, info, "L770", "33n", "0603CS-33NXJEU")
            cb = replace_bias(ci, info, "L760", "39n", "0402CS-39NXGLW")
            cb = replace_bias(cb, info, "L770", "33n", "0603CS-33NXJEU")
            cases = {"baseline": c, "vendor_input_shunt": ci, "vendor_driver_output_choke": co,
                     "vendor_PA_output_choke": cp, "all_vendor_chokes": cb}
        out[chain] = {}
        for name, cc in cases.items():
            print("evaluating", chain, name, flush=True)
            out[chain][name] = evaluate(chain, cc, load, floor, baseline)
            print("SUMMARY", chain, name, json.dumps(out[chain][name]), flush=True)
    OUT.write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
