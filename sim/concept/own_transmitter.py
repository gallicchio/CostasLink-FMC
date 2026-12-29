#!/usr/bin/env python3
"""own_transmitter.py: a station that receives on one carrier while it sends on another. How far apart must its two antennas' signals be, what filter does that ask for, and what does the
filter cost in time?

    OMP_NUM_THREADS=1 ~/.local/micromamba/envs/em/bin/python sim/concept/own_transmitter.py          (half a minute)

docs/DESIGN_NOTES.md 19.3 asks for 98 dB between TX and RX, the transmitter's carrier under the receiver's noise, and leaves 40 to 60 of them to a channel filter outside the card.
Nobody had asked what such a filter does to the edge: it sits in the answer's path, in front of RX, and the card's 11.9 ns do not contain it (found 2026-12-29).

Five questions, each computed:
  1 the beat   the own carrier comes out of the demodulator as a tone at the carriers' difference. The arm takes some of it off (sim/baseband.py). What is left may take the part of the half
               step that the link has in reserve, with 6 dB held back as in the range budget. The transmitter counts with its peak, +20 dBm
  2 the noise  the transmitter's own noise far from its carrier falls on the receiver's channel, where no filter before RX can reach it: ADL5375 -153 dBm/Hz at its pins (its sheet, 5.8 GHz, 20 MHz
               from the carrier: taken to be the same at 500 MHz), and 23.5 dB of gain to +20 dBm at the jack; the amplifiers' own noise after the attenuator; the synthesizer's far noise is not in it
  3 the time   Butterworth and Chebyshev (0.1 dB) band-pass filters of 2 to 5 poles, as their low-pass equivalents. Delay: the last threshold of a one-step message, with the filter and without. Kept only
               if the point is within 0.15 of a step of its place when the logic takes it, so that a filter that rings is not chosen. No loss in the filter's resonators
  4 the squeeze  the own carrier passes the whole chain up to the mixer before the arm's filter takes it off. Near the mixer's 1 dB point it squeezes the wanted signal, by twice what it squeezes itself, and by a different
               amount for each point that the transmitter sends. The limit is 2 % of the wanted signal, with the attenuator at 0 dB (sim/circuit/rx_levels.json: 1 dB at -24.7 dBm at the jack, 5.8 GHz)
  5 the edges  question 1 takes the transmitter for a steady tone of its peak. Really it idles, 7 dB (3 x 3) or 11 dB (5 x 5) lower, and when it answers, the edges of its messages fall into the receiver's channel as well
Writes own_transmitter.json.
"""
import json
import math
import os

import numpy as np
from scipy import signal

import model as M

f, t = M.S["f"], M.S["t"]
NF_DB = 2.0
PEAK, DISH, ALLOW = 20.0, 24.0, 4.0
NEED = {"3x3": 32.1, "5x5": 36.2}
HELD = 6.0
free = lambda R: 0.5 * (1 - 10 ** (-R / 20))                             # noqa: E731  what R dB over the need leave of the half step


def fspl(d, fc=5.8e9):
    return 20 * math.log10(4 * math.pi * d * fc / 299792458.0)


def arm_db(split):
    r = np.abs(M.BB.receive(np.array([split, 0.0])))
    return float(-20 * np.log10(r[0] / r[1]))


def isolation(grid, d, split):
    """dB between TX jack and RX jack (antennas and filter together) that keeps the beat inside the reserve, and what the reserve is"""
    peak = PEAK + 2 * DISH - ALLOW - fspl(d)
    snr = peak - (-174 + 3 + 10 * math.log10(200e6))
    reserve = snr - NEED[grid] - HELD
    if reserve <= 0:
        return None
    idle = peak - float(M.corner_over_idle_db(M.GRIDS[grid]))
    at_jack = idle + 20 * math.log10(free(reserve) / M.A) + arm_db(split)
    return PEAK - at_jack, reserve


def edges(split):
    """{grid: dB over a steady tone of the peak}: the own transmitter while it sends messages, and while it idles, at the comparators, the carriers split Hz apart"""
    out, h, tilt = {}, M.BB.receive(f) / M.BB.receive(0.0), np.exp(2j * np.pi * split * 1e-9 * t)
    tx = M.BB.transmit(f) * M.S["h_rf"] / M.BB.transmit(0.0) / M.S["h_rf"][0]
    for g, k in M.GRIDS.items():
        peak = math.hypot(M.A + k, k)
        steady, worst = peak * abs(M.BB.receive(np.array([split]))[0] / M.BB.receive(0.0)), 0.0
        for i, j in M.messages(k):
            u = ((t >= 20) & (t < 40)) * (i + 1j * j)
            y = np.fft.ifft(np.fft.fft((M.A + np.fft.ifft(np.fft.fft(u) * tx)) * tilt) * h)
            worst = max(worst, float(np.abs(y[(t > 5) & (t < 70)]).max()))
        out[g] = dict(sending=20 * math.log10(worst / steady), idle=20 * math.log10(M.A / peak))
    return out


def squeeze(limit=0.02):
    """dB between TX jack and RX jack under which the own carrier squeezes the wanted signal by more than the limit"""
    p1 = json.load(open(os.path.join(M.HERE, "..", "circuit", "rx_levels.json")))["limits"]["5.80/0"]["demodulator 1 dB"]
    return PEAK - (p1 + 10 * math.log10(limit / (2 * (1 - 10 ** (-1 / 20))))), p1


def noise():
    """dBm/Hz at the TX jack, in the receiver's channel; the isolation at which it equals the receiver's own noise"""
    gain_all, corner_mod = 34.2, -3.5                                    # as laid at 5.8 GHz; the corner at the modulator's pins
    att = corner_mod + gain_all - PEAK
    mod = -153.0 + gain_all - att
    amps = -174 + 3.0 + (gain_all + 2.0)                                 # the driver's noise figure and what the attenuator and lines lose before it: a guess of 2 dB
    tot = 10 * math.log10(10 ** (mod / 10) + 10 ** (amps / 10))
    rx = -174 + NF_DB
    return dict(attenuator_db=att, modulator=mod, amplifiers=amps, total=tot, receiver=rx, equal_at_db=tot - rx, costs_1_db_at=tot - rx + 5.87)


def lowpass(kind, n, bw):
    wc = math.pi * bw                                                    # half of the 3 dB (or ripple) width
    b, a = signal.butter(n, wc, analog=True) if kind == "Butterworth" else signal.cheby1(n, 0.1, wc, analog=True)
    return lambda x: signal.freqs(b, a, worN=2 * np.pi * np.atleast_1d(np.asarray(x, float)))[1]


def track(H):
    """a one-step message on I at the comparators, 1 = one step"""
    u = np.clip((t - 5.0) / 0.3, 0, 1) - np.clip((t - 25.0) / 0.3, 0, 1)
    return np.fft.ifft(np.fft.fft(u) * H).real


def filters(split):
    base = M.BB.transmit(f) * M.S["h_rf"] * M.BB.receive(f)
    y0 = track(base)
    t0 = M.crossing(t[:2600], y0[:2600], 0.5)
    rows = []
    for kind in ("Butterworth", "Chebyshev"):
        for n in (2, 3, 4, 5):
            for bw in np.arange(250e6, 1.45e9, 50e6):
                h = lowpass(kind, n, bw)
                rej = float(-20 * np.log10(abs(h(split)[0]) / abs(h(0)[0])))
                y = track(base * h(f) / h(0)[0])
                tc = M.crossing(t[:2600], y[:2600], 0.5)
                k = int((tc + 1.3) / M.DT)
                off = float(abs(y[k] - 1))
                rows.append(dict(kind=kind, poles=n, width_MHz=bw / 1e6, rejection_db=rej, adds_ns=float(tc - t0), off=off, edge_ns=float(M.crossing(t[:2600], y[:2600], 0.9) - M.crossing(t[:2600], y[:2600], 0.1)),
                                 worst_after=float(np.abs(y[k:int(22 / M.DT)] - 1).max())))
    return rows


def main():
    res = dict(what="sim/concept/own_transmitter.py: computed from data sheets, the chain as laid and the range budget; nothing measured", noise=noise(), arm_db={}, isolation={}, least={}, filters={})
    res["squeeze"] = dict(zip(("isolation_for_2_percent_db", "demodulator_1_db_at_the_jack_dbm"), squeeze()))
    print("the own carrier squeezes the wanted signal by less than 2 %% from %.0f dB on (the mixer's 1 dB point: %.1f dBm at the jack)" % squeeze())
    print("noise of the own transmitter in the receiver's channel:", {k: round(v, 1) for k, v in res["noise"].items()})
    for split in (500e6, 700e6, 900e6):
        s = "%d" % (split / 1e6)
        res["arm_db"][s] = arm_db(split)
        res.setdefault("edges", {})[s] = e = edges(split)
        print("%s MHz: against a steady tone of its peak the own transmitter is %s" % (s, "; ".join("%s: %+.1f dB while it sends, %+.1f while it idles" % (g, q["sending"], q["idle"]) for g, q in e.items())))
        for g in NEED:
            for d in (300.0, 1000.0):
                r = isolation(g, d, split)
                res["isolation"]["%s, %d m, %s MHz" % (g, d, s)] = r
                print("%s at %4d m, carriers %s MHz apart: the arm takes %.1f dB; TX to RX must be %s" % (g, d, s, res["arm_db"][s], "%.0f dB (the link has %.1f dB in reserve)" % r if r else "-: the link has no reserve"))
        rows = filters(split)
        good = [r for r in rows if r["off"] < 0.15 and r["worst_after"] < 0.2]
        res["filters"][s] = rows
        for need in (10, 15, 20, 25, 30, 35, 40, 50):
            ok = [r for r in good if r["rejection_db"] >= need]
            if not ok:
                print("   %s MHz: no filter of up to 5 poles gives %d dB and lets the message be taken in time" % (s, need))
                res["least"]["%s MHz, %d dB" % (s, need)] = None
                continue
            b = min(ok, key=lambda r: r["adds_ns"])
            res["least"]["%s MHz, %d dB" % (s, need)] = b
            print("   %s MHz, %d dB: %s, %d poles, %d MHz wide, adds %.2f ns; edge %.2f ns; %.2f of a step off when taken" % (s, need, b["kind"], b["poles"], b["width_MHz"], b["adds_ns"], b["edge_ns"], b["off"]))
    json.dump(res, open(os.path.join(M.HERE, "own_transmitter.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
