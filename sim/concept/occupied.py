#!/usr/bin/env python3
"""occupied.py: how wide is what the card sends? The number a licence office asks for, and what a neighbour on the band meets.

    OMP_NUM_THREADS=1 ~/.local/micromamba/envs/em/bin/python sim/concept/occupied.py          (a few seconds)

A message is a step on the I/Q plane, held for 20 ns, and back. Its edge is quick because the answer must be, so the step's spectrum falls only as 1/f^2 until the transmit chain's own filters take over (the drive network, the
modulator and the RF chain as laid: baseband.transmit and h_rf of model.py). The power is the grid's corner at +20 dBm at the TX jack, a dish of 24 dBi. Messages are random, so what they add to the bare carrier is noise-like, with
    density = rate x mean |step|^2 x |spectrum of one message|^2.
The power amplifier's bending is not in it: it adds shoulders some 30 dB or more under the middle. Mean power in 1 MHz, not peak. Writes occupied.json. Computed, nothing measured."""
import json
import math
import os

import numpy as np

import model as M

PEAK_W, DISH = 0.1, 24.0
RATES = {"10 000 a second": 1e4, "100 000 a second": 1e5, "1 million a second": 1e6, "one after the other": 5e7}


def main():
    f, dt = M.S["f"], M.DT * 1e-9
    n = len(f)
    t = np.arange(n) * dt
    u = ((t >= 0) & (t < M.HOLD * 1e-9)).astype(float)
    P = np.fft.fft(u) * dt * M.BB.transmit(f) * M.S["h_rf"] / M.BB.transmit(0.0) / M.S["h_rf"][0]      # one message of one step, s
    df = f[1] - f[0]
    o = np.argsort(f)
    fs, p2 = f[o], np.abs(P[o]) ** 2
    out = dict(what="sim/concept/occupied.py: computed from the transmit chain as laid; +20 dBm at the grid's corner, 24 dBi; mean power", grids={})
    for g, k in M.GRIDS.items():
        steps = np.mean([i * i + j * j for i, j in M.messages(k)])
        corner = (M.A + k) ** 2 + k ** 2
        watt = PEAK_W / corner                                          # of one step squared
        e = steps * watt * p2                                           # J/Hz a message
        tot = np.cumsum(e) * df
        lo, hi = (float(np.interp(q * tot[-1], tot, fs)) for q in (0.005, 0.995))
        env = np.maximum.accumulate(e[fs >= 0][::-1])[::-1]             # the envelope of the lobes, above the carrier
        fp = fs[fs >= 0]
        row = dict(idle_dbm=round(10 * math.log10(1e3 * watt * M.A ** 2), 1), message_energy_nJ=round(float(tot[-1]) * 1e9, 3), width_99_percent_MHz=round((hi - lo) / 1e6), width_10dB_edge_MHz=None, rates={})
        for name, r in RATES.items():
            d = 10 * np.log10(np.maximum(env * r * 1e6 * 1e3, 1e-30)) + DISH                # dBm in 1 MHz, radiated
            at = {str(x): round(float(np.interp(x * 1e6, fp, d)), 1) for x in (20, 50, 137, 250, 500, 1000)}
            under = float(fp[np.argmax(d < -27.0)]) if (d < -27.0).any() else None
            row["rates"][name] = dict(modulated_dbm=round(10 * math.log10(1e3 * float(tot[-1]) * r), 1), eirp_dbm_per_MHz_at_offset_MHz=at, under_minus27_beyond_MHz=round(under / 1e6) if under else None)
        r27 = 10 ** ((-27.0 - DISH - 10 * math.log10(float(np.interp(137e6, fp, env)) * 1e9)) / 10)
        row["messages_a_second_for_minus27_at_137_MHz"] = round(r27)
        out["grids"][g] = row
        print(g, json.dumps(row, indent=1))
    json.dump(out, open(os.path.join(M.HERE, "occupied.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
