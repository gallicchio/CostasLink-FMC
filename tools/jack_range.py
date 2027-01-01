#!/usr/bin/env python3
"""Does the DC jack work over the whole range its label promises, 11 to 15 V?

    python3 tools/jack_range.py [netlist]          default hardware/checks/netlist.net; exit 1 if not

U350's window comes from two dividers on JACK_IN, which is the jack less D350's drop. A supply rings above its own
voltage as it is plugged in, so the overvoltage lockout trips then even at 12 V, and the module starts only if the
supply's steady voltage lies under the level at which the lockout lets go again: that level counts, not the trip.
And the trip must stay under what the parts behind it stand (the mast feeds' TPS259470A: 18 V, recommended).
Both at every corner leave room for a supply of 15.4 V, 15 V and 2.7 %; one 5 % high works with typical parts.
A third divider says "the jack is good" to the FMC's eFuse U200, which then stays off: JACK_GOOD, R358 over R359, let go by U350's AUXOFF once U350 is fully on. It has to lie over the highest level
at which U200's OVLO trips from the lowest voltage at which U350 turns on, or both supplies feed the bus side by side (Astra's A1, 2026-12-31: 402k over 56k2 gave 1.12 V there), and under what
the pin bears. Thresholds: the TPS259470's data sheet, 6.5 (UVLO 1.183 to 1.223 V rising; OVLO 1.183 to 1.223 rising, 1.076 to 1.116
falling); 1 % resistors; the SS34 drops 0.25 V when nearly unloaded and hot, 0.45 V at 1 A.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "sim", "lock"))
from analog_loop import netlist, value                                  # noqa: E402

RANGE = (11.0, 15.4)                                                    # V at the jack
RISE, FALL = (1.183, 1.223), (1.076, 1.116)
V_DIODE = (0.25, 0.45)
BEHIND = 18.0                                                           # V, TPS2595x0 recommended maximum
LEAK = 3.1e-6                                                           # A, what the two pins may draw from the divider: AUXOFF 3 uA (tps25947.txt L517), OVLO 0.1 (L436)
PIN_MAX = 5.0                                                           # V, AUXOFF's recommended maximum (L351)


def level(top, bottom, vth):
    """(lowest, highest) voltage at the divider's top for the threshold's range, 1 % resistors."""
    k = [1 + top * a / (bottom * b) for a in (0.99, 1.01) for b in (0.99, 1.01)]
    return vth[0] * min(k), vth[1] * max(k)


def main(argv):
    path = argv[0] if argv else os.path.join(ROOT, "hardware", "checks", "netlist.net")
    vals, _nets = netlist(path)
    v = lambda r: value(vals[r])                                        # noqa: E731
    on, trip, back = level(v("R350"), v("R351"), RISE), level(v("R356"), v("R357"), RISE), level(v("R356"), v("R357"), FALL)
    lo, hi = RANGE[0] - V_DIODE[1], RANGE[1] - V_DIODE[0]
    print("at JACK_IN: on above %.2f to %.2f V; locked out above %.2f to %.2f V, back below %.2f to %.2f V" % (on + trip + back))
    print("%g to %g V at the jack gives %.2f to %.2f V there" % (RANGE + (lo, hi)))
    bad = []
    top, foot = v("R358"), v("R359")
    both = [top * a * foot * b / (top * a + foot * b) for a in (0.99, 1.01) for b in (0.99, 1.01)]
    share = [foot * b / (top * a + foot * b) for a in (0.99, 1.01) for b in (0.99, 1.01)]
    good, most = on[0] * min(share) - LEAK * max(both), BEHIND * max(share)
    print("JACK_GOOD: %.3f V or more once U350 is on (U200 is off for certain over %.3f V); %.2f V at %g V" % (good, RISE[1], most, BEHIND))
    if good < RISE[1]:
        bad.append("with the jack at %.2f V both eFuses may be on: JACK_GOOD %.3f V, U200's OVLO trips at up to %.3f V" % (on[0], good, RISE[1]))
    if most > PIN_MAX:
        bad.append("JACK_GOOD may reach %.2f V, over the pins' %.1f V" % (most, PIN_MAX))
    if hi > back[0]:
        bad.append("a high supply may stay locked out after its plug-in ring: %.2f V, let go below %.2f V" % (hi, back[0]))
    if lo < on[1]:
        bad.append("a low supply may not turn it on: %.2f V, on above %.2f V" % (lo, on[1]))
    if trip[1] > BEHIND:
        bad.append("the bus may reach %.2f V, over %.1f V" % (trip[1], BEHIND))
    for b in bad:
        print("  FAULT: " + b)
    print("jack_range: %s" % ("FAILED" if bad else "ok"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
