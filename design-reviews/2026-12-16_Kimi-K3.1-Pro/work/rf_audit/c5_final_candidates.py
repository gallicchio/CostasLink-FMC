#!/usr/bin/env python3
"""Verify the smallest DC-safe C5 candidate combinations over the full 3.9-7.2 GHz gate band."""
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
import match_search as MS
from c5_blocks import replace_z
from c5_large_shunts import replace_shunt
from c5_added_caps import add_cap

OUT = Path(__file__).with_name("c5_final_candidates.json")
F = CA.F_ALL
CORE = (F >= 4.9e9) & (F <= 6.0001e9)


def remove_shunt(c, info, ref):
    c = copy.deepcopy(c)
    source, ground = info["pad"][ref + ".1"], "G:" + ref
    hits = [i for i, (nodes, fn) in enumerate(c.els)
            if len(nodes) == 2 and set(nodes) == {source, ground}]
    if len(hits) != 1:
        raise RuntimeError((ref, hits))
    del c.els[hits[0]]
    return c


def result(chain, c, load, floor, baseline, verdict):
    g = CA.rx_gain(c, load) if chain == "rx" else CA.tx_gain(c)
    delta = g - floor
    return {"core_margin_db": float(delta[CORE].min()),
            "core_margin_ghz": float(F[CORE][np.argmin(delta[CORE])] / 1e9),
            "wide_margin_db": float(delta.min()), "wide_margin_ghz": float(F[np.argmin(delta)] / 1e9),
            "gain": {f"{x / 1e9:.2f}": float(g[np.argmin(abs(F - x))])
                     for x in (3.9e9, 4.9e9, 5.0e9, 5.1e9, 5.15e9, 5.2e9, 5.5e9, 5.8e9, 6.0e9, 7.2e9)},
            "max_abs_change_db": float(np.max(np.abs(g - baseline))),
            "verdict": verdict}


def main():
    out = {}
    for chain in ("rx", "tx"):
        if chain == "rx":
            c, load, info = CA.rx_aslaid()
            baseline = CA.rx_gain(c, load)
            r = CA.rx_gain(*CA.rx_reference())
            r0 = CA.rx_gain(*CA.rx_reference(lines=False))
        else:
            c, info = CA.tx_aslaid()
            load = None
            baseline = CA.tx_gain(c)
            r = CA.tx_gain(CA.tx_reference())
            r0 = CA.tx_gain(CA.tx_reference(lines=False))
        floor = MS.floor(chain)
        path = sum(CA.path_mm(a, b) for a, b in CA.PATHS[chain])
        cases = {"baseline": (c, info)}
        if chain == "rx":
            for value in ("3n3", "3n9"):
                mpn = "LQW15AN%sG00D" % value.upper().replace("N", "N")
                cc, _ = replace_shunt(c, info, "L811", value, mpn)
                cc, _ = replace_shunt(cc, info, "L831", value, mpn)
                cases[f"both_{value}"] = (cc, info)
                for block in ("22p", "47p"):
                    cb, _ = replace_z(cc, info, "C1350", block, "GJM1555C1H%sJB01D" % ("220" if block == "22p" else "470"))
                    cases[f"both_{value}_C1350_{block}"] = (cb, info)
        else:
            for lval in ("2n2", "3n3"):
                mpn = "LQW15AN%sG00D" % lval.upper()
                cc, _ = replace_shunt(c, info, "L761", lval, mpn)
                cases[f"L761_{lval}"] = (cc, info)
                for c774 in ("0p3", "0p1", "dnp"):
                    if c774 == "dnp":
                        ca = remove_shunt(cc, info, "C774")
                    else:
                        ca, _ = replace_shunt(cc, info, "C774", c774, "GJM1555C1H%sWB01D" % ("R30" if c774 == "0p3" else "R10"))
                    cases[f"L761_{lval}_C774_{c774}"] = (ca, info)
                    for c1300 in ("1p2", "2p"):
                        code = "1R2" if c1300 == "1p2" else "2R0"
                        cb, _ = replace_z(ca, info, "C1300", c1300, "GJM1555C1H%sWB01D" % code)
                        cases[f"L761_{lval}_C774_{c774}_C1300_{c1300}"] = (cb, info)
                        # Only as a fallback if the three BOM edits alone do not pass.
                        cd = add_cap(cb, info["pad"]["U750.5"], "0p4", "GJM1555C1HR40WB01D")
                        cases[f"L761_{lval}_C774_{c774}_C1300_{c1300}_plus_U750p5_0p4"] = (cd, info)
        out[chain] = {}
        for name, (cc, inf) in cases.items():
            print(f"evaluating {chain} {name}", flush=True)
            g = CA.rx_gain(cc, load) if chain == "rx" else CA.tx_gain(cc)
            verdict = CA.judge(name, g, r, r0, path)
            out[chain][name] = result(chain, cc, load, floor, baseline, verdict)
            m = out[chain][name]
            print(f"SUMMARY {chain} {name}: core {m['core_margin_db']:+.4f} at {m['core_margin_ghz']:.2f}; "
                  f"wide {m['wide_margin_db']:+.4f}; gain {m['gain']}", flush=True)
        OUT.write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
