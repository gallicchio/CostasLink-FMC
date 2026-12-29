#!/usr/bin/env python3
"""points.py: where each point of the grid really lands at the comparators, with everything the parts do to it, and how much of the half step is left.

    OMP_NUM_THREADS=1 ~/.local/micromamba/envs/em/bin/python sim/concept/points.py          (half a minute)

Until 2026-12-29 the budget held noise, the chain's ringing, the windows' tolerance and echoes. It did not hold the oscillators' phase noise, the mixers'
quadrature errors, or the modulator's carrier leak. They count, because the grid's far corner stands 3.6 steps from the origin and a threshold half a step
from a point: 1 degree there is 0.06 of a step. Everything here is computed; nothing is measured.

What is in it, in steps of the grid (at the modulator a step is -14.7 dBm: sim/circuit/tx_levels.json):
  pairs        each of the four pairs of an axis is 1/4 of its span; 0.8 % rms from pair to pair (1 % resistors, and 2 % between pairs as in tx_levels.py: a guess)
  modulator    ADL5375: sideband -40 dBc at 5.8 GHz (figure 11, 25 C), of which 0.1 dB is taken as unequal size and the rest, 0.9 degrees, as a wrong angle
  leak         ADL5375: carrier feedthrough -21 dBm at 5.8 GHz untrimmed (figure 9): half a step. Trimmed to nothing at one temperature it comes back to
               -24 dBm at +60 C and -27 dBm at -65 C from there (figure 10): 0.0057 and 0.0037 of a step for each degree C, at an unknown phase
               Its table (page 5, 5.8 GHz, typical) says -19.5 dBm untrimmed, -38 dBc, -0.5 degrees and -0.05 dB: a little more leak, a little less angle than taken here
  squeeze      the power amplifier at +20 dBm: the corner by 0.32 dB, others as the square of their size (third order: tx_levels.py, the pessimistic of its two)
  demodulator  ADL5380: -1.25 degrees (-0.9 to -1.5) and 0.08 dB (0.02 to 0.16) at 5.8 GHz (figures 72 and 75). The modulator's angle has no sign in its sheet: here it adds
  ringing      where the point is when the logic takes it, 1.3 ns after the first comparator, less where it ends (the chain as laid: model.py)
  windows      each edge 0.016 (3 x 3) or 0.02 (5 x 5) of a step rms after its comparator has been swept, 0.035 with 20 C of drift (sim/circuit/baseband_mc.py, 1 km)
  phase        both synthesizers and their references, less what the 3.1 kHz carrier loop follows: 1.17 degrees rms (sim/twtt/ref_noise.py, TCXO; 1.0 with rev C's Si549)
  noise        the link's, one axis (model.sigma)
The carrier loop turns the picture until the idle has no Q, the level loop gives the idle its size, as they do on the board. Then the thresholds, two ways:
  idle         where the drawing has them: +-0.5 and +-1.5 steps from the idle
  messages     half way between the two rows of points that each parts, as they arrive (docs/BRINGUP.md, section 2)
Writes points.json.
"""
import json
import math
import os

import numpy as np
from scipy.stats import norm

import model as M

HERE = M.HERE
STEP_DBM = -3.5 - 20 * math.log10(math.hypot(M.A + 2, 2))                # the 5 x 5 corner leaves the modulator at -3.5 dBm (1.8 V banks)
LEAK_C = 10 ** ((-24 - STEP_DBM) / 20) / 60.0                            # steps for each degree C, warmer
LEAK_RAW = 10 ** ((-21 - STEP_DBM) / 20)
SQUEEZE_DB = 0.32
PHASE_DEG = 1.17
TAKE = 1.3
SNR_CORNER_1KM = 44.3
BOARDS = 4000


def ringing(n):
    """{message: v - m when the logic takes it}"""
    t = M.S["t"] - M.T0
    out = {}
    for m, (i, q) in M.mean_tracks(n).items():
        v = i + 1j * q
        k = int(np.argmax(np.maximum(np.abs(v.real), np.abs(v.imag)) > 0.5))
        out[m] = v[k + int(TAKE / M.DT)] - (m[0] + 1j * m[1])
    return out


class Grid:
    def __init__(self, name):
        n = M.GRIDS[name]
        self.name, self.n = name, n
        self.ms = [(0, 0)] + [(i, j) for i in range(-n, n + 1) for j in range(-n, n + 1) if (i, j) != (0, 0)]
        self.ij = np.array(self.ms, float)
        r = ringing(n)
        self.ring = np.array([r.get(m, 0.0) for m in self.ms], complex)
        self.edges = np.arange(-n + 0.5, n)                              # in steps from the idle, each axis

    def received(self, rng, B, on, dT=0.0):
        """the settled points of B boards, less the idle's nominal place: (B, messages) complex. on: the set of what is not perfect"""
        def r(name, sd):
            return rng.normal(0, sd, B) if name in on else np.zeros(B)
        i, j = self.ij[:, 0], self.ij[:, 1]
        # four pairs make each axis; level k of -2..2 is reached by turning k + 2 of them over
        lev = []
        for ax in (i, j):
            e = rng.normal(0, 0.008, (B, 4)) if "pairs" in on else np.zeros((B, 4))
            sg = np.where(np.arange(4)[None, :] < (ax + 2)[:, None], 0.5, -0.5)       # (messages, 4)
            lev.append((sg[None] * (1 + e[:, None, :])).sum(2))
        s = (M.A + lev[0]) + 1j * lev[1]
        if "modulator" in on:
            g, ph = 10 ** (0.1 / 20), math.radians(0.93)
            s = s.real + 1j * g * np.exp(1j * ph) * s.imag
        d = 0.0
        if "leak" in on:
            d = LEAK_C * abs(dT) * np.exp(2j * np.pi * rng.random(B))[:, None]
        if "raw leak" in on:
            d = LEAK_RAW * np.exp(2j * np.pi * rng.random(B))[:, None]
        s = s + d
        if "squeeze" in on:
            rc = math.hypot(M.A + 2, 2)
            s = s * 10 ** (-SQUEEZE_DB * (np.abs(s) / rc) ** 2 / 20)
        if "ringing" in on:
            s = s + self.ring[None, :]
        if "demodulator" in on:
            ph = np.radians(np.clip(rng.normal(-1.25, 0.15, B), -1.6, -0.8))[:, None]
            g = 10 ** (np.clip(rng.normal(0.08, 0.04, B), 0, 0.17) / 20)[:, None]
        else:
            ph, g = np.zeros((B, 1)), np.ones((B, 1))

        def out(z):
            return z.real + 1j * g * (z.imag * np.cos(ph) - z.real * np.sin(ph))      # the sign that adds to the modulator's
        # the carrier loop: turn until the idle's Q is nought (two passes are enough), then the level loop
        idle = s[:, :1] - (self.ring[0] if "ringing" in on else 0)
        turn = np.exp(-1j * np.angle(idle))
        for _ in range(3):
            turn = turn * np.exp(-1j * np.angle(out(idle * turn)))
        z = out(s * turn) / out(idle * turn).real * M.A
        return z - M.A

    def margins(self, z, rng, how, sd_w):
        """the distance of each point to its nearest threshold on I and on Q, (B, messages, 2); under zero it is on the wrong side"""
        B = len(z)
        gap = np.full((B, len(self.ms), 2), 9.0)
        for ax, x in enumerate((z.real, z.imag)):
            k = self.ij[:, ax]
            for e in self.edges:
                if how == "idle":
                    th = np.full(B, e)
                else:
                    th = (x[:, k == e - 0.5].mean(1) + x[:, k == e + 0.5].mean(1)) / 2
                th = th + rng.normal(0, sd_w, B)
                d = np.where(k[None, :] > e, x - th[:, None], th[:, None] - x)
                gap[:, :, ax] = np.minimum(gap[:, :, ax], d)
        return gap

    def wrong(self, gap, snr_corner_db, phase_deg=PHASE_DEG):
        """the chance that a message is taken for another: (B, messages). Gauss on each axis: the link's noise, and the phase noise times the other coordinate"""
        sg = float(M.sigma(snr_corner_db - M.corner_over_idle_db(self.n)))
        th = math.radians(phase_deg)
        sI = np.hypot(sg, th * np.abs(self.ij[:, 1]))
        sQ = np.hypot(sg, th * np.abs(M.A + self.ij[:, 0]))
        two = 1 + (np.abs(self.ij) < self.n)                             # an inner point has a threshold on each side
        return norm.sf(gap[:, :, 0] / sI) * two[:, 0] + norm.sf(gap[:, :, 1] / sQ) * two[:, 1]


STATIC = ["pairs", "modulator", "demodulator", "squeeze"]


def main():
    res = dict(what="sim/concept/points.py: computed from data sheets, the chain as laid and studies in this folder; nothing measured",
               leak_steps_untrimmed=LEAK_RAW, leak_steps_per_C=LEAK_C, phase_deg=PHASE_DEG, grids={})
    for g in M.GRIDS:
        G = Grid(g)
        o = res["grids"][g] = dict(alone={}, all={})
        # one at a time: how far the worst point goes from its place towards a threshold (99 % of boards)
        for name, on, dT in [(x, {x}, 0) for x in STATIC + ["ringing"]] + [("leak, 10 C after its trim", {"leak"}, 10), ("leak, never trimmed", {"raw leak"}, 0)]:
            rng = np.random.default_rng(3)
            z = G.received(rng, BOARDS, on, dT)
            for how in ("idle", "messages"):
                gap = G.margins(z, rng, how, 0.0).min((1, 2))
                o["alone"].setdefault(name, {})[how] = float(0.5 - np.percentile(gap, 1))
        th = math.radians(PHASE_DEG)
        sg = float(M.sigma(SNR_CORNER_1KM - M.corner_over_idle_db(G.n)))
        o["phase_noise_rms_at_corner"] = dict(I=th * G.n, Q=th * (M.A + G.n))
        o["noise_rms_1km"] = sg
        print("\n%s: 1 km leaves %.3f of a step rms of noise; the phase noise is %.3f (I) and %.3f (Q) rms at the far corner" % (g, sg, th * G.n, th * (M.A + G.n)))
        for k, v in o["alone"].items():
            print("   %-28s takes %.3f of the half step (thresholds on the idle), %.3f (on messages)" % (k, v["idle"], v["messages"]))
        sd_w = {0: 0.016 if g == "3x3" else 0.020, 20: 0.035}
        for how in ("idle", "messages"):
            for dT in (0, 5, 10, 20):
                rng = np.random.default_rng(5)
                z = G.received(rng, BOARDS, set(STATIC) | {"ringing", "leak"}, dT)
                gap = G.margins(z, rng, how, float(np.interp(dT, [0, 20], [sd_w[0], sd_w[20]])))
                left = gap.min((1, 2))
                row = dict(left_median=float(np.median(left)), left_1pct=float(np.percentile(left, 1)))
                for km, snr in (("0.3 km", SNR_CORNER_1KM + 10.46), ("1 km", SNR_CORNER_1KM), ("the need", 32.1 if g == "3x3" else 36.2)):
                    p = G.wrong(gap, snr)[:, 1:]
                    row["wrong " + km] = dict(mean_median=float(np.median(p.mean(1))), mean_99=float(np.percentile(p.mean(1), 99)), worst_point_99=float(np.percentile(p.max(1), 99)))
                o["all"]["%s, %d C" % (how, dT)] = row
                print("   all, thresholds on %-8s %2d C after the trims: left %.2f (median board) %.2f (99 %% of boards); a message is wrong 1 km: %.1e / %.1e, 0.3 km %.1e / %.1e, at the documents' need %.1e / %.1e"
                      % (how, dT, row["left_median"], row["left_1pct"], *(row["wrong " + k][q] for k in ("1 km", "0.3 km", "the need") for q in ("mean_median", "mean_99"))))
    json.dump(res, open(os.path.join(HERE, "points.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
