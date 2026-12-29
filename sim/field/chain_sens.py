#!/usr/bin/env python3
"""What the field solve's longer part does to the two chains: every series part of both 5 GHz paths gets the extra 0.075 pF a pad and 0.20 nH that
chain_check.py found for one 0402 over the relief window (sim/field/CHAIN_CHECK.md), and half and one and a half times that.

    ~/.local/micromamba/envs/em/bin/python sim/field/chain_sens.py [BOARD]          (half a minute; writes chain_sens.json)

The parts between two nets of a path count, not the shunts. Computed; the pad and part values of one part on an ideal line are used for all of them."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "sim", "aslaid"), os.path.join(ROOT, "gen")]
os.environ["ASLAID_PCB"] = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(ROOT, "hardware", "CostasLink-FMC.kicad_pcb")
import numpy as np                                                      # noqa: E402
import cascade as K                                                     # noqa: E402
import extract                                                          # noqa: E402

X, D = K.X, K.D
PAD_CAP, PART_Z = X.pad_cap, D.part_z
MORE_C, MORE_L = 0.075e-12, 0.20e-9                                     # field less circuit, chain_check_result.json, relief, 0.05 mm mesh


def series(nets):
    by = {}
    for p in extract.board()["pad"]:
        by.setdefault(p["ref"], {})[p["num"]] = p["net"]
    return {r for r, q in by.items() if r[0] in "CR" and {"1", "2"} <= set(q) and q["1"] in nets and q["2"] in nets}


def chains(k, parts):
    X.pad_cap = lambda p, h: PAD_CAP(p, h) + (k * MORE_C if p["ref"] in parts else 0)

    def part(ref, v, fp, mpn=""):
        z, t = PART_Z(ref, v, fp, mpn=mpn)
        return ((lambda f: z(f) + 2j * np.pi * f * k * MORE_L), t) if ref in parts else (z, t)
    D.part_z = part
    c, l, _ = K.rx_aslaid()
    rx = K.rx_gain(c, l)
    c, _ = K.tx_aslaid()
    return {"rx": rx, "tx": K.tx_gain(c)}


def main():
    f = K.F_ALL / 1e9
    m = (f >= 4.9) & (f <= 6.0)
    goal = {"rx": K.rx_gain(*K.rx_reference(lines=False)), "tx": K.tx_gain(K.tx_reference(lines=False))}
    for n in goal:                                                      # the makers' circuits joined by the paths' own length of line
        goal[n] = goal[n] - K.line_loss_db(sum(K.path_mm(a, b) for a, b in K.PATHS[n]))
    parts = series(set(K.RX_NETS)) | series(set(K.TX_NETS))
    print("series parts:", " ".join(sorted(parts)))
    out, base = {"parts": sorted(parts), "more_pF_a_pad": MORE_C * 1e12, "more_nH": MORE_L * 1e9, "times": {}}, None
    for k in (0, 0.5, 1.0, 1.5):
        g = chains(k, parts)
        base = base or g
        out["times"]["%g" % k] = {}
        for n in ("rx", "tx"):
            short, d = (goal[n] - g[n])[m], (g[n] - base[n])[m]
            i = int(np.argmax(short))
            r = {"gain_db": {"%.2f" % q: round(float(g[n][int(np.argmin(abs(f - q)))]), 2) for q in (4.9, 5.0, 5.25, 5.5, 5.75, 5.8, 6.0)},
                 "worst_short_db": round(float(short[i]), 2), "worst_at_ghz": round(float(f[m][i]), 3),
                 "change_db": [round(float(d.min()), 2), round(float(d.max()), 2)], "spread_in_band_db": round(float(np.ptp(g[n][m])), 2)}
            out["times"]["%g" % k][n] = r
            print("%.1f x  %s " % (k, n), " ".join("%s:%.1f" % q for q in r["gain_db"].items()), "| worst %.1f dB short at %.2f GHz | change %+.2f to %+.2f dB | "
                  "spread 4.9 to 6.0 GHz %.1f dB" % (r["worst_short_db"], r["worst_at_ghz"], *r["change_db"], r["spread_in_band_db"]))
    json.dump(out, open(os.path.join(HERE, "chain_sens.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
