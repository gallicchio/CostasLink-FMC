#!/usr/bin/env python3
"""bias_tee_leak.py: how much of an antenna line's 4.9 to 6.0 GHz reaches the mast feed's copper through the bias
tee, as laid and with a capacitor added at the 1 uH's cold end (design review round 1, Kimi K3.1 Pro's RF-04;
Prompt 106, 2026-12-16).

    ~/.local/micromamba/envs/em/bin/python sim/bias_tee_leak.py

The tee (gen/blocks2.py antennas): the line, 6.8 nH (L1300 / L1350, LQW15AN6N8G80D) to node A, 100 pF (C1301 / C1351)
from A to ground, the 1 uH (L1301 / L1351, FTC252012S1R0MBCA, a molded power inductor) from A to node B, and from B
the feed's copper (12 to 25 mm on an inner layer) to the eFuse's 1 uF. The line node is held at 1 V (a matched 50 ohm
line); the result is the power into the feed's copper over the line's power, the worst across the band.

The parts' figures: the 6.8 nH as sim/aslaid/devices.py takes it (SRF 6.4 GHz, Q 30); the 100 pF with what joins it
to the node and to ground 0.8 to 1.3 nH, ESR 0.4 ohm (as routed: 1.2 mm of 0.10 to 0.15 mm track from the 6.8 nH's
cold pad, about 0.65 nH, the 0402's 0.35 and its ground); the 1 uH far above its self-resonance, so in the band a capacitor of 0.3 to
1.5 pF (not measured: swept) with Q 5 to 15 (molded metal powder is lossy); the 1 uF with 0.6 to 1.4 nH; the copper
50 ohm, eps 4.2, tan d 0.02. The added capacitor: 3.3, 10 or 100 pF on 0.6 to 1.4 nH of ESL, pad and via.

What it shows (2026-12-16): as laid, -21 to -54 dB, median about -33. The 1 uH isolates almost nothing in the band;
the tee's isolation is the 6.8 nH against the 100 pF's inductance. A capacitor at the 1 uH's cold end resonates with
the choke's own capacitance: better by about 2 dB in the median, worse in about 40 % of the cases by up to 17 dB.
So it is not added. What would help: a lower impedance at node A (a second capacitor there with its own via), which
the next revision should check in EM, or the 1 uH not fitted where the feed is not used.
"""
import itertools

import numpy as np

F = np.linspace(4.9e9, 6.0e9, 111)
W = 2 * np.pi * F


def par(a, b):
    return a * b / (a + b)


def z_l68():
    L = 6.8e-9
    C = 1 / ((2 * np.pi * 6.4e9) ** 2 * L)
    return par(1j * W * L + W * L / 30, 1 / (1j * W * C))


def leak(c_choke, q_choke, l_a, l_t, length, cap=None, l_cap=None):
    """the worst power into the feed's copper over the band, dB below the line's"""
    za_cap = 0.4 + 1j * W * l_a + 1 / (1j * W * 100e-12)
    z1u = par(1j * W * 1e-6 + 0.5, 1 / (1j * W * c_choke) + 1 / (W * c_choke * q_choke))
    zt = 0.05 + 1j * W * l_t + 1 / (1j * W * 1e-6)
    beta = W * np.sqrt(4.2) / 3e8 * (1 - 0.5j * 0.02)
    z0 = 50.0
    zin = z0 * (zt + 1j * z0 * np.tan(beta * length)) / (z0 + 1j * zt * np.tan(beta * length))
    zb = zin if cap is None else par(zin, 0.15 + 1j * W * l_cap + 1 / (1j * W * cap))
    zr = z1u + zb
    za = par(za_cap, zr)
    va = za / (z_l68() + za)
    vb = va * zb / zr
    return float((10 * np.log10(np.abs(vb) ** 2 * np.real(1 / zin) * 50)).max())


def main():
    cases = list(itertools.product((0.3e-12, 0.7e-12, 1.5e-12), (5, 15), (0.8e-9, 1.3e-9), (0.6e-9, 1.4e-9),
                                   (12e-3, 18e-3, 25e-3)))
    base = [leak(*c) for c in cases]
    print("bias_tee_leak: as laid, the worst power into the feed's copper over 4.9-6.0 GHz, %d cases of the parts' "
          "unknowns: %.1f to %.1f dB (median %.1f)" % (len(cases), min(base), max(base), float(np.median(base))))
    for cap, lc in itertools.product((3.3e-12, 10e-12, 100e-12), (0.6e-9, 1.0e-9, 1.4e-9)):
        d = [leak(*c, cap=cap, l_cap=lc) - b for c, b in zip(cases, base)]
        print("  with %5.1f pF on %.1f nH at the 1 uH's cold end: %+.1f to %+.1f dB (median %+.1f), worse in %d of %d"
              % (cap * 1e12, lc * 1e9, min(d), max(d), float(np.median(d)), sum(1 for x in d if x > 0.5), len(d)))
    d = [leak(c[0], c[1], c[2] / 2, c[3], c[4]) - b for c, b in zip(cases, base)]
    print("  node A's capacitor on half the inductance (wide, short copper and a second capacitor with its own via): %+.1f to %+.1f dB (median %+.1f), "
          "worse in %d of %d" % (min(d), max(d), float(np.median(d)), sum(1 for x in d if x > 0.5), len(d)))


if __name__ == "__main__":
    main()
