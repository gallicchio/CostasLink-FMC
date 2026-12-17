#!/usr/bin/env python3
"""Search a two-element series-L/shunt-C correction at one existing RF interface per chain."""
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

OUT = Path(__file__).with_name("c5_l_networks.json")
F = CA.F_ALL
CORE = (F >= 4.9e9) & (F <= 6.0001e9)


def network(base, info, first_pad, block_size, series, shunt):
    c = copy.deepcopy(base)
    old = info["pad"][first_pad]
    new = "C5_MATCH"
    hits = [i for i, (nodes, fn) in enumerate(c.els)
            if len(nodes) == block_size and nodes[0] == old and nodes[-1] != "0"]
    if len(hits) != 1:
        raise RuntimeError((first_pad, hits))
    nodes, fn = c.els[hits[0]]
    c.els[hits[0]] = ((new,) + tuple(nodes[1:]), fn)
    if series is None:
        c.y2(old, new, lambda f: 1e3)
    else:
        value, mpn = series
        zf, desc = D.part_z("NEWL", value, "L_0402", mpn=mpn)
        c.z2(old, new, zf)
    if shunt is not None:
        value, mpn = shunt
        zf, desc = D.part_z("NEWC", value, "C_0402", mpn=mpn)
        c.z2(new, "C5_MATCH_GND", zf)
        c.z2("C5_MATCH_GND", "0", C.z_l(0.15e-9))
    return c


def evaluate(chain, c, load, floor, baseline):
    g = CA.rx_gain(c, load) if chain == "rx" else CA.tx_gain(c)
    delta = g - floor
    return {"margin_db": float(delta[CORE].min()), "margin_ghz": float(F[CORE][np.argmin(delta[CORE])] / 1e9),
            "wide_margin_db": float(delta.min()),
            "gain": {f"{x / 1e9:.2f}": float(g[np.argmin(abs(F - x))])
                     for x in (4.9e9, 5.0e9, 5.1e9, 5.15e9, 5.2e9, 5.5e9, 5.8e9, 6.0e9)},
            "max_abs_change_db": float(np.max(np.abs(g - baseline)))}


def main():
    inductors = [(v, m) for v, m in MS.inds(["1N0", "1N5", "2N2", "3N3", "3N9", "4N7", "5N6", "6N8", "8N2", "10N", "12N", "15N"])
                 if D.passive_file(m)]
    capacitors = MS.caps(0.1, 1.0)
    out = {}
    for chain, first_pad, block_size in (("rx", "T850.1", 3), ("tx", "U750.5", 2)):
        if chain == "rx":
            c, load, info = CA.rx_aslaid()
            baseline = CA.rx_gain(c, load)
        else:
            c, info = CA.tx_aslaid()
            load = None
            baseline = CA.tx_gain(c)
        floor = MS.floor(chain)
        rows = {}
        for series in [None] + inductors:
            sk = "short" if series is None else series[0]
            for shunt in [None] + capacitors:
                ck = "open" if shunt is None else shunt[0]
                key = f"L={sk},C={ck}"
                print(f"evaluating {chain} {key}", flush=True)
                cc = network(c, info, first_pad, block_size, series, shunt)
                rows[key] = evaluate(chain, cc, load, floor, baseline)
        out[chain] = rows
        best = sorted(rows.items(), key=lambda kv: kv[1]["margin_db"], reverse=True)[:12]
        print(f"BEST {chain}", json.dumps(best), flush=True)
    OUT.write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
