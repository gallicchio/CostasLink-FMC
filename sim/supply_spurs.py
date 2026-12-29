#!/usr/bin/env python3
"""S3 (DESIGN_NOTES.md): the switchers' spurs at the comparators' inputs, and the beads' resonances.

    python3 sim/supply_spurs.py          prints both tables, writes sim/supply_spurs_result.json

Sources. The two TPS62933F (5V5_SW and 3V8_SW, 1.66 MHz, 4.7 uH, forced continuous, no spread spectrum: gen/blocks.py
buck()): the inductor's triangle of ripple current, (Vin - Vout) D / (L f), into the two 22 uF 1206 at the output, each
taken at half its value for the DC bias, 3 mOhm and 0.6 nH (assumed: typical of a 1206 X5R). Its harmonics from a
Fourier series of the triangle at the converter's duty. And the LM27761 (N2V5, -2.5 V, its own 1.7 to 2.3 MHz): its
output ripple read off its sheet's figure 5-1, 1 mV p-p at 3 V in and 50 mA, 2.6 mV at 5.5 V in; 2 mV p-p is used.

Each path to a comparator's input is a chain of stages, each a gain in dB at the frequency:
  - a bead and its capacitor (gen/blocks.py bead(): TDK MPZ1608S601A, C107335, 600 ohm at 100 MHz, 0.15 ohm; its
    curve not yet on disk, so the simple model TDK publishes for the series, L in series with DCR, the ferrite's loss
    as a resistance across L making 600 ohm at 100 MHz, and 0.5 pF across the whole, at L from 0.5 to 3 uH; and a
    bound with the bead taken as a wire);
  - a regulator's rejection read off its sheet's curves (TPS7A94 figures 6-4 and 6-6: 5 V at 0.5 V and 0.35 V of
    headroom; TPS7A20 figures 5-61 and 5-63 at about 80 mA);
  - an RC filter in the circuit, computed;
  - a part's own rejection where its sheet gives one at the frequency; where it gives none, 0 dB (no rejection at all)
    is used as the bound, and said.
Judged against the smallest step a threshold can take: the DAC60508's 12 bits over 5 V, 1.22 mV at a window
comparator; the detectors' thresholds go through a 10k/15k divider, 0.73 mV.

The beads' resonances: each bead network's corner, Q and peak gain (bus to the regulator's input) over the same range
of L; what sits behind each (a regulator, whose rejection at the corner is listed, or a load fed directly).
"""
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
F_SW = 1.664e6                                                         # RT = 12 k (2.16 MHz with 9.09 k until 2026-12-29)
LSB_WIN = 5.0 / 4096
LSB_DET = LSB_WIN * 15 / 25

# ---- the bead and capacitors ---------------------------------------------------------------------------------------
DCR = 0.15
L_RANGE = (0.5e-6, 1e-6, 2e-6, 3e-6)


def bead_z(f, L):
    w = 2 * math.pi * f
    # the loss resistance across L that gives |Z| = 600 ohm at 100 MHz (with L's reactance there)
    xl100 = 2 * math.pi * 100e6 * L
    rp = 1.0 / math.sqrt(max(1.0 / 600.0 ** 2 - 1.0 / xl100 ** 2, 1e-12)) if xl100 > 600 else 1e6
    zl = 1j * w * L
    z = DCR + (rp * zl) / (rp + zl)
    zc = 1.0 / (1j * w * 0.5e-12)
    return z * zc / (z + zc)


def cap_z(f, c, esr, esl):
    w = 2 * math.pi * f
    return esr + 1j * w * esl + 1.0 / (1j * w * c)


CAPS = {"10u0805": (10e-6 * 0.6, 0.005, 0.5e-9), "1u": (1e-6 * 0.8, 0.010, 0.4e-9), "4u7_0603": (4.7e-6 * 0.6, 0.008, 0.45e-9),
        "22u1206": (22e-6 * 0.5, 0.003, 0.6e-9)}


def bead_gain(f, L, cap):
    """bus to the regulator's input, in dB (L None: the bead as a wire, 0 dB)."""
    if L is None:
        return 0.0
    zc = cap_z(f, *CAPS[cap])
    return 20 * math.log10(abs(zc / (zc + bead_z(f, L))))


# ---- the regulators' rejection, read off the sheets' curves (dB at Hz) -----------------------------------------------
# TPS7A94, fig. 6-4 (5.5 to 5.0 V, 100 to 250 mA) and 6-6 (3.3 V at 0.35 V of headroom, 750 mA): the curves meet above
# 1 MHz; the lower of the two is used.
PSRR_A94 = [(1e5, 75), (1e6, 52), (2e6, 50), (4e6, 45), (6e6, 40), (1e7, 35), (2e7, 30)]
# TPS7A20, fig. 5-61 (20 mA, 0.3 to 1 V of headroom) and 5-63 (100 mA): at the comparators' some 80 mA
PSRR_A20 = [(1e5, 62), (1e6, 38), (2e6, 40), (4e6, 42), (1e7, 40), (2e7, 38)]
# THS4541, fig. 6-42: either supply to the differential output, gain 2
PSRR_THS_DIFF = [(1e5, 84), (1e6, 77), (2e6, 74), (4e6, 70), (1e7, 66), (2e7, 64)]


def interp(tab, f):
    if f <= tab[0][0]:
        return tab[0][1]
    for (f0, a), (f1, b) in zip(tab, tab[1:]):
        if f <= f1:
            return a + (b - a) * math.log(f / f0) / math.log(f1 / f0)
    return tab[-1][1]


def rc(f, r, c):
    return 20 * math.log10(1.0 / abs(1 + 1j * 2 * math.pi * f * r * c))


# ---- the buses' ripple ------------------------------------------------------------------------------------------------
def bus_ripple(vout, vin=12.0, L=4.7e-6, f=F_SW, n_max=10):
    """[(f_n, volts peak)] for the first n_max harmonics at the converter's output capacitors."""
    d = vout / vin
    di = (vin - vout) * d / (L * f)
    out = []
    for n in range(1, n_max + 1):
        # a triangle rising for D T and falling for (1 - D) T, peak to peak di: its nth harmonic's amplitude
        a = di / (math.pi ** 2 * n ** 2 * d * (1 - d)) * abs(math.sin(math.pi * n * d))
        z1 = cap_z(n * f, *CAPS["22u1206"])
        z = z1 / 2
        out.append((n * f, a * abs(z)))
    return di, out


def path(name, src, stages, judge, lsb):
    """stages: [(label, fn(f) -> dB)]. Returns the worst harmonic's level at the input."""
    worst = None
    for f, v in src:
        g = sum(fn(f) for _, fn in stages)
        out = v * 10 ** (g / 20)
        if worst is None or out > worst[1]:
            worst = (f, out, g)
    return dict(path=name, judge=judge, worst_f_MHz=round(worst[0] / 1e6, 1), at_input_uV=worst[1] * 1e6,
                gain_dB=round(worst[2], 1), lsb_mV=round(lsb * 1e3, 3), fraction_of_lsb=worst[1] / lsb,
                stages=[s for s, _ in stages])


def main():
    di55, r55 = bus_ripple(5.52)
    di38, r38 = bus_ripple(3.79)
    cp = [(2.0e6, 2.0e-3 / 2)]                           # LM27761: 2 mV p-p at its 2 MHz, as a peak
    print("Bus ripple (the converter's output capacitors, peak at each harmonic):")
    for name, di, r in (("5V5_SW", di55, r55), ("3V8_SW", di38, r38)):
        print("  %s: %.2f A p-p in the inductor; %s" % (name, di, ", ".join("%.1f MHz %.0f uV" % (f / 1e6, v * 1e6)
                                                                            for f, v in r[:5])))
    print("  N2V5 (LM27761): 2 mV p-p at about 2 MHz (its sheet's figure 5-1)\n")
    rows = []
    for L in (None,) + L_RANGE:
        lab = "the bead as a wire" if L is None else "bead L %.1f uH" % (L * 1e6)
        bead10 = ("%s, 10 uF" % lab, lambda f, L=L: bead_gain(f, L, "10u0805"))
        bead1 = ("%s, 1 uF" % lab, lambda f, L=L: bead_gain(f, L, "1u"))
        a94 = ("TPS7A94 rejection", lambda f: -interp(PSRR_A94, f))
        a20 = ("TPS7A20 rejection", lambda f: -interp(PSRR_A20, f))
        zero = lambda what: ("%s: 0 dB (bound; no figure at this frequency)" % what, lambda f: 0.0)
        ps = [
            path("5V5_SW > FB24 > 5V0_A > THS4541 > a window comparator's leg (single-ended, its output common mode)",
                 r55, [bead10, a94, zero("THS4541 supply to output common mode")], "window", LSB_WIN),
            path("5V5_SW > FB24 > 5V0_A > THS4541 differential (half on each leg)", r55,
                 [bead10, a94, ("THS4541 to differential output, fig. 6-42", lambda f: -interp(PSRR_THS_DIFF, f)),
                  ("half on each leg", lambda f: -6.0)], "window", LSB_WIN),
            path("5V5_SW > FB24 > 5V0_A > DAC60508 > 1 kohm / 1 uF > a window threshold", r55,
                 [bead10, a94, zero("DAC60508 at MHz"), ("1 kohm / 1 uF", lambda f: rc(f, 1e3, 1e-6))], "window", LSB_WIN),
            path("5V5_SW > FB22 > 5V0_RX > ADL5380 > the arm (gain 2, half on each leg)", r55,
                 [bead10, a94, zero("ADL5380 (its sheet gives no supply rejection)"), ("arm gain 2, half a leg", lambda f: 0.0)],
                 "window", LSB_WIN),
            path("3V8_SW > FB300 > 3V3_CMP > TLV3801 supply, referred to its input", r38,
                 [bead1, a20, zero("TLV3801 at MHz (80 dB at DC)")], "window", LSB_WIN),
            path("3V8_SW > FB28 > 3V3_A > VMID divider, OPA2388, 22 ohm / 1 uF, 1 kohm / 100 nF > Vocm > both legs", r38,
                 [bead1, a20, ("divider 3.74k/10k with 100 nF", lambda f: 20 * math.log10(10 / 13.74) + rc(f, 2.72e3, 100e-9)),
                  zero("OPA2388 supply at MHz"), ("22 ohm / 1 uF", lambda f: rc(f, 22, 1e-6)),
                  ("1 kohm / 100 nF", lambda f: rc(f, 1e3, 100e-9))], "window", LSB_WIN),
            path("3V8_SW > FB25 > 2V5 > a detector comparator's supply, referred to its input", r38,
                 [bead10, a94, zero("TLV3801 at MHz")], "detector", LSB_DET),
        ]
        if L is None:
            ps += [
                path("N2V5 (LM27761 ripple) > a detector comparator's VEE, referred to its input", cp,
                     [("TLV3801 at 2 MHz: 40 dB assumed (80 dB at DC)", lambda f: -40.0)], "detector", LSB_DET),
                path("N2V5 > the same, with no rejection at all (bound)", cp, [zero("TLV3801")], "detector", LSB_DET),
                path("N2V5 > divider node (10k / 15k, 100 nF) > OPA2388 > 100 ohm / 100 nF > a detector threshold", cp,
                     [("divider node, 15k from N2V5 with 10k and 100 nF", lambda f: 20 * math.log10(10 / 25) + rc(f, 6e3, 100e-9)),
                      zero("OPA2388 supply at 2 MHz"), ("100 ohm / 100 nF", lambda f: rc(f, 100, 100e-9))], "detector", LSB_DET),
                path("N2V5 > OPA2388's own supply > 100 ohm / 100 nF > a detector threshold", cp,
                     [zero("OPA2388 supply at 2 MHz"), ("100 ohm / 100 nF", lambda f: rc(f, 100, 100e-9))], "detector", LSB_DET),
                path("N2V5 > BAV99's 1.5 pF > DET_IN (112 ohm to the jack's 12.45)", cp,
                     [("1.5 pF into 112 ohm", lambda f: 20 * math.log10(112 * 2 * math.pi * f * 1.5e-12))], "detector", LSB_DET),
            ]
        for p in ps:
            p["bead"] = lab
        rows += ps
    print("Spurs at the comparators' inputs (the worst of the first ten harmonics):")
    for r in rows:
        print("  %-24s %8.3f uV at %4.1f MHz (%5.1f dB from the source)  %.1e of the %s LSB   %s" % (
            r["bead"], r["at_input_uV"], r["worst_f_MHz"], r["gain_dB"], r["fraction_of_lsb"], r["judge"], r["path"]))
    worst = max(rows, key=lambda r: r["fraction_of_lsb"])
    print("\nThe largest: %.2f uV, %.1e of a threshold step: %s (%s)\n" % (worst["at_input_uV"], worst["fraction_of_lsb"],
                                                                         worst["path"], worst["bead"]))
    # ---- the beads' resonances ----
    nets = [("FB21", "12V_BUS", "10u0805", "TPS7A47 (8V0_PA)"), ("FB22", "5V5_SW", "10u0805", "TPS7A94 (5V0_RX)"),
            ("FB23", "5V5_SW", "10u0805", "TPS7A94 (5V0_TX)"), ("FB24", "5V5_SW", "10u0805", "TPS7A94 (5V0_A)"),
            ("FB25", "3V8_SW", "10u0805", "TPS7A94 (2V5)"), ("FB26..FB29", "3V8_SW", "1u", "TPS7A20 (3V3_PLL_RX/TX, 3V3_A, 3V3_D)"),
            ("FB300, FB310", "3V8_SW", "1u", "TPS7A20 (3V3_CMP, 1V8_ADC)"), ("FB340", "3V8_SW", "4u7_0603", "LM27761 (N2V5)"),
            ("FB1390, FB1391", "5V5_SW", "10u0805", "the gain blocks directly (5V5_GB_TX/RX)"),
            ("FB1100", "5V0_A", "10u0805", "the trigger drivers directly (5V0_TRIG; 10 uF + 4 x 1.1 uF)")]
    print("The beads' resonances (bus to the node behind the bead):")
    res = []
    for ref, bus, cap, load in nets:
        c, esr, esl = CAPS[cap]
        if ref == "FB1100":
            c += 4 * 1.1e-6 * 0.8
        line = []
        for L in L_RANGE:
            f0 = 1 / (2 * math.pi * math.sqrt(L * c))
            q = math.sqrt(L / c) / (DCR + esr)
            # the peak, searched
            fs = [f0 * 10 ** (k / 200.0) for k in range(-200, 201)]
            pk = max(fs, key=lambda f: bead_gain(f, L, cap))
            line.append(dict(L_uH=L * 1e6, f0_kHz=round(f0 / 1e3), Q=round(q, 1), peak_dB=round(bead_gain(pk, L, cap), 1),
                             at_f_sw_dB=round(bead_gain(F_SW, L, cap), 1)))
        res.append(dict(beads=ref, bus=bus, cap=cap, behind=load, by_L=line))
        print("  %-14s %-8s %-9s %s" % (ref, bus, cap, load))
        for x in line:
            print("      L %.1f uH: corner %4d kHz, Q %4.1f, peak %+5.1f dB; at 1.66 MHz %6.1f dB" % (
                x["L_uH"], x["f0_kHz"], x["Q"], x["peak_dB"], x["at_f_sw_dB"]))
    print("  The regulators' rejection at those corners (30 to 300 kHz): TPS7A94 75 dB or more at 100 kHz (fig. 6-4),"
          " TPS7A20 about 60 dB (fig. 5-61, 5-63)")
    json.dump(dict(bus=dict(V5V5_SW_ripple_A=di55, V3V8_SW_ripple_A=di38), spurs=rows, resonances=res),
              open(os.path.join(HERE, "supply_spurs_result.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
