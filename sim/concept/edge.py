#!/usr/bin/env python3
"""edge.py - the received edge, 10 to 90 % at the comparators, with the copper of every baseband node in it: rev A's, whose measured edge was
twice its model's, and this board's; and what this board's 0.5 pF across each amplifier's feedback does to the decisions.

    python3 sim/concept/edge.py            # prints everything, writes edge.json; 10 seconds

Rev A (CostasLink-PYNQ-Z2). Its model (docs/TRAJECTORIES.md) took 10 pF behind the 200 ohm of each header line and 3 pF at the transmit ladder's 240 ohm
node. The track lengths below are read from its board file. A 0.15 mm track 0.21 mm over ground is 0.085 pF/mm (72 ohm, eps_eff 3.1); a pad 0.22 pF/mm2; a
header pin 1 pF, a via 0.3 pF (both by hand); the modulator's pin 2 pF (a guess: its sheet gives none). Computed, not measured: what would confirm it is
in NOTES.md.

This board: sim/baseband.py, with the RF chains as laid. The decisions: the same messages three ways, with the plain poles every simulation had until
2026-12-28, with the four places C860, C861, C870, C871 empty as they were until then, and with the 0.5 pF they hold now."""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
for d in ("sim", "sim/aslaid", "gen", "docs"):
    sys.path.insert(0, os.path.join(ROOT, d))
import baseband as BB                                                   # noqa: E402

PF_MM, PF_MM2, PF_PIN, PF_VIA = BB.PF_MM, BB.PF_MM2, 1.0, BB.PF_VIA
N, DF = 1 << 15, 1e6
f = np.fft.fftfreq(N, 1 / (N * DF))
s = 2j * np.pi * f
DT = 1e9 / (N * DF)                                                     # ns


def one(p):
    return 1 / (1 + 1j * f / p)


def edge(h, rise=0.0):
    """(10 to 90 %, 0.2 to 0.4 of the step, when it passes 0.4, overshoot in %) of a step through h; ns"""
    x = np.zeros(N)
    x[1000:N // 2] = 1.0
    if rise:
        h = h * one(0.35 / (rise * 1e-9))
    y = np.fft.ifft(np.fft.fft(x) * h).real
    y = y[:12000] / y[9000:11000].mean()
    t = (np.arange(12000) - 1000) * DT
    k = np.argmax(y >= 0.97)

    def at(q):
        j = np.argmax(y[:k + 1] >= q)
        return t[j - 1] + (q - y[j - 1]) / (y[j] - y[j - 1]) * DT
    return dict(rise=round(at(0.9) - at(0.1), 2), mid=round(at(0.4) - at(0.2), 2), at04=round(at(0.4), 2), over=round(100 * (y.max() - 1), 1))


# ---- rev A: (mm of 0.15 mm track, mm2 of pads, header pins, vias), read from its board file
REVA = dict(I0=(37.2, 0.3, 1, 3), I1=(109.5, 0.3, 1, 6), Q0=(117.2, 0.3, 1, 11), Q1=(150.8, 0.3, 1, 15), I=(133.1, 1.2, 0, 10), Q=(58.9, 1.6, 0, 6))
REVA_PF = {k: PF_MM * a + PF_MM2 * b + PF_PIN * c + PF_VIA * d for k, (a, b, c, d) in REVA.items()}


def ladder(ax, host_pf, bits=(0, 1)):
    """rev A's transmit ladder: each bit through 200 ohm (and 25 of the pin) into its header line, 2.2 kohm to the node"""
    rg = dict(I=300.0, Q=1 / (1 / 348 + 1 / 4700))[ax]
    y, v = 1 / rg + s * (REVA_PF[ax] + 2.0) * 1e-12, 0
    for k in (0, 1):
        yh = 1 / 225.0 + s * (host_pf + REVA_PF["%s%d" % (ax, k)]) * 1e-12
        z = 2200 + 1 / yh
        y, v = y + 1 / z, v + (k in bits) / 225.0 / yh / z
    return (v / y) / (v / y)[0]


def reva():
    rest = one(750e6) * one(390e6) * one(94e6)
    out = {"its own model": edge(one(1 / (2 * np.pi * 2.0e-9)) * one(1 / (2 * np.pi * 0.72e-9)) * rest)}
    for host in (5.0, 10.0, 20.0):
        for ax in "IQ":
            out["as laid, %s, %g pF on the PYNQ" % (ax, host)] = edge(ladder(ax, host) * rest)
    return out


# ---- this board
def revc():
    import readme_figures as rf
    rfi, rf0 = rf.iq_chain(5.8e9)
    H = rfi(5.8e9 + np.clip(f, -2e9, 2e9)) / rf0
    out = {"plain poles": edge(H * one(750e6) / (1 + s * 40 * 3e-12) * one(390e6) * one(320e6), 0.24)}
    for name, k, fitted in (("as built", 1.0, BB.CF_FITTED), ("with the four places empty", 1.0, 0.0), ("stress: five times every stray capacitance", 5.0, BB.CF_FITTED)):
        out[name] = edge(BB.transmit(f, k * BB.PIN) * H * BB.receive(f, fitted, k), 0.24)
        out[name]["pF"] = dict(modulator_pin=round(k * BB.PIN, 1), summing_node=round(k * BB.SUMMING, 1), leg=round(k * BB.LEG, 1))
    return out


# ---- what it does to the decisions
def concept_model():
    """sim/concept/model.py by its path: gen/ has a model.py of its own, and readme_figures has loaded it"""
    if "concept_model" not in sys.modules:
        import importlib.util
        spec = importlib.util.spec_from_file_location("concept_model", os.path.join(HERE, "model.py"))
        sys.modules["concept_model"] = m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
    return sys.modules["concept_model"]


def decisions(kind, runs=200):
    """both grids at an idle of 25 dB, each way: how far a message overshoots, how near the return comes to the far
    threshold (0.5 of a step), how long another message's pattern shows, how many of `runs` of each message show another pattern after the return"""
    M = concept_model()
    S = M.S
    keep = {k: S[k] for k in ("tx_pole", "rx_pole")}
    fs = S["f"]
    if kind == "plain poles":
        S["tx_pole"] = 1 / (1 + 1j * fs / 750e6) / (1 + 2j * np.pi * fs * 40 * 3e-12)
        S["rx_pole"] = 1 / (1 + 1j * fs / 390e6) / (1 + 1j * fs / 320e6)
    else:
        S["tx_pole"], S["rx_pole"] = BB.transmit(fs), BB.receive(fs, 0.0 if "empty" in kind else BB.CF_FITTED)
    out = {}
    try:
        H2 = np.abs(S["rx_pole"]) ** 2
        enbw = H2.sum() * abs(fs[1] - fs[0]) / 2
        sg = float(M.sigma(25.0)) * math.sqrt(enbw / M.ENBW)
        nu0 = math.sqrt((H2 * fs ** 2).sum() / H2.sum())
        out["noise bandwidth, MHz"] = round(enbw / 1e6)
        u = math.sqrt(2 * math.log(4 * nu0 * 3600))
        out["idle needs, dB, for one false event an hour"] = round(25.0 + 20 * math.log10(u * sg / (0.5 + M.HYST)), 1)
        t = S["t"] - M.T0
        rng = np.random.default_rng(7)
        for name, n in M.GRIDS.items():
            tr = M.mean_tracks(n)
            over = back = other = last = 0.0
            false = 0
            for (i, j), (I, Q) in tr.items():
                for v, m in ((I, i), (Q, j)):
                    if m:
                        over, back = max(over, (np.sign(m) * v).max() - abs(m)), max(back, -(np.sign(m) * v).min())
                a, b = M.cell(I, n), M.cell(Q, n)
                out_ = (t > 0) & (t < 12)
                mine = (a == i) & (b == j)
                other = max(other, (out_ & ~mine & ~((a == 0) & (b == 0))).sum() * M.DT)
                last = max(last, t[np.argmax(out_ & mine)])
                z = [np.fft.ifft(np.fft.fft(rng.standard_normal((runs, S["N"])), axis=1) * S["rx_pole"], axis=1).real for _ in (0, 1)]
                w = [M.cell(v + sg * x / x.std(), n) for v, x in zip((I, Q), z)]
                home = (np.argmax((t > M.HOLD + 1) & (a == 0) & (b == 0)))
                bad = (((w[0] != 0) | (w[1] != 0)) & ~((np.sign(w[0]) == np.sign(i)) & (np.sign(w[1]) == np.sign(j))) &
                       ~(((w[0] == 0) | (np.sign(w[0]) == np.sign(i))) & ((w[1] == 0) | (np.sign(w[1]) == np.sign(j)))))
                false += int(bad[:, home:home + 600].any(axis=1).sum())
            out[name] = dict(overshoot_steps=round(float(over), 2), return_passes_the_idle_by_steps=round(float(back), 2), another_pattern_shows_ns=round(float(other), 2),
                             last_message_arrives_ns=round(float(last), 2), returns_that_show_the_far_side="%d of %d" % (false, runs * len(tr)))
    finally:
        S.update(keep)
    return out


if __name__ == "__main__":
    r = dict(rev_a=reva(), rev_c=revc(), rev_a_pF={k: round(v, 1) for k, v in REVA_PF.items()},
             rev_a_measured="11.5 to 15.8 ns, a flip 12 to 13 ns (its BRINGUP_LOG 4.85, 4.86)")
    for b in ("rev_a", "rev_c"):
        for k, v in r[b].items():
            print("%s  %-46s 10 to 90 %% %5.2f ns, 0.2 to 0.4 %4.2f, passes 0.4 at %5.2f, overshoot %4.1f %% %s" % (b, k, v["rise"], v["mid"], v["at04"], v["over"], v.get("pF", "")))
    r["decisions_at_an_idle_of_25_dB"] = {}
    for kind in ("plain poles", "the four places empty", "as built"):
        r["decisions_at_an_idle_of_25_dB"][kind] = d = decisions(kind)
        print("%s:" % kind)
        for k, v in d.items():
            print("    %s: %s" % (k, v))
    json.dump(r, open(os.path.join(HERE, "edge.json"), "w"), indent=1)
