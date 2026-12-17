#!/usr/bin/env python3
"""Reproduce the >=1 dB device-model sensitivities in the as-laid cascade."""
import copy
import json
import math
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2] / "project"
os.chdir(ROOT)
sys.path.insert(0, str(ROOT / "sim/aslaid"))
import cascade as CA
import circuit as C
import devices as D

OUT = Path(__file__).with_name("device_sensitivity.json")
F = CA.F_ALL
CORE = (F >= 4.9e9) & (F <= 6.0001e9)


def pe_model(phase_deg=0.0, rl_db=16.0, tau_ps=120.0):
    def model(f):
        ghz = f / 1e9
        il = np.interp(ghz, [1.0, 2.2, 4.0, 6.0, 7.0], [1.6, 1.9, 2.15, 2.6, 2.9])
        t = 10 ** (-il / 20) * np.exp(-1j * 2 * np.pi * f * tau_ps * 1e-12)
        r = 10 ** (-rl_db / 20) * np.exp(1j * np.radians(phase_deg))
        return C.s2y(np.array([[r, t], [t, r]]))
    return model


def replace_dsa(c, info, chain, model):
    pins = ("U820.5", "U820.14") if chain == "rx" else ("U750.5", "U750.14")
    wanted = tuple(info["pad"][p] for p in pins)
    hits = [i for i, (nodes, fn) in enumerate(c.els) if nodes == wanted]
    if len(hits) != 1:
        raise RuntimeError((chain, "DSA", hits))
    nodes, fn = c.els[hits[0]]
    c.els[hits[0]] = (nodes, model)


def summary(g, base):
    delta = g - base
    i = int(np.argmax(np.abs(np.where(CORE, delta, 0))))
    return {"max_abs_change_db": float(abs(delta[i])), "at_ghz": float(F[i] / 1e9),
            "signed_change_db": float(delta[i]),
            "gain": {f"{x / 1e9:.2f}": float(g[np.argmin(abs(F - x))])
                     for x in (4.9e9, 5.0e9, 5.1e9, 5.2e9, 5.5e9, 5.8e9, 6.0e9)}}


def main():
    out = {}
    for chain in ("rx", "tx"):
        if chain == "rx":
            base_c, load, info = CA.rx_aslaid()
            base = CA.rx_gain(base_c, load)
        else:
            base_c, info = CA.tx_aslaid()
            load = None
            base = CA.tx_gain(base_c)
        rows = {}
        for rl in (16.0, 10.0):
            for phase in range(0, 360, 30):
                key = f"RL{rl:g}_phase{phase}"
                c = copy.deepcopy(base_c)
                replace_dsa(c, info, chain, pe_model(phase, rl))
                g = CA.rx_gain(c, load) if chain == "rx" else CA.tx_gain(c)
                rows[key] = summary(g, base)
        for tau in (60.0, 180.0):
            key = f"delay{tau:g}ps"
            c = copy.deepcopy(base_c)
            replace_dsa(c, info, chain, pe_model(0, 16, tau))
            g = CA.rx_gain(c, load) if chain == "rx" else CA.tx_gain(c)
            rows[key] = summary(g, base)
        out[chain] = {"PE43711": rows}
        print(chain, "PE43711 worst", json.dumps(sorted(rows.items(), key=lambda kv: kv[1]["max_abs_change_db"], reverse=True)[:4]), flush=True)

    # ADL5375 output reflection phase: preserve its magnitude and frequency slope, sweep an unknown offset.
    original_zout = D.adl5375_zout
    base_c, info = CA.tx_aslaid()
    base = CA.tx_gain(base_c)
    rows = {}
    try:
        for offset in range(0, 360, 30):
            def zout(f, offset=offset):
                g = f / 1e9
                rl = float(np.interp(g, [a for a, b in D.ADL5375_RL], [b for a, b in D.ADL5375_RL]))
                mag = 10 ** (-rl / 20)
                phase = -math.radians(90 + 60 * g / 6.0 + offset)
                gam = mag * np.exp(1j * phase)
                return 50 * (1 + gam) / (1 - gam)
            D.adl5375_zout = zout
            c, info = CA.tx_aslaid()
            rows[f"offset{offset}"] = summary(CA.tx_gain(c), base)
    finally:
        D.adl5375_zout = original_zout
    out["tx"]["ADL5375_output"] = rows
    print("tx ADL5375 output worst", json.dumps(sorted(rows.items(), key=lambda kv: kv[1]["max_abs_change_db"], reverse=True)[:4]), flush=True)
    OUT.write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
