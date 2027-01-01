#!/usr/bin/env python3
"""What a cable plugged on, pulled off or shorted does while the receive antenna's DC feed is on (gen/blocks2.py antennas(): U1351, D1351, L1351, C1351, L1350, C1350, L811).

    OMP_NUM_THREADS=1 ~/.local/micromamba/envs/em/bin/python sim/circuit/mast_feed.py      2 s; writes mast_feed.json

Two questions. First the switch: a short makes the 1 uH go on drawing its current when the switch has opened, from the 1 uF and then from below ground, where the switch's
output may stand 0.3 V at the most (0.8 V for less than 1 us; TI SLVSFC9C). shorted() solves that with the track between chip and coil, a coil that saturates, and D1351 or no diode.
Then the first amplifier, behind 1.5 pF:

The feed goes 1 uF, 1 uH, 100 pF, 6.8 nH to the jack; from the jack 1.5 pF, 13 mm of line and 2.7 nH to ground lead to the first amplifier (PMA3-83LN+). All of it is linear while the
switch is on, so each case is solved exactly (modes), from a moment when a contact closes or opens at once: no arc, no resistance that a real contact has, so worse than life.
What an amplifier's pin can take is known in two ways: +16 dBm for ever, +19 dBm for five minutes (its sheet), and 250 V of the human body model once (class 1A), which is a pulse of
0.167 A that dies with 150 ns: 104 nJ in 50 ohm. The pin is taken as 50 ohm, or as a diode's 5 ohm, whichever is asked. The parts' losses are the coils' direct-current resistance only."""
import json
import os

import numpy as np

VJ = 15.0                                                               # V: the most that the DC jack may bring
LIMIT = 3334 / 6490.0                                                   # A: the switch's limit; it lets twice that through for the time that ITIMER gives, and trips above
HBM_A, HBM_NJ = 250 / 1500.0, (250 / 1500.0) ** 2 * 50 * 75e-9 * 1e9    # what class 1A promises, in 50 ohm
NAMES = ["vj", "i0", "va", "i1", "vf", "vc", "i2", "vn1", "i3", "vn2", "i4", "vn3", "i8"]


def system(r_ext, v_ext, r_feed, pin=50.0, feed=VJ):
    """x' = M x + b. r_ext: from the jack's pin to v_ext; r_feed: the switch from the DC jack"""
    k = {n: i for i, n in enumerate(NAMES)}
    m, b = np.zeros((len(NAMES),) * 2), np.zeros(len(NAMES))

    def d(name, value, **terms):
        for t, c in terms.items():
            m[k[name], k[t]] += c / value
    d("vj", 0.6e-12, i0=-1, i2=-1, vj=-1 / r_ext - 1e-5)                # the jack's pin and pad; i0 goes from the jack to node A
    b[k["vj"]] = v_ext / r_ext / 0.6e-12
    d("i0", 6.8e-9, vj=1, va=-1, i0=-0.08)
    d("va", 100e-12, i0=1, i1=1)                                        # i1 goes from the feed to node A
    d("i1", 1e-6, vf=1, va=-1, i1=-0.10)
    d("vf", 1e-6, i1=-1, vf=-1 / r_feed - 1e-4)
    b[k["vf"]] = feed / r_feed / 1e-6
    d("vc", 1.5e-12, i2=1)                                              # across C1350
    d("i2", 0.6e-9, vj=1, vc=-1, vn1=-1, i2=-0.1)
    d("vn1", 0.5e-12, i2=1, i3=-1)
    d("i3", 1.2e-9, vn1=1, vn2=-1)
    d("vn2", 0.5e-12, i3=1, i4=-1)
    d("i4", 1.2e-9, vn2=1, vn3=-1)
    d("vn3", 0.6e-12, i4=1, i8=-1, vn3=-1 / pin)
    d("i8", 2.7e-9, vn3=1, i8=-0.05)
    return m, b


def rest(m, b):
    return np.linalg.solve(m, -b)


def play(m, b, x0, t):
    w, v = np.linalg.eig(m)
    x1 = rest(m, b)
    return (x1[:, None] + (v * np.linalg.solve(v, (x0 - x1).astype(complex))) @ np.exp(np.outer(w, t))).real


def look(m, b, x0, pin):
    """peaks over all times from 1 ps to 30 us, and the energy in the amplifier's pin over the first 2 us"""
    k = {n: i for i, n in enumerate(NAMES)}
    fast, slow = np.linspace(0, 60e-9, 60001), np.linspace(0, 30e-6, 60001)
    a, s = play(m, b, x0, fast), play(m, b, x0, slow)
    v = a[k["vn3"]] - rest(m, b)[k["vn3"]]
    mid = play(m, b, x0, np.linspace(0, 2e-6, 200001))[k["vn3"]]
    p = lambda n: float(max(np.abs(a[k[n]]).max(), np.abs(s[k[n]]).max()))                    # noqa: E731
    return dict(amplifier_peak_v=round(float(np.abs(v).max()), 2), amplifier_peak_a=round(float(np.abs(v).max()) / pin, 3), amplifier_nj=round(float((mid ** 2).mean() / pin * 2e-6 * 1e9), 3),
                jack_peak_v=round(p("vj"), 1), c1351_peak_v=round(p("va"), 1), c1350_peak_v=round(p("vc"), 1), feed_peak_v=round(p("vf"), 1), l1351_peak_a=round(p("i1"), 1), l1350_peak_a=round(p("i0"), 1))


def shorted(diode, trip, cable=0.0):
    """A short at the jack (20 mohm) on a feed at 15 V; the switch opens `trip` after it (500 ns typical, its sheet's t_SC). States: the capacitor at the chip, the track's current,
    the node at the coil's foot, the coil's current. diode: (volts, ohms) of the one at the coil's foot, or None. The chip's own way from ground to OUT is taken as 0.65 V and 50 mohm."""
    from scipy.integrate import solve_ivp
    track_r, track_l, r, c = 0.10, 12e-9, 0.035 + 0.068 + 0.020, 1e-6     # 25 mm of 0.25 mm track (0.2 until 2026-12-31); the two coils and the short
    coil = lambda i: 1e-6 / (1 + (i / 12.0) ** 2) + cable               # noqa: E731  5.6 A takes a fifth of it away, as its sheet has it
    from_ground = lambda v, p: max(-v - p[0], 0) / p[1] if p and v < 0 else 0.0                  # noqa: E731
    chip = (0.65, 0.05)

    def f(t, x):
        vc, it, vn, il = x
        return [((VJ - vc) / 0.05 * (t < trip) - it + from_ground(vc, chip)) / c, (vc - vn - track_r * it) / track_l, (it - il + from_ground(vn, diode)) / 180e-12, (vn - r * il) / coil(il)]
    s = solve_ivp(f, (0, 12e-6), [VJ, 0, VJ, 0], method="LSODA", rtol=1e-6, atol=1e-6, max_step=5e-9)
    i = np.array([from_ground(v, chip) for v in s.y[0]])
    d = np.array([from_ground(v, diode) for v in s.y[2]])
    under = lambda v: round(float(np.sum(np.diff(s.t)[s.y[0][:-1] < v])) * 1e6, 2)                                        # noqa: E731
    return dict(coil_peak_a=round(float(s.y[3].max()), 1), out_lowest_v=round(float(s.y[0].min()), 2), us_under_0v3=under(-0.3), us_under_0v8=under(-0.8), chip_peak_a=round(float(i.max()), 1), chip_uc=round(float(np.trapezoid(i, s.t)) * 1e6, 1),
                diode_peak_a=round(float(d.max()), 1), diode_uc=round(float(np.trapezoid(d, s.t)) * 1e6, 1))


def main():
    # the check of the solver: energy in a coil that is let go must turn up in the capacitor beside it
    m, b = system(1e9, 0, 0.05, pin=1e6, feed=0.0)
    x = np.zeros(len(NAMES))
    x[NAMES.index("i1")] = 1.0
    top = np.abs(play(m, b, x, np.linspace(0, 60e-9, 60001))[NAMES.index("va")]).max()
    good = 90 < top < 101                                               # 1 A x sqrt(1 uH / 100 pF) = 100 V, less what goes to the pin's own capacitance and the losses
    ss34 = (0.32, 0.045)                                                # 0.45 V at 3 A, 0.8 V at 10 A
    short = {}
    for trip in (0.5e-6, 1.0e-6):
        for cable, where in ((0.0, "at the jack"), (1e-6, "behind some 4 m of cable")):
            for name, p in (("no diode", None), ("D1351", ss34)):
                q = short["%s, open after %.1f us, %s" % (where, trip * 1e6, name)] = shorted(p, trip, cable)
                print("a short %-25s the switch open after %.1f us, %-8s: coil %4.1f A; out of the chip's output %4.1f A and %4.1f uC; the diode %4.1f A and %4.1f uC" % (
                    where + ",", trip * 1e6, name, q["coil_peak_a"], q["chip_peak_a"], q["chip_uc"], q["diode_peak_a"], q["diode_uc"]))
    pairs = [(short[k], short[k.replace("no diode", "D1351")]) for k in short if "no diode" in k]
    eases = min(a["chip_uc"] / b["chip_uc"] for a, b in pairs)
    print("the diode takes at least %.0f parts in %.0f of the charge that the chip would have to give" % (eases - 1, eases))
    res = {"shorted": short, "solver": dict(coil_let_go_at_1_A_v=round(float(top), 1), by_hand_v=100.0)}
    cases = {}
    for pin in (50.0, 5.0):
        opened = system(1e9, 0, 0.05, pin)
        for name, x0, after in (
            ("a cable with nothing at its far end is plugged on (the first 50 ohm of it)", rest(*opened), system(50.0, 0, 0.05, pin)),
            ("a short is plugged on, at the jack itself (the coil: see above)", rest(*opened), system(0.02, 0, 1e9, pin)),
            ("a cable is pulled off that carries 0.5 A, the limit", rest(*system(VJ / LIMIT, 0, 0.05, pin)), opened),
            ("a cable is pulled off that carries 1.0 A, twice the limit", rest(*system(VJ / (2 * LIMIT), 0, 0.05, pin)), opened),
            ("a mast unit still charged to 15 V is plugged on, the feed off", np.zeros(len(NAMES)), system(0.05, VJ, 1e9, pin)),
        ):
            r = look(*after, x0, pin)
            cases.setdefault(name, {})["pin %g ohm" % pin] = r
    for n, c in cases.items():
        r, q = c["pin 50 ohm"], c["pin 5 ohm"]
        print("%-76s amplifier %5.1f V, %.2f A, %.2f nJ (as a diode: %.2f A, %.2f nJ); C1351 %3.0f V, C1350 %3.0f V, the feed %2.0f V, L1351 %4.1f A" % (
            n + ":", r["amplifier_peak_v"], r["amplifier_peak_a"], r["amplifier_nj"], q["amplifier_peak_a"], q["amplifier_nj"], r["c1351_peak_v"], r["c1350_peak_v"], r["feed_peak_v"], r["l1351_peak_a"]))
    res["cases"] = cases
    res["class_1A"] = dict(peak_a=round(HBM_A, 3), nj_in_50_ohm=round(HBM_NJ, 0))
    print("class 1A of the human body model is %.2f A and %.0f nJ in 50 ohm" % (HBM_A, HBM_NJ))
    worst = max(max(c[p]["amplifier_nj"] for p in c) for c in cases.values())
    print("the solver: a coil let go at 1 A gives %.0f V (100 by hand)" % top)
    res["worst_nj"] = worst
    json.dump(res, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "mast_feed.json"), "w"), indent=1)
    good &= worst < HBM_NJ / 10 and eases > 5
    # the eFuse's own limits at OUT (tps25947.txt Table 6.1): -0.3 V, and -0.8 V for under 1 us. The diode is TI's remedy, and with it the pin still goes past both: so a short on a live feed stays a
    # fault that the board is not promised to survive, and docs/BRINGUP.md says to switch the feed off before a cable is touched (Astra's D2, 2026-12-31)
    d = [q for k, q in short.items() if "D1351" in k]
    inside = all(q["out_lowest_v"] >= -0.8 and q["us_under_0v3"] < 1.0 for q in d)
    res["short_within_the_sheet"] = inside
    json.dump(res, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "mast_feed.json"), "w"), indent=1)
    print("a short on a live feed: the eFuse's OUT goes to %.2f V and stays under -0.3 V for up to %.1f us, %s its sheet's limits (-0.8 V for 1 us, else -0.3)" % (
        min(q["out_lowest_v"] for q in d), max(q["us_under_0v3"] for q in d), "inside" if inside else "OUTSIDE"))
    print("mast_feed: %s" % ("PASS for cables plugged and pulled; a short on a live feed is %s" % ("inside the sheet too" if inside else "not covered: feeds off before a cable is touched") if good else "FAIL"))
    return not good


if __name__ == "__main__":
    raise SystemExit(main())
