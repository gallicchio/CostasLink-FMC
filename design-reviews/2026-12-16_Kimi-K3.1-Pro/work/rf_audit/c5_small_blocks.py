#!/usr/bin/env python3
"""Extend existing interstage DC-block searches below the project's 1 pF lower bound."""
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
from c5_blocks import replace_z, evaluate

OUT = Path(__file__).with_name("c5_small_blocks.json")


def main():
    out = {}
    for chain, refs in (("rx", ("C813", "C822", "C833", "C850", "C851")),
                        ("tx", ("C745", "C752", "C763", "C773"))):
        if chain == "rx":
            c, load, info = CA.rx_aslaid()
            baseline = CA.rx_gain(c, load)
        else:
            c, info = CA.tx_aslaid()
            load = None
            baseline = CA.tx_gain(c)
        floor = MS.floor(chain)
        rows = {}
        for ref in refs:
            rows[ref] = {}
            for value, mpn in MS.caps(0.1, 0.9):
                print(f"evaluating {chain} {ref} {value}", flush=True)
                cc, desc = replace_z(c, info, ref, value, mpn)
                rows[ref][value] = evaluate(chain, cc, load, floor, baseline)
            best = sorted(rows[ref].items(), key=lambda kv: kv[1]["margin_db"], reverse=True)[:3]
            print(f"BEST {chain} {ref}", json.dumps(best), flush=True)
        out[chain] = rows
    OUT.write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
