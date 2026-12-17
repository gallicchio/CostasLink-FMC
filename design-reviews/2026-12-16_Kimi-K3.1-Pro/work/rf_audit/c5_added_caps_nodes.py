#!/usr/bin/env python3
"""Bounded search for one new shunt capacitor at the other active RF pins."""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "project"
os.chdir(ROOT)
sys.path.insert(0, str(ROOT / "sim/aslaid"))
sys.path.insert(0, str(Path(__file__).parent))
import cascade as CA
import match_search as MS
from c5_added_caps import add_cap, evaluate

OUT = Path(__file__).with_name("c5_added_caps_nodes.json")


def main():
    out = {}
    cases = (("rx", ("U810.2", "U810.8", "U830.2", "U830.8", "T850.1")),
             ("tx", ("U740.16", "U760.2", "U760.8", "U770.2", "U770.8")))
    for chain, pins in cases:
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
            rows[pin] = {}
            for value, mpn in MS.caps(0.1, 1.0):
                print(f"evaluating {chain} {pin} shunt {value}", flush=True)
                cc = add_cap(c, info["pad"][pin], value, mpn)
                rows[pin][value] = evaluate(chain, cc, load, floor, baseline)
            best = sorted(rows[pin].items(), key=lambda kv: kv[1]["margin_db"], reverse=True)[:3]
            print(f"BEST {chain} {pin}", json.dumps(best), flush=True)
        out[chain] = rows
    OUT.write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
