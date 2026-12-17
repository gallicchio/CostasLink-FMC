#!/usr/bin/env python3
"""Check the existing C775 footprint against the refined TX candidate's wide-band residue."""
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
from c5_added_caps import add_cap

OUT = Path(__file__).with_name("c5_tx_wide.json")
F = CA.F_ALL
CORE = (F >= 4.9e9) & (F <= 6.0001e9)


def main():
    c, info = CA.tx_aslaid()
    base = CA.tx_gain(c)
    floor = MS.floor("tx")
    cc, _ = replace_shunt(c, info, "L761", "3n3", "LQW15AN3N3G00D")
    cc, _ = replace_shunt(cc, info, "C774", "0p1", "GJM1555C1HR10WB01D")
    out = {}
    for c1300, code1300 in (("2p2", "2R2"), ("2p7", "2R7")):
        ca, _ = replace_z(cc, info, "C1300", c1300, "GJM1555C1H%sWB01D" % code1300)
        for c775, code775 in (("dnp", None), ("0p1", "R10"), ("0p2", "R20"), ("0p3", "R30")):
            cb = ca if c775 == "dnp" else add_cap(ca, info["pad"]["C775.1"], c775, "GJM1555C1H%sWB01D" % code775)
            key = f"C1300_{c1300}_C775_{c775}"
            print("evaluating", key, flush=True)
            g = CA.tx_gain(cb)
            delta = g - floor
            out[key] = {"core_margin_db": float(delta[CORE].min()),
                        "core_margin_ghz": float(F[CORE][np.argmin(delta[CORE])] / 1e9),
                        "wide_margin_db": float(delta.min()), "wide_margin_ghz": float(F[np.argmin(delta)] / 1e9),
                        "gain": {f"{x / 1e9:.2f}": float(g[np.argmin(abs(F - x))])
                                 for x in (3.9e9, 4.9e9, 5.0e9, 5.1e9, 5.15e9, 5.2e9, 5.5e9, 5.8e9, 6.0e9, 6.5e9, 6.95e9, 7.2e9)},
                        "max_abs_change_db": float(np.max(np.abs(g - base)))}
            print("SUMMARY", key, json.dumps(out[key]), flush=True)
    OUT.write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
