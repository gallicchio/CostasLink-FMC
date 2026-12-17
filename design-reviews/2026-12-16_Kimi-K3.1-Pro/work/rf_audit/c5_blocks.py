#!/usr/bin/env python3
"""Sweep the antenna DC blocks omitted from the project's C5 match search."""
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
import devices as D
import match_search as MS

OUT = Path(__file__).with_name("c5_blocks.json")
F = CA.F_ALL
CORE = (F >= 4.9e9) & (F <= 6.0001e9)


def replace_z(c, info, ref, value, mpn):
    c = copy.deepcopy(c)
    nodeset = {info["pad"][ref + ".1"], info["pad"][ref + ".2"]}
    hits = [i for i, (nodes, fn) in enumerate(c.els) if len(nodes) == 2 and set(nodes) == nodeset]
    if len(hits) != 1:
        raise RuntimeError((ref, hits))
    nodes, oldfn = c.els[hits[0]]
    row = MS.X.board()["bom"][ref]
    zf, desc = D.part_z(ref, value, row[2], mpn=mpn)
    def element(f, nodes=nodes, zf=zf):
        y = 1 / zf(f)
        return np.array([[y, -y], [-y, y]])
    c.els[hits[0]] = (nodes, element)
    return c, desc


def evaluate(chain, c, load, floor, baseline):
    g = CA.rx_gain(c, load) if chain == "rx" else CA.tx_gain(c)
    delta = g - floor
    return {"margin_db": float(delta[CORE].min()), "margin_ghz": float(F[CORE][np.argmin(delta[CORE])] / 1e9),
            "gain": {f"{x / 1e9:.2f}": float(g[np.argmin(abs(F - x))])
                     for x in (4.9e9, 5.0e9, 5.1e9, 5.15e9, 5.2e9, 5.5e9, 5.8e9, 6.0e9)},
            "max_abs_change_db": float(np.max(np.abs(g - baseline)))}


def main():
    out = {}
    for chain, ref in (("rx", "C1350"), ("tx", "C1300")):
        if chain == "rx":
            c, load, info = CA.rx_aslaid()
            baseline = CA.rx_gain(c, load)
        else:
            c, info = CA.tx_aslaid()
            load = None
            baseline = CA.tx_gain(c)
        floor = MS.floor(chain)
        rows = {"baseline": evaluate(chain, c, load, floor, baseline)}
        for value, mpn in MS.caps(0.1, 47.0):
            print(f"evaluating {ref} {value}", flush=True)
            cc, desc = replace_z(c, info, ref, value, mpn)
            rows[value] = evaluate(chain, cc, load, floor, baseline)
            print(f"  margin {rows[value]['margin_db']:+.3f} at {rows[value]['margin_ghz']:.2f}; "
                  f"gain {rows[value]['gain']}", flush=True)
        out[chain] = rows
        best = max((k for k in rows if k != "baseline"), key=lambda k: rows[k]["margin_db"])
        print(f"BEST {ref}: {best} {rows[best]}", flush=True)
    OUT.write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
