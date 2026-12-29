"""common.py: what the rev C time-transfer simulations share (NOTES.md beside this file).

Phase noise is carried as S_x(f), the one-sided spectrum of the time error in s^2/Hz: S_x = 2 L / (2 pi f0)^2. A clock's
S_x does not change when it is multiplied or divided without added noise, so sources at different frequencies add.
Importing sim/twtt's own modules writes nothing: their main() is not called, and no byte code is stored.
"""
import json
import math
import os
import sys

sys.dont_write_bytecode = True
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TWTT = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(TWTT))
sys.path[:0] = [TWTT, os.path.join(ROOT, "docs")]

C0 = 299792458.0
F525, F575 = 5.25e9, 5.75e9
KT = -174.0                                             # dBm/Hz


def lin(db):
    return 10 ** (np.asarray(db, float) / 10)


def dB(x):
    return 10 * np.log10(np.maximum(x, 1e-300))


def dbm_to_vpk(p):
    return math.sqrt(2 * 50 * 1e-3 * 10 ** (p / 10))


def points(f, pts, below=-30.0):
    """L(f) in dBc/Hz through (offset, value) points, straight on log f; below the first point it goes on at `below` dB a
    decade (an extrapolation, not in any sheet), above the last it stays flat."""
    x, y = zip(*pts)
    out = np.interp(np.log10(f), np.log10(x), y)
    return np.where(f < x[0], y[0] + below * (np.log10(f) - np.log10(x[0])), out)


def sx(L_dbc, f0):
    return 2 * lin(L_dbc) / (2 * np.pi * f0) ** 2


def rms(f, s, lo, hi):
    """rms of the part between lo and hi (Hz); the ends are interpolated"""
    g = np.unique(np.concatenate([[lo, hi], f[(f > lo) & (f < hi)]]))
    v = np.exp(np.interp(np.log(g), np.log(f), np.log(np.maximum(s, 1e-60))))
    return float(math.sqrt(np.trapezoid(v, g)))


def tdev(f, s, tau):
    """The time deviation at tau (s) of a time error with spectrum s."""
    x = np.pi * tau * f
    return float(math.sqrt(np.trapezoid(s * 8 / 3 * np.sin(x) ** 6 / x ** 2, f)))


def fspl(d, f):
    return 20 * math.log10(4 * math.pi * d * f / C0)


def dump(name, data):
    def clean(o):
        if isinstance(o, dict):
            return {str(k): clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple, np.ndarray)):
            return [clean(v) for v in o]
        if isinstance(o, (bool, np.bool_)):
            return bool(o)
        if isinstance(o, (float, np.floating)):
            return float("%.6g" % o)
        if isinstance(o, np.integer):
            return int(o)
        return o
    with open(os.path.join(HERE, name), "w") as h:
        json.dump(clean(data), h, indent=1)
        h.write("\n")
    print("wrote sim/twtt/revc/" + name)


def load(name):
    return json.load(open(os.path.join(HERE, name)))
