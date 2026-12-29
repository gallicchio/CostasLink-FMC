#!/usr/bin/env python3
"""The RF chains' matching parts' values searched with the as-laid model (DESIGN_NOTES C5: the chains short of the
makers' circuit toward 5.0 GHz). Each candidate is a set of part values, every one a part with its maker's measured
file (Murata GJM1555 capacitors, LQW15AN inductors) or unfitted; the board's copper is extracted from the routed
board as sim/aslaid/cascade.py does, with those parts in place of the model's.

    python3 sim/aslaid/match_search.py sens rx|tx         each part alone over its values
    python3 sim/aslaid/match_search.py search rx|tx       coordinate descent from the board's values
    python3 sim/aslaid/match_search.py eval rx|tx REF=VALUE ...   one set of values (VALUE "dnp" for unfitted)

The score is the gate's own: the as-laid gain less the makers' circuit at the pins less the path's line loss
(cascade.judge's floor), its least value over 4.9-6.0 GHz, with the least over 3.9-7.2 GHz held to -2 dB. The
transmit side varies only what stands before the PA's output (its output network stays the maker's, whose load sets
the PA's power, which small-signal S-parameters do not show). ASLAID_PCB picks the board; MATCH_PROCS the processes (6; run at nice 19).
"""
import itertools
import json
import os
import sys
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cascade as CA                                                    # noqa: E402
import devices as D                                                     # noqa: E402
import extract as X                                                     # noqa: E402

GJM = "GJM1555C1H%sWB01D"      # Murata's high-Q 0402 C0G, a measured file for each value
LQW = "LQW15AN%sG00D"          # Murata's 0402 wire-wound, measured


def caps(lo, hi):
    out = []
    for v in ["R10", "R20", "R30", "R40", "R50", "R60", "R70", "R80", "R90", "1R0", "1R2", "1R5", "1R8", "2R0", "2R2",
              "2R7", "3R3", "3R9", "4R7", "5R6", "6R8", "8R2", "100", "120", "150", "180", "220", "270", "330", "470"]:
        pf = float(v.replace("R", ".")) if "R" in v else float(v[:2]) * 10 ** int(v[2]) if len(v) == 3 else float(v)
        if v.startswith("R"):
            pf = float("0." + v[1:])
        if lo <= pf <= hi:
            out.append(("%gp" % pf if pf >= 1 else "0p%d" % round(pf * 10), GJM % v))
    return out


def inds(names):
    return [((n[:-1] + "n") if n.endswith("N") else n.replace("N", "n"), LQW % n) for n in names]


# the parts each chain may vary, and the values each may take (None: unfitted). The receive chain: the antenna's
# shunt choke, both gain blocks' input shunts (the makers' L1), the balun's two series capacitors into the
# demodulator, the blocks between the stages. The transmit chain: the modulator's block, the driver's input shunt
# and its block, the PA's input shunt, the block into the PA; the PA's output place C775 only at the maker's 0.3 pF
# or unfitted.
VARY = {
    "rx": {"L1350": inds(["3N9", "4N7", "5N6", "6N8", "8N2", "10N", "12N", "15N"]),
           "L811": inds(["2N7", "3N3", "3N9", "4N7", "6N8", "10N", "18N", "27N"]), "C1350": caps(1.0, 10.0),
           "L831": inds(["10N", "12N", "15N", "18N", "22N", "27N", "33N"]),
           "C850": caps(0.8, 4.7), "C851": caps(0.8, 4.7),
           "C813": caps(1.0, 47.0), "C822": caps(1.0, 47.0), "C833": caps(1.0, 47.0)},
    "tx": {"C745": caps(1.0, 47.0), "C752": caps(1.0, 47.0), "C763": caps(1.0, 47.0), "C773": caps(1.0, 47.0),
           "L761": inds(["10N", "12N", "15N", "18N", "22N", "27N", "33N"]),
           "C774": [None] + caps(0.1, 1.0), "C775": [None, ("0p3", GJM % "R30")]},
}

_FLOOR = {}


def apply(ovr):
    """put the values in place in the extraction's own part list (a process's private copy)"""
    B = X.board()
    for ref, val in ovr.items():
        if val is None:
            B["bom"].pop(ref, None)
            continue
        v, mpn = val
        row = list(B["bom"].get(ref) or [v, ref, B["fp"][ref][4], "", mpn])
        row[0], row[4] = v, mpn
        B["bom"][ref] = row


def floor(chain):
    if chain not in _FLOOR:
        if chain == "rx":
            r0 = CA.rx_gain(*CA.rx_reference(lines=False))
        else:
            r0 = CA.tx_gain(CA.tx_reference(lines=False))
        path = sum(CA.path_mm(a, b) for a, b in CA.PATHS[chain])
        _FLOOR[chain] = r0 - CA.line_loss_db(path)
    return _FLOOR[chain]


def gain(chain):
    if chain == "rx":
        c, load, _ = CA.rx_aslaid()
        return CA.rx_gain(c, load)
    c, _ = CA.tx_aslaid()
    return CA.tx_gain(c)


def score(chain, ovr):
    base = dict(X.board()["bom"])
    try:
        apply(ovr)
        g = gain(chain)
    finally:
        X.board()["bom"].clear()
        X.board()["bom"].update(base)
    d = g - floor(chain)
    f = CA.F_ALL
    band = d[(f >= 4.9e9) & (f <= 6.0001e9)].min()
    wide = d.min()
    s = min(band, wide + 1.0)
    return float(s), float(band), float(wide), g


def _job(args):
    chain, ovr = args
    s, band, wide, g = score(chain, ovr)
    f = CA.F_ALL
    pick = {"%.1f" % (x / 1e9): round(float(g[np.argmin(abs(f - x))]), 2) for x in (5.0e9, 5.2e9, 5.5e9, 5.8e9, 6.0e9)}
    return dict(ovr={k: (v[0] if v else "dnp") for k, v in ovr.items()}, score=s, band=band, wide=wide, gain=pick)


def board_values(chain):
    B = X.board()
    out = {}
    for ref in VARY[chain]:
        row = B["bom"].get(ref)
        out[ref] = (row[0], row[4]) if row else None
    return out


def procs():
    """a few processes, at the lowest priority (Jason, 2026-12-08: the machine's cores are for general use and other
    agents' work first)"""
    return int(os.environ.get("MATCH_PROCS", "6"))


def sens(chain):
    jobs = [(chain, {})] + [(chain, {ref: v}) for ref, vals in VARY[chain].items() for v in vals]
    with Pool(procs()) as p:
        rows = p.map(_job, jobs)
    base = rows[0]
    print("board's values: score %.2f (band %.2f, wide %.2f) %s" % (base["score"], base["band"], base["wide"], base["gain"]))
    best = {}
    for r in rows[1:]:
        (ref, v), = r["ovr"].items()
        if ref not in best or r["score"] > best[ref]["score"]:
            best[ref] = r
    for ref, r in sorted(best.items(), key=lambda kv: -kv[1]["score"]):
        print("  %-6s best %-6s score %+.2f (band %+.2f, wide %+.2f) %s" % (ref, r["ovr"][ref], r["score"], r["band"],
                                                                          r["wide"], r["gain"]))
    return rows


def search(chain, rounds=4):
    cur = {}
    with Pool(procs()) as p:
        best = p.map(_job, [(chain, {})])[0]
        print("start: score %.2f %s" % (best["score"], best["gain"]))
        for rnd in range(rounds):
            improved = False
            for ref, vals in VARY[chain].items():
                jobs = [(chain, dict(cur, **{ref: v})) for v in vals]
                rows = p.map(_job, jobs)
                r = max(rows, key=lambda x: x["score"])
                if r["score"] > best["score"] + 0.02:
                    best = r
                    cur[ref] = vals[rows.index(r)]
                    improved = True
                    print("  round %d: %s -> %s: score %+.2f (band %+.2f, wide %+.2f) %s" % (
                        rnd + 1, ref, r["ovr"][ref], r["score"], r["band"], r["wide"], r["gain"]))
            if not improved:
                break
    out = os.path.join(HERE, "out", "match_%s.json" % chain)
    json.dump(dict(best=best, values={k: (v[0], v[1]) if v else None for k, v in cur.items()}), open(out, "w"), indent=1)
    print("best: %s -> %s" % (best["ovr"], out))
    return best


def main():
    os.nice(19)
    a = sys.argv[1:]
    what, chain = a[0], a[1]
    if what == "sens":
        sens(chain)
    elif what == "search":
        search(chain)
    elif what == "eval":
        ovr = {}
        for kv in a[2:]:
            ref, v = kv.split("=")
            ovr[ref] = None if v == "dnp" else next(x for x in VARY[chain].get(ref, []) + caps(0.1, 47) if x and x[0] == v)
        print(_job((chain, ovr)))


if __name__ == "__main__":
    main()
