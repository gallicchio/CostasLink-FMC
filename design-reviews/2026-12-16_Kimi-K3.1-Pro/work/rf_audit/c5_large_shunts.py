#!/usr/bin/env python3
"""Extend PMA input-shunt inductor search to 100 nH while preserving their DC path."""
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
from c5_blocks import replace_z, evaluate

OUT = Path(__file__).with_name("c5_small_shunts.json")


def replace_shunt(c, info, ref, value, mpn):
    c = copy.deepcopy(c)
    source = info["pad"][ref + ".1"]
    ground = "G:" + ref
    hits = [i for i, (nodes, fn) in enumerate(c.els)
            if len(nodes) == 2 and set(nodes) == {source, ground}]
    if len(hits) != 1:
        raise RuntimeError((ref, hits))
    nodes, oldfn = c.els[hits[0]]
    row = MS.X.board()["bom"][ref]
    zf, desc = D.part_z(ref, value, row[2], mpn=mpn)
    def element(f, zf=zf):
        y = 1 / zf(f)
        return np.array([[y, -y], [-y, y]])
    c.els[hits[0]] = (nodes, element)
    return c, desc


def main():
    values = [(v, m) for v, m in MS.inds(["1N0", "1N5", "2N2", "3N3", "3N9", "4N7", "5N6", "6N8", "8N2"])
              if D.passive_file(m)]
    print("candidates", values, flush=True)
    out = {}
    for chain, refs in (("rx", ("L811", "L831")), ("tx", ("L761",))):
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
            for value, mpn in values:
                print(f"evaluating {chain} {ref} {value}", flush=True)
                cc, desc = replace_shunt(c, info, ref, value, mpn)
                rows[ref][value] = evaluate(chain, cc, load, floor, baseline)
            best = sorted(rows[ref].items(), key=lambda kv: kv[1]["margin_db"], reverse=True)[:4]
            print(f"BEST {chain} {ref}", json.dumps(best), flush=True)
        if chain == "rx":
            rows["both"] = {}
            for value, mpn in values:
                cc, desc = replace_shunt(c, info, "L811", value, mpn)
                cc, desc = replace_shunt(cc, info, "L831", value, mpn)
                rows["both"][value] = evaluate(chain, cc, load, floor, baseline)
            best = sorted(rows["both"].items(), key=lambda kv: kv[1]["margin_db"], reverse=True)[:4]
            print("BEST rx both", json.dumps(best), flush=True)
        out[chain] = rows
    OUT.write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
