#!/usr/bin/env python3
"""Refine the TX C5 candidate around L761=3.3 nH and C774=0.1 pF."""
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
import match_search as MS
from c5_blocks import replace_z
from c5_large_shunts import replace_shunt

OUT = Path(__file__).with_name("c5_tx_refine.json")
F = CA.F_ALL
CORE = (F >= 4.9e9) & (F <= 6.0001e9)


def main():
    c, info = CA.tx_aslaid()
    base = CA.tx_gain(c)
    floor = MS.floor("tx")
    cc, _ = replace_shunt(c, info, "L761", "3n3", "LQW15AN3N3G00D")
    out = {}
    for c774, code774 in (("0p1", "R10"), ("0p2", "R20"), ("0p3", "R30")):
        ca, _ = replace_shunt(cc, info, "C774", c774, "GJM1555C1H%sWB01D" % code774)
        for value, code in (("1p5", "1R5"), ("1p8", "1R8"), ("2p", "2R0"), ("2p2", "2R2"),
                            ("2p7", "2R7"), ("3p3", "3R3"), ("3p9", "3R9"), ("4p7", "4R7")):
            print(f"evaluating C774={c774} C1300={value}", flush=True)
            cb, _ = replace_z(ca, info, "C1300", value, "GJM1555C1H%sWB01D" % code)
            g = CA.tx_gain(cb)
            delta = g - floor
            key = f"C774_{c774}_C1300_{value}"
            out[key] = {"core_margin_db": float(delta[CORE].min()),
                        "core_margin_ghz": float(F[CORE][np.argmin(delta[CORE])] / 1e9),
                        "wide_margin_db": float(delta.min()),
                        "wide_margin_ghz": float(F[np.argmin(delta)] / 1e9),
                        "gain": {f"{x / 1e9:.2f}": float(g[np.argmin(abs(F - x))])
                                 for x in (3.9e9, 4.9e9, 5.0e9, 5.1e9, 5.15e9, 5.2e9, 5.5e9, 5.8e9, 6.0e9, 7.2e9)},
                        "max_abs_change_db": float(np.max(np.abs(g - base)))}
            print("SUMMARY", key, json.dumps(out[key]), flush=True)
    OUT.write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
