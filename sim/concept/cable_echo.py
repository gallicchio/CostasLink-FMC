#!/usr/bin/env python3
"""cable_echo.py: the echo that an antenna's own cable makes, and what it does to the clockless decision.

    OMP_NUM_THREADS=1 ~/.local/micromamba/envs/em/bin/python sim/concept/cable_echo.py          (30 s)

A wave comes down the cable to the RX jack. The card returns a little of it, the antenna returns a little of that, and a copy arrives one round trip of
the cable late (3.92 ns/m each way in LMR-400). The transmit end does the same between the power amplifier and its antenna. So a link has two such copies
in a row, and with equal cables they come at the same moment and may add. over_the_air.py says what a copy later than 0.4 ns costs; here is how strong these are:

    copy, dB = the card's return at the jack + the antenna's return - twice the cable's loss

The card's return is the whole board as laid, every device in place (sim/aslaid/cascade.py), at the two bands. Until 2026-12-29 both jacks' blocks were 100 pF and
the first amplifier's shunt 18 nH, as the makers draw them; now 1.5 pF and 2.7 nH (gen/blocks2.py). The antenna's return is taken as 14 dB (a good dish or
panel by its sheet; the lab's two grids measure 12 to 16, measured_air.py), and 20 dB as what a selected or tuned one does. Computed; nothing is measured. Writes cable_echo.json.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.join(ROOT, "sim", "aslaid"), os.path.join(ROOT, "gen")]

NS_M, DB_M = 3.92, 0.35                                                 # LMR-400: its sheet, at 5.8 GHz (docs/ROOF_AND_LAB.md)
BANDS = {"5.25 GHz": (5.15e9, 5.35e9), "5.8 GHz": (5.725e9, 5.85e9)}
OLD = {"C1350": ("100p", "GCM1555C1H101FA16D"), "C1300": ("100p", "GCM1555C1H101FA16D"), "L811": ("18n", "LQW15AN18NG00D")}


def jacks(ovr=None):
    """the worst return in each band at the two antenna jacks, dB, of the board as laid (with ovr's parts instead)"""
    import cascade as CA
    import extract as X
    bom = X.board()["bom"]
    keep = {r: bom[r] for r in (ovr or {})}
    for r, (v, mpn) in (ovr or {}).items():
        bom[r] = (v,) + tuple(keep[r][1:4]) + (mpn,) + tuple(keep[r][5:])
    out = {}
    for name, c, port in (("RX", CA.rx_aslaid()[0], "RXANT"), ("TX", CA.tx_aslaid()[0], "TXANT")):
        n = c.ports[port][0]
        r = 20 * np.log10(np.abs([c.drive_port(f, port)[n] - 1 for f in CA.F_ALL]))
        out[name] = {b: float(r[(CA.F_ALL >= lo - 3e7) & (CA.F_ALL <= hi + 3e7)].max()) for b, (lo, hi) in BANDS.items()}
    bom.update(keep)
    return out


def main():
    import over_the_air as OA
    res = {"what": "sim/concept/cable_echo.py; computed", "ns_per_m": NS_M, "db_per_m": DB_M, "jacks": {}, "rows": []}
    sets = {"100 pF, 18 nH": jacks(OLD), "as built": jacks(),
            "with the 3D solve": json.load(open(os.path.join(ROOT, "sim", "field", "chain_card.json")))["worst"]["the card, 3D stretch"]}      # sim/field/chain_check.py card
    base = OA.echo([])[0]
    for k, j in sets.items():
        res["jacks"][k] = j
        print("%-14s the card's return: RX jack %s; TX jack %s" % (k, *("  ".join("%s %.1f dB" % (b, v) for b, v in j[e].items()) for e in ("RX", "TX"))))
    print("\ncopies against the direct wave, both ends' cables alike; what is eaten of the half step (0.50 is all of it; without a copy %.2f / %.2f) and what both cures leave of it"
          % (max(base["3x3"]), max(base["5x5"])))
    for band in BANDS:
        for ant in (14.0, 20.0):
            for k, j in sets.items():
                for m in (0.3, 1.0, 3.0, 10.0, 20.0):
                    dbs = [j[e][band] - ant - 2 * DB_M * m for e in ("RX", "TX")]
                    a = sum(10 ** (x / 20) for x in dbs)                    # the worst: both in step
                    worst, left = {"3x3": 0.0, "5x5": 0.0}, {"3x3": 9.0, "5x5": 9.0}
                    for ph in np.arange(12) / 12:
                        tau = 2 * m * NS_M + ph / OA.FC * 1e9
                        e, c = OA.echo([(a, tau)])[0], OA.cured([(a, tau)])
                        for g in worst:
                            worst[g], left[g] = max(worst[g], *e[g]), min(left[g], c[g])
                    res["rows"].append(dict(band=band, antenna_db=ant, card=k, metres=m, late_ns=2 * m * NS_M, copies_db=dbs, together_db=float(20 * np.log10(a)), eats=worst, cured_leaves=left))
                    if band == "5.8 GHz" or ant == 14.0:
                        print("%s, antenna %2.0f dB, %-14s %4.1f m: copies %5.1f and %5.1f dB, together at most %5.1f, %5.1f ns late: eats %.2f / %.2f; with both cures %.2f / %.2f is left" % (
                            band, ant, k, m, *dbs, 20 * np.log10(a), 2 * m * NS_M, worst["3x3"], worst["5x5"], left["3x3"], left["5x5"]))
    json.dump(res, open(os.path.join(HERE, "cable_echo.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
