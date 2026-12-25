#!/usr/bin/env python3
"""max2871.py - the register words of the two synthesizers (U500 receive, U520 transmit). From CostasLink-PYNQ-Z2's gateware/max2871_regs.py, by the same author, whose words
rev A runs on; data sheet tables 3 to 8. The set resistor (5.1 k) and the loop filter are rev A's, and so is the charge pump's code.

    python3 gateware/bringup/sw/max2871.py [MHz ...]        prints the words; checks itself against the data sheet's 6000 MHz example first
"""
import math
import sys

F_REF = 25.0                     # MHz: the VCXO and the TCXO
CP = 7                           # 1.63 V / 5.1 k x 8 = 2.56 mA


def f(hi, lo, v):
    if not 0 <= v < 1 << (hi - lo + 1):
        raise ValueError("%d does not fit bits %d to %d" % (v, hi, lo))
    return v << lo


def regs(mhz, ref=F_REF, div=1, cp=CP):
    """([R5 .. R0], the frequency they make in MHz) for output A between 3000 and 6000 MHz; the phase detector runs at ref / div."""
    if not 3000.0 <= mhz <= 6000.0:
        raise ValueError("the VCO covers 3 to 6 GHz without the output's divider")
    pfd, mod = ref / div, 4095
    n = int(math.floor(mhz / pfd + 1e-9))
    frac = int(round((mhz / pfd - n) * mod))
    if frac == mod:
        n, frac = n + 1, 0
    whole = frac == 0
    r0 = f(31, 31, int(whole)) | f(30, 15, n) | f(14, 3, frac)
    r1 = f(30, 29, 0 if whole else 1) | f(26, 15, 1) | f(14, 3, mod) | 1
    r2 = f(31, 31, int(pfd > 32)) | f(28, 26, 6) | f(23, 14, div) | f(12, 9, cp) | f(8, 8, int(whole)) | f(6, 6, 1) | 2
    r3 = f(24, 24, 1) | f(14, 3, int(round(pfd * 10))) | 3                       # 100 kHz for the VCO's choice
    bs = int(math.ceil(pfd * 1e6 / 50e3))                                        # band select at 50 kHz or less
    r4 = f(31, 29, 3) | f(25, 24, bs >> 8) | f(23, 23, 1) | f(19, 12, bs & 255) | f(9, 9, 1) | f(7, 6, 1) | f(5, 5, 1) | f(4, 3, 1) | 4
    r5 = f(30, 29, 3) | f(24, 24, 1) | f(23, 22, 1) | 5
    return [r5, r4, r3, r2, r1, r0], pfd * (n + frac / mod)


OUTPUTS = 1 << 5 | 1 << 8


def start(words):
    """The power-up order of the data sheet ("4-Wire Serial Interface"): the first word, then 20 ms, then the rest: 4 with the outputs off, 3, 2, 1, 0, 5, and 4 with output A on."""
    r5, r4, r3, r2, r1, r0 = words
    return [r5], [r4 & ~OUTPUTS, r3, r2, r1, r0, r5, r4]


def check():
    ex = {0: 0x00780000, 4: 0x638FF1FC}                                          # note 3: 100 MHz / 4, 6000 MHz
    if (ex[0] >> 15 & 0xFFFF) != 240 or regs(6000.0)[0][5] >> 15 & 0xFFFF != 240:
        raise AssertionError("N")
    w, got = regs(5800.0)
    if w[5] != 0x80000000 | 232 << 15 or abs(got - 5800) > 1e-9:
        raise AssertionError("5800 MHz")
    w, got = regs(5803.7)
    if abs(got - 5803.7) > 25 / 4095 or w[5] >> 31:
        raise AssertionError("fractional")


if __name__ == "__main__":
    check()
    for a in sys.argv[1:] or ["5800"]:
        w, got = regs(float(a))
        print("%s MHz: %.6f MHz, " % (a, got) + " ".join("R%d=%08X" % (5 - k, x) for k, x in enumerate(w)))
