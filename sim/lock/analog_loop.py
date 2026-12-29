#!/usr/bin/env python3
"""The analog fallback of the carrier loop: does it lock, and how well? (LOOP_SEL high: U635's integrator drives the VCXO.)

    python3 sim/lock/analog_loop.py            the values are read from the board's netlist (hardware/checks/netlist.net)

The open loop is Kd Ko (1 + s t2) / (s^2 t1) times the lags after it: the VCXO's modulation bandwidth (15 kHz, its data
sheet) and R631 with the 10 nF at its pin. t1 = R635 C636; t2 = (the resistor in series with C636) C636. Two integrators
and no resistor have a phase margin below zero at every level: the loop swings, it does not lock.
Kd is the idle's level at the arm amplifier's outputs, Q_AMPP - Q_AMPN, volts per radian. The comparators' inputs may
swing 0.9 V about the 2.4 V mid-point (TLV3801: 1.5 to 3.3 V). The 5 x 5 grid reaches three steps from zero with the idle
one step out, so the idle is at most 0.3 V a leg, 0.6 V between them; the 3 x 3 grid's reaches two steps: 0.45 and 0.9 V.
Exit 1 when the phase margin is under 45 degrees anywhere from Kd 0.15 to 0.9 V/rad, a level range of 16 dB.
All of it is computed, none measured.
"""
import cmath
import math
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "gen"))
import arrays                                                           # noqa: E402  (the four resistor arrays, one resistor at a time)
KO = 2 * math.pi * 410e3 / 5.2e9 * 5.8e9            # rad/s per volt at 5.8 GHz (rev A's board A: 410 kHz/V at 5.2 GHz)
F_MOD = 15e3
LEVELS = (0.15, 0.3, 0.6, 0.9)
UNIT = {"R": 1.0, "k": 1e3, "p": 1e-12, "n": 1e-9, "u": 1e-6}


def value(t):
    m = re.match(r"(\d+)([RkKpnu])(\d*)", t)
    return float("%s.%s" % (m.group(1), m.group(3) or 0)) * UNIT[m.group(2).replace("K", "k")]


def netlist(path):
    """({ref: value}, {net: {(ref, pin)}})"""
    s = arrays.single(open(path, encoding="utf-8").read())
    vals = dict(re.findall(r'\(comp\s*\(ref "([^"]+)"\)\s*\(value "([^"]*)"\)', s))
    nets = {}
    for blk in re.split(r"\(net\s*\(code", s)[1:]:
        name = re.search(r'\(name "([^"]*)"\)', blk).group(1).lstrip("/")
        nets[name] = set(re.findall(r'\(node\s*\(ref "([^"]+)"\)\s*\(pin "([^"]+)"\)', blk))
    return vals, nets


def filter_values(path):
    """(t1, t2, the zero's resistor or None) of the integrator, walked from U635's summing node."""
    vals, nets = netlist(path)
    at = {}
    for n, nodes in nets.items():
        for ref, _pin in nodes:
            at.setdefault(ref, set()).add(n)
    name = lambda want: next(n for n in nets if n.split("/")[-1] == want)       # noqa: E731
    s, out = name("INT_SUM"), name("VC_ANA")
    c = "C636"
    ends = at[c]
    rz = None
    for ref in vals:
        if ref[0] == "R" and len(at.get(ref, ())) == 2 and ref != "R635" and at[ref] & ends and at[ref] & {s, out} and not ends >= {s, out}:
            rz = ref
    cv = value(vals[c])
    return value(vals["R635"]) * cv, (value(vals[rz]) if rz else 0.0) * cv, rz


def loop(kd, t1, t2):
    """(crossover Hz, phase margin deg, natural frequency Hz, damping without the lags)"""
    def ol(w):
        s = 1j * w
        return kd * KO * (1 + s * t2) / (s * s * t1) / (1 + s / (2 * math.pi * F_MOD)) / (1 + s * 100.0 * 10e-9)
    lo, hi = 1.0, 1e8
    for _ in range(200):
        mid = math.sqrt(lo * hi)
        lo, hi = (mid, hi) if abs(ol(mid)) > 1 else (lo, mid)
    ph = math.degrees(cmath.phase(ol(lo)))
    ph = ph - 360 if ph > 0 else ph
    wn = math.sqrt(kd * KO / t1)
    return lo / 2 / math.pi, 180 + ph, wn / 2 / math.pi, wn * t2 / 2


def main(argv):
    path = argv[0] if argv else os.path.join(ROOT, "hardware", "checks", "netlist.net")
    t1, t2, rz = filter_values(path)
    print("t1 %.0f us, t2 %.0f us (%s)" % (t1 * 1e6, t2 * 1e6, rz or "no resistor in series with C636"))
    worst = 180.0
    for kd in LEVELS:
        fc, pm, fn, z = loop(kd, t1, t2)
        worst = min(worst, pm)
        print("  Kd %.2f V/rad: crossover %5.2f kHz, phase margin %6.1f deg; natural frequency %.2f kHz, damping %.2f" % (kd, fc / 1e3, pm, fn / 1e3, z))
    ok = worst >= 45
    print("analog_loop: %s, the worst phase margin %.1f deg (45 wanted)" % ("ok" if ok else "FAILED", worst))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
