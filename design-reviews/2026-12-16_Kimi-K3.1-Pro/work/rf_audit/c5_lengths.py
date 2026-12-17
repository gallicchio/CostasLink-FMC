#!/usr/bin/env python3
"""Search a small added 50-ohm line at each antenna launch as a possible C5 phase correction."""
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
import extract as X
import match_search as MS
import paths as P

OUT = Path(__file__).with_name("c5_lengths.json")
F = CA.F_ALL
CORE = (F >= 4.9e9) & (F <= 6.0001e9)


def rx_base():
    CA.clip_launches()
    c = C.Circuit("RX length study")
    info = X.extract(c, CA.RX_NETS, supply_node=lambda n, x, y, r: P.plane_node(c, n, x, y, r), skip_parts=())
    pad = info["pad"]
    c.block((pad["U810.2"], pad["U810.8"]), CA.LN)
    c.block((pad["U820.5"], pad["U820.14"]), CA.DSA)
    c.block((pad["U830.2"], pad["U830.8"]), CA.LN)
    c.block((pad["T850.1"], pad["T850.2"], pad["T850.3"]), D.balun_y)
    c.port("ST", pad["U780.4"])
    c.z2(pad["U840.1"], "0", CA.K.AD8317_IN)
    a, b = pad["U850.22"], pad["U850.21"]
    CA.adl5380_load(c, a, b)
    return c, (a, b), info, CA.line_start(info, "J1350")


def tx_base():
    CA.clip_launches()
    c = C.Circuit("TX length study")
    info = X.extract(c, CA.TX_NETS, supply_node=lambda n, x, y, r: P.plane_node(c, n, x, y, r))
    pad = info["pad"]
    P.add_norton(c, "MOD", pad["U740.16"], D.adl5375_zout)
    c.block((pad["U750.5"], pad["U750.14"]), CA.DSA)
    c.block((pad["U760.2"], pad["U760.8"]), CA.LN)
    c.block((pad["U770.2"], pad["U770.8"]), CA.MP)
    c.port("TAPSW", pad["U780.2"])
    return c, info, CA.line_start(info, "J1300")


def with_line(base, start, name, mm):
    c = copy.deepcopy(base)
    CA.jack(c, name, "ADDED_LINE")
    CA.run_line(c, "ADDED_LINE", start, mm)
    return c


def metrics(chain, c, load, floor, baseline):
    g = CA.rx_gain(c, load) if chain == "rx" else CA.tx_gain(c)
    delta = g - floor
    return {"margin_db": float(delta[CORE].min()), "margin_ghz": float(F[CORE][np.argmin(delta[CORE])] / 1e9),
            "gain": {f"{x / 1e9:.2f}": float(g[np.argmin(abs(F - x))])
                     for x in (4.9e9, 5.0e9, 5.1e9, 5.15e9, 5.2e9, 5.5e9, 5.8e9, 6.0e9)},
            "max_abs_change_db": float(np.max(np.abs(g - baseline)))}


def main():
    lengths = [0, 0.5, 1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 18, 20, 24, 28]
    out = {}
    for chain in ("rx", "tx"):
        if chain == "rx":
            base, load, info, start = rx_base()
            name = "RXANT"
            c0 = with_line(base, start, name, 0)
            baseline = CA.rx_gain(c0, load)
        else:
            base, info, start = tx_base()
            load = None
            name = "TXANT"
            c0 = with_line(base, start, name, 0)
            baseline = CA.tx_gain(c0)
        floor = MS.floor(chain)
        out[chain] = {}
        for mm in lengths:
            print(f"evaluating {chain} added line {mm} mm", flush=True)
            c = with_line(base, start, name, mm)
            m = metrics(chain, c, load, floor, baseline)
            out[chain][str(mm)] = m
            print(f"  margin {m['margin_db']:+.3f} at {m['margin_ghz']:.2f}; gains {m['gain']}", flush=True)
    OUT.write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
