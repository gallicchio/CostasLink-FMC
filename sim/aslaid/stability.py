#!/usr/bin/env python3
"""Each gain block's stability from its maker's measured S-parameters, every supply and temperature file (rev A's
REVB row 53: at 3-4.4 GHz rev A's receive chain fell as its drive rose, "a stage unstable or collapsing when driven
there"; asked: the gain blocks checked for stability over 3-6 GHz).

    python3 sim/aslaid/stability.py

Edwards-Sinsky mu (mu > 1: stable into every passive source and load) and Rollett's k with |Delta|, from each file's
first to its last frequency, and over 3-6 GHz. The files were measured on the makers' test boards with their
reference parts fitted, the same parts this board fits at the pins (sim/aslaid/devices.py TB_SHUNTS). Exit 1 if mu
falls under 1 anywhere from 20 MHz up (at 10 MHz the blocking capacitors leave |S11| at 1 and mu at 1 to within the
data's rounding).
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import devices as D                                                     # noqa: E402

PARTS = ("pma3_83ln", "pma3_83mp")


def main():
    bad = []
    for name in PARTS:
        d = os.path.join(D.SP_DIR, name)
        for fn in sorted(x for x in os.listdir(d) if x.endswith(".s2p")):
            f, S = D.read_touchstone(os.path.join(d, fn))
            s11, s12, s21, s22 = S[:, 0, 0], S[:, 0, 1], S[:, 1, 0], S[:, 1, 1]
            dl = s11 * s22 - s12 * s21
            k = (1 - abs(s11) ** 2 - abs(s22) ** 2 + abs(dl) ** 2) / (2 * abs(s12 * s21))
            mu = (1 - abs(s11) ** 2) / (abs(s22 - dl * np.conj(s11)) + abs(s12 * s21))
            up = f >= 20e6
            band = (f >= 3e9) & (f <= 6e9)
            i = np.where(up)[0][int(np.argmin(mu[up]))]
            j = np.where(band)[0][int(np.argmin(mu[band]))]
            print("%-40s min mu %.3f at %5.2f GHz; 3-6 GHz: mu %.3f at %.2f GHz (k %.2f, |Delta| %.2f)"
                  % (fn[:40], mu[i], f[i] / 1e9, mu[j], f[j] / 1e9, k[j], abs(dl[j])))
            if mu[i] < 1.0:
                bad.append(fn)
    print("stability: %s" % ("every file stable (mu > 1) from 20 MHz to its last frequency" if not bad
                             else "FAIL: mu under 1 in " + ", ".join(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
