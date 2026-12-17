#!/usr/bin/env python3
"""Test one new shunt inductor at DC-isolated RF interfaces as a C5 correction."""
import copy
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "project"
os.chdir(ROOT)
sys.path.insert(0, str(ROOT / "sim/aslaid"))
sys.path.insert(0, str(Path(__file__).parent))
import cascade as CA
import circuit as C
import devices as D
import match_search as MS
from c5_added_caps import evaluate

OUT = Path(__file__).with_name("c5_shunt_inds.json")


def add_ind(base, node, value, mpn):
    c = copy.deepcopy(base)
    zf, desc = D.part_z("NEWL", value, "L_0402", mpn=mpn)
    c.z2(node, "NEW_GND", zf)
    c.z2("NEW_GND", "0", C.z_l(0.15e-9))
    return c


def main():
    inductors = [(v, m) for v, m in MS.inds(["1N0", "1N5", "2N2", "3N3", "3N9", "4N7", "5N6", "6N8", "8N2", "10N", "12N", "15N", "18N"])
                 if D.passive_file(m)]
    out = {}
    for chain, pins in (("rx", ("T850.1", "U820.5", "U820.14")),
                        ("tx", ("U750.5", "U750.14"))):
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
            for value, mpn in inductors:
                print(f"evaluating {chain} {pin} shunt L {value}", flush=True)
                cc = add_ind(c, info["pad"][pin], value, mpn)
                rows[pin][value] = evaluate(chain, cc, load, floor, baseline)
            best = sorted(rows[pin].items(), key=lambda kv: kv[1]["margin_db"], reverse=True)[:5]
            print(f"BEST {chain} {pin}", json.dumps(best), flush=True)
        out[chain] = rows
    OUT.write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
