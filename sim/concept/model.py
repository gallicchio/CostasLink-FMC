#!/usr/bin/env python3
"""The clockless link as arithmetic: the received I and Q of every message through the board's own chains, the arms'
noise, and the window comparators. Shared by snr_needed.py, latency.py and figures.py; nothing here is measured.

The chain is docs/readme_figures.py's (iq_setup, iq_receive: the RF chains as laid, the copper as routed, the drive, the
modulator, the demodulator and the arms from sim/baseband.py). This file adds:
  noise       white at the RX jack, through the demodulator and the arm (baseband.receive). One axis's rms is
              sigma = A sqrt(ENBW / (200 MHz x SNR)), SNR = the IDLE's power over the noise in a 200 MHz RF band, ENBW the
              arm's one-sided noise bandwidth: an axis takes the noise on both sides of the carrier, 2 ENBW wide, and
              the carrier's power is A^2 / 2.
  thresholds  PLAN.md 3.4: +-0.5 and +-1.5 steps about the idle on each axis; the 3 x 3 grid uses the +-0.5 pair only.
  hysteresis  TLV3801, 2 mV typical and fixed (its sheet, 6.5), on one leg of the arm. A step is 0.29 V a leg (the
              5 x 5 grid's idle is at most 0.3 V a leg: sim/lock/analog_loop.py), so it is +-0.0034 of a step.
Two ratios are used, and the documents mix them (NOTES.md): the idle's power over the noise, and the power at the grid's
corner (the transmitter's peak, which the range budget's +20 dBm and 45 dB at 1 km are) over the same noise.
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "docs"))
import readme_figures as rf                                             # noqa: E402  (imports only; it draws nothing)

GRIDS = {"3x3": 1, "5x5": 2}
HOLD = 20.0                                                             # ns, a message
STEP_LEG_V = 0.30 * 0.98                                                # V a step on one leg of the arm
HYST = 2e-3 / STEP_LEG_V / 2                                            # half the hysteresis, in steps
B_REF = 200e6

S = rf.iq_setup()
A, T0, DT, ENBW = S["A"], S["T0"], S["dt"], S["enbw"]                   # A = 1.02 steps: the idle
import baseband as BB                                                   # noqa: E402  (iq_setup has put sim/ on the path)
F_RMS = BB.F_RMS                                                        # Hz: the noise's rms frequency


def db(x):
    return 10 * np.log10(x)


def corner_over_idle_db(n):
    """the grid's corner over the idle, in power"""
    return db(((A + n) ** 2 + n ** 2) / A ** 2)


def sigma(snr_idle_db):
    """rms noise of one axis at the comparators, in steps"""
    return A * np.sqrt(ENBW / B_REF / 10 ** (np.asarray(snr_idle_db, float) / 10))


_rho = None


def rho(tau_ns):
    """the noise's autocorrelation: the cosine transform of |receive|^2"""
    global _rho
    if _rho is None:
        from scipy.interpolate import CubicSpline
        n, df = 1 << 17, 1e6                                            # 131 GHz: 7.6 ps apart, to 500 ns
        f = np.fft.rfftfreq(n, 1 / (n * df))
        r = np.fft.irfft(np.abs(BB.receive(f)) ** 2)
        k = 1 << 15
        _rho = CubicSpline(np.arange(k) * 1e9 / (n * df), r[:k] / r[0], bc_type=((1, 0.0), (1, 0.0)))
    return _rho(np.abs(tau_ns))


def messages(n):
    return [(i, j) for i in range(-n, n + 1) for j in range(-n, n + 1) if (i, j) != (0, 0)]


def mean_tracks(n):
    """{message: (I less the idle, Q)} without noise, in steps; t = S['t'] - T0"""
    out = {}
    for i, j in messages(n):
        I, Q = rf.iq_receive(S, i, j, HOLD)
        out[(i, j)] = (I - A, Q)
    return out


def noise(rng, runs, N=None):
    """(runs, N) of unit-rms noise with the arm's spectrum, DT apart"""
    N = N or S["N"]
    f = np.fft.rfftfreq(N, DT * 1e-9)
    H = BB.receive(f)
    g = np.sqrt(np.mean(np.abs(np.r_[H, H[1:-1]]) ** 2))
    return np.fft.irfft(np.fft.rfft(rng.standard_normal((runs, N)), axis=1) * (H / g), n=N, axis=1)


def cell(v, n, state=None):
    """the level the comparators report on one axis. state: the level before, for the hysteresis"""
    ths = (-1.5, -0.5, 0.5, 1.5) if n == 2 else (-0.5, 0.5)
    out = np.zeros(v.shape, np.int8) - n
    for k, th in enumerate(ths):
        lo = -n + k                                                     # below this threshold the level is <= lo
        shift = 0.0 if state is None else np.where(state > lo, -HYST, HYST)
        out += v > th + shift
    return out


def crossing(t, v, level):
    """the time v first passes the level, interpolated (v rising; give -v and -level for falling)"""
    k = int(np.argmax(v >= level))
    return t[k - 1] + (level - v[k - 1]) / (v[k] - v[k - 1]) * (t[k] - t[k - 1])
