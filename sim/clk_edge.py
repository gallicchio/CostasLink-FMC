#!/usr/bin/env python3
"""The edge each reference clock reaches the clock buffer's input with (CDCLVD1204, U640), before and after the
change of 2026-11-27 (gen/blocks2.py clocks(); DESIGN_NOTES.md 17.8).

    python3 sim/clk_edge.py            prints the table, writes sim/clk_edge_result.json

The buffer's sheet asks an LVCMOS input for an edge of 1.5 V/ns or more, 20 to 80 % (its electrical characteristics,
"Input edge rate"), high level Vth + 0.1 V to VCC, low level 0 V to Vth - 0.1 V, 2.5 pF of input.

  before  the oscillator (a 3.3 V HCMOS output, its sheet's rise time into 15 pF) into 1 kohm, 1 kohm to ground, the
          divided clock down the line, 10 nF, the pin with 10 kohm to VAC_REF.
  after   the oscillator into a 74LVC1G17 beside it; the buffer through 124 ohm into the line; at the pin 10 nF and
          68.1 ohm to VAC_REF (the line's end).

Also printed: the pin's voltage on the first edge after the clock has stood still, when the 10 nF holds the line's
resting level and the whole step lands on one side of VAC_REF, at the corners (VAC_REF 1.1 to 1.35 V, the 3.3 V rail
+-5 %, the driver's output 10 to 30 ohm), against the pin's -0.2 V to VCC + 0.2 V (VCC 2.5 V). This is what sets the
two resistors: 68.1 ohm at the driver and 100 ohm at the pin (1.75 Vpp, a faster edge) would reach 3.3 V and -0.85 V.

The half circuit in the frequency domain, as sim/tx_line.py: a source step with a 10 to 90 % rise time behind a source
resistance, ABCD of the series resistor, the line (7.1 ps/mm, lossless, 62 ohm: a 0.10 mm stripline on In2 or In5,
0.2 mm of FR-4 to a plane on each side) and the load. The coupling capacitor is left out (its corner is under 100 kHz).

Taken from the sheets: the oscillators' rise times (5 ns max the VCXO, 8 ns max the TCXO; 2 ns is used as a typical
part's, an assumption), the buffer's 2.5 pF. Assumed: the oscillators' output resistance, 100 ohm (8 ns into 15 pF is
240 ohm if the output alone sets it); the 74LVC1G17's, 20 ohm, and its edge, 1.0 ns 10 to 90 % (its sheet gives
neither; both are typical of the family at 3.3 V). Line lengths: the routed board's (build/trialX5), 25 mm from the
transmit reference's switch and 60 mm from the VCXO. Not a field solve: the point is the factor between the two.
"""
import json
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PS_MM, Z0 = 7.1, 62.0
C_PIN = 2.5e-12
VDD = 3.3
NEED = 1.5                        # V/ns
R_DRV, R_END = 124.0, 68.1        # the driver's series resistor and the end resistor to VAC_REF (gen/blocks2.py)

N, DT = 1 << 16, 2e-12
t = np.arange(N) * DT
f = np.fft.rfftfreq(N, DT)
w = 2 * np.pi * f
T0 = 10e-9


def line(mm):
    th = w * mm * PS_MM * 1e-12
    return np.cos(th), 1j * Z0 * np.sin(th), 1j * np.sin(th) / Z0, np.cos(th)


def series(z):
    one = np.ones_like(w, dtype=complex)
    return one, z * one, 0 * one, one


def shunt(z):
    one = np.ones_like(w, dtype=complex)
    return one, 0 * one, one / z, one


def chain(*ms):
    a, b, c, d = ms[0]
    for (a2, b2, c2, d2) in ms[1:]:
        a, b, c, d = a * a2 + b * c2, a * b2 + b * d2, c * a2 + d * c2, c * b2 + d * d2
    return a, b, c, d


def edge(tr_ns, r_src, parts, r_end):
    """The pin's voltage for a step of VDD with a 10 to 90 % rise of tr_ns behind r_src, through `parts` into
    r_end in parallel with the pin's capacitance: (swing in V, 20 to 80 % rate in V/ns)."""
    with np.errstate(divide="ignore", invalid="ignore"):
        zc = np.where(w > 0, 1.0 / (1j * w * C_PIN + 1e-30), 1e30)
    zl = 1.0 / (1.0 / r_end + 1.0 / zc)
    a, b, c, d = chain(series(r_src), *parts)
    h = zl / (a * zl + b)
    tau = tr_ns * 1e-9 / 2.2
    src = np.where(t >= T0, VDD * (1.0 - np.exp(-(t - T0) / tau)), 0.0)
    y = np.fft.irfft(np.fft.rfft(src) * h, N)
    k0, k1 = int(T0 / DT), int((T0 + 100e-9) / DT)
    final = y[k1 - 200:k1].mean()
    k20 = k0 + int(np.argmax(y[k0:k1] >= 0.2 * final))
    k80 = k0 + int(np.argmax(y[k0:k1] >= 0.8 * final))
    return float(final), float(0.6 * final / ((k80 - k20) * DT * 1e9))


def main():
    rows = []
    for name, mm, tr_max in (("the transmit reference (TCXO)", 25.0, 8.0), ("the VCXO", 60.0, 5.0)):
        for tr, what in ((2.0, "a typical part, 2 ns assumed"), (tr_max, "the sheet's maximum, %.0f ns" % tr_max)):
            sw, rate = edge(tr, 100.0, [series(1000.0), shunt(1000.0), line(mm)], 10e3)
            rows.append(dict(clock=name, circuit="before: 1k/1k at the oscillator, %.0f mm of line" % mm,
                             oscillator_edge=what, swing_V=round(sw, 2), rate_V_per_ns=round(rate, 2)))
        sw, rate = edge(1.0, 20.0, [series(R_DRV), line(mm)], R_END)
        rows.append(dict(clock=name, circuit="after: 74LVC1G17, %.0f ohm, %.0f mm of line, %.1f ohm to VAC_REF" % (R_DRV, mm, R_END),
                         oscillator_edge="any (the buffer's own 1.0 ns, assumed)", swing_V=round(sw, 2),
                         rate_V_per_ns=round(rate, 2)))
    print("%-30s %-62s %-40s %7s %10s" % ("clock", "circuit", "the oscillator's edge", "swing", "20-80 %"))
    for r in rows:
        print("%-30s %-62s %-40s %5.2f V %6.2f V/ns%s" % (r["clock"], r["circuit"], r["oscillator_edge"], r["swing_V"],
                                                          r["rate_V_per_ns"], "" if r["rate_V_per_ns"] >= NEED else
                                                          "   (%.0f %% of the %.1f V/ns asked)" % (100 * r["rate_V_per_ns"] / NEED, NEED)))
    # the first edge after a rest
    first = []
    for (rd, re_) in ((R_DRV, R_END), (68.1, 100.0)):
        hi = max(vac + v * re_ / (re_ + rd + ro) for vac in (1.1, 1.35) for v in (3.135, 3.465) for ro in (10.0, 30.0))
        lo = min(vac - v * re_ / (re_ + rd + ro) for vac in (1.1, 1.35) for v in (3.135, 3.465) for ro in (10.0, 30.0))
        first.append(dict(r_driver=rd, r_end=re_, highest_V=round(hi, 2), lowest_V=round(lo, 2), allowed=[-0.2, 2.7]))
        print("the first edge after a rest, %.1f ohm at the driver and %.1f at the pin: %.2f V to %.2f V at the pin "
              "(allowed -0.2 to 2.7)%s" % (rd, re_, lo, hi, "" if (lo >= -0.2 and hi <= 2.7) else "   OUTSIDE"))
    json.dump(dict(rows=rows, first_edge=first, model=dict(z0=Z0, ps_per_mm=PS_MM, c_pin_pf=C_PIN * 1e12, vdd=VDD, asked_V_per_ns=NEED,
                                         assumed=dict(oscillator_rout=100.0, lvc_rout=20.0, lvc_edge_ns=1.0))),
              open(os.path.join(HERE, "clk_edge_result.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
