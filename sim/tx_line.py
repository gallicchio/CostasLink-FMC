#!/usr/bin/env python3
"""Where the transmit drive's resistors belong, and how wide their lines must be (the top-to-bottom review, 2026-11-26;
DESIGN_NOTES.md 17).

    python3 sim/tx_line.py            prints the table, writes sim/tx_line_result.json

The drive (DESIGN_NOTES.md 6): each axis's four LVDS pairs, every leg through 68.1 ohm to a joined node, 174 ohm from
the node to the modulator's pin, 124 ohm from the pin to ground, the trim's 909 ohm. Two ways to lay it:

  A. the resistors at the connector (the first placement): the joined node runs the board to the modulator, 64 mm on
     the board of trial F4 and 104 mm on L4, a line driven from the node's 27 ohm and ended in the divider's 280 ohm:
     matched at neither end.
  B. the resistors at the modulator (the floorplan since the review): each of the eight pairs runs the board as a pair
     and ends in its own two 68.1 ohm; the joined node is a few millimetres.
  C. as laid by hand (2026-11-27, DESIGN_NOTES.md 18): each pair runs 57 mm as a 100 ohm pair on the back and ends in
     its 68.1 ohm in four arrays west of the mounting hole; the joined node runs 14 to 30 mm on an inner layer to the
     divider. The node's line is driven by four legs side by side, each 68.1 ohm with its pair's 50 ohm behind it:
     29.5 ohm. A line of that impedance is matched at its source.

The half circuit of one polarity, in the frequency domain (ABCD of each leg from its driver to the node, a Thevenin
source each), for a step of the driver with a 0.3 ns edge:
  - the driver as the FPGA maker's models have it: 40 ohm a leg (docs/research/TX_DRIVE.md);
  - the carrier's own line from the FPGA to the connector: 80 mm at 50 ohm a leg (a 100 ohm pair; the length assumed);
  - the module's line: 7.1 ps/mm (er 4.5), lossless, at the impedance of its width on In2 (0.20 mm above In3 and
    0.40 mm below In1, by the stripline formula with the offset): 0.10 mm about 65 ohm, 0.20 mm about 50 ohm;
  - the modulator's pin: 1 pF, then its own 750 MHz as one pole (what the RF carries).
The legs are alike and the network linear, so one pair switching alone gives the same shape as all four together.
Reported: overshoot beyond the step, and the time from the step's half-way point at the pin until it stays within
5 % of its size. Not a field solve: the point is the size of the effect and which way it goes.
"""
import json
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RS, R68, R174, RSH = 40.0, 68.1, 174.0, 1.0 / (1.0 / 124.0 + 1.0 / 909.0)
Z_CARRIER, MM_CARRIER, PS_MM = 50.0, 80.0, 7.1
C_PIN = 1.0e-12
EDGE = 0.3e-9                    # the driver's 10 to 90 %
F_MOD = 750e6

N, DT = 1 << 15, 2e-12
t = np.arange(N) * DT
f = np.fft.rfftfreq(N, DT)
w = 2 * np.pi * f
T0 = 4e-9


def line(mm, z0):
    th = w * mm * PS_MM * 1e-12
    return np.cos(th), 1j * z0 * np.sin(th), 1j * np.sin(th) / z0, np.cos(th)


def series(z):
    one = np.ones_like(w, dtype=complex)
    return one, z * one, 0 * one, one


def chain(*ms):
    a, b, c, d = ms[0]
    for (a2, b2, c2, d2) in ms[1:]:
        a, b, c, d = a * a2 + b * c2, a * b2 + b * d2, c * a2 + d * c2, c * b2 + d * d2
    return a, b, c, d


def pin_load():
    with np.errstate(divide="ignore", invalid="ignore"):
        zc = np.where(w > 0, 1.0 / (1j * w * C_PIN + 1e-30), 1e30)
    zp = 1.0 / (1.0 / RSH + 1.0 / zc)
    return zp


def response(case, mm, z0):
    """The pin's voltage for a unit step of all four legs, and what the modulator's 750 MHz makes of it."""
    zp = pin_load()
    if case in ("A", "C"):                             # a joined node that runs: 10 mm of pair before it (A), or the
        before = 10.0 if case == "A" else 57.0         # pair's whole 57 mm at 50 ohm a leg (C)
        leg = chain(series(RS), line(MM_CARRIER, Z_CARRIER), line(before, z0 if case == "A" else 50.0), series(R68))
        a, b, c, d = line(mm, z0)
        zl = R174 + zp
        zin = (a * zl + b) / (c * zl + d)
        to_pin = (1.0 / (a + b / zl)) * zp / zl
    else:                                              # resistors at the modulator: every leg runs the board
        leg = chain(series(RS), line(MM_CARRIER, Z_CARRIER), line(mm, z0), series(R68))
        zin = R174 + zp
        to_pin = zp / zin
    vth, zth = 1.0 / leg[0], leg[1] / leg[0]
    vj = (4.0 * vth / zth) / (4.0 / zth + 1.0 / zin)
    h = vj * to_pin
    tau = EDGE / 2.2
    src = np.where(t >= T0, 1.0 - np.exp(-(t - T0) / tau), 0.0)
    S = np.fft.rfft(src)
    pin = np.fft.irfft(S * h, N)
    rf = np.fft.irfft(S * h / (1 + 1j * f / F_MOD), N)
    return pin, rf


def measure(y):
    k1 = int((T0 + 20e-9) / DT)
    final = y[k1 - 500:k1].mean()
    y = y / final
    k0 = int(T0 / DT)
    over = (y[k0:k1].max() - 1.0) * 100.0
    first = np.argmax(y[k0:k1] > 0.5)                 # the step's arrival: the lines' delay is latency, not settling
    out = np.where(np.abs(y[k0:k1] - 1.0) > 0.05)[0]
    settle = (out[-1] + 1 - first) * DT * 1e9 if len(out) else 0.0
    return dict(overshoot_pct=round(float(over), 1), settles_ns=round(float(settle), 2))


def main():
    rows = []
    for case, mm, z0, what in (("A", 64.0, 65.0, "resistors at the connector, joined node 64 mm of 0.10 mm track (trial F4)"),
                               ("A", 104.0, 65.0, "resistors at the connector, joined node 104 mm of 0.10 mm track (trial L4)"),
                               ("B", 65.0, 65.0, "resistors at the modulator, each leg 65 mm of 0.10 mm track"),
                               ("B", 65.0, 50.0, "resistors at the modulator, each leg 65 mm of 0.20 mm track"),
                               ("C", 14.0, 50.5, "as laid: the node 14 mm of 0.15 mm track (50 ohm)"),
                               ("C", 24.0, 50.5, "as laid: the node 24 mm of 0.15 mm track (50 ohm)"),
                               ("C", 30.0, 50.5, "as laid: the node 30 mm of 0.15 mm track (50 ohm)"),
                               ("C", 14.0, 35.1, "as laid: the node 14 mm of 0.30 mm track (35 ohm)"),
                               ("C", 24.0, 35.1, "as laid: the node 24 mm of 0.30 mm track (35 ohm)"),
                               ("C", 30.0, 35.1, "as laid: the node 30 mm of 0.30 mm track (35 ohm)"),
                               ("C", 78.0, 35.1, "as routed on the 168 mm board: the node 78 mm of 0.30 mm track (35 ohm)")):
        pin, rf = response(case, mm, z0)
        rows.append(dict(layout=what, at_the_pin=measure(pin), after_750_MHz=measure(rf)))
    print("%-76s %-22s %s" % ("layout", "at the pin", "after the modulator's 750 MHz"))
    for r in rows:
        print("%-76s %5.1f %%, %5.2f ns       %5.1f %%, %5.2f ns" % (
            r["layout"], r["at_the_pin"]["overshoot_pct"], r["at_the_pin"]["settles_ns"],
            r["after_750_MHz"]["overshoot_pct"], r["after_750_MHz"]["settles_ns"]))
    json.dump(dict(rows=rows, model=dict(rs=RS, z_carrier=Z_CARRIER, mm_carrier=MM_CARRIER, ps_per_mm=PS_MM,
                                         c_pin_pf=C_PIN * 1e12, edge_ns=EDGE * 1e9, f_mod_mhz=F_MOD / 1e6)),
              open(os.path.join(HERE, "tx_line_result.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
