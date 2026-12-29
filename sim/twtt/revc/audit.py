#!/usr/bin/env python3
"""audit.py: the sums behind the audit table of NOTES.md that the four older scripts do not print, and the reflections again at
rev C's own carriers, with one kind of reflection that sim/twtt/multipath.py leaves out.

    ~/.local/micromamba/envs/em/bin/python sim/twtt/revc/audit.py            (about a minute)
"""
import numpy as np

import common as K
import multipath as MP
import tdd as TD


def main():
    res = {}
    # 1. the mark: what the ways of rev C change. README's lab: 59 dB jack to jack, 38 dB
    mk = K.load("tdd.json")["mark_noise_ps"]["5.25 GHz"]
    mark = lambda s: float(np.exp(np.interp(s, [r[0] for r in mk], np.log([r[1] for r in mk]))))
    rows = []
    for name, snr in (("the lab as README has it", 38.0), ("the same through two T/R switches and four short cables (2 x 0.9 + 4 x 0.3 dB)", 35.0)):
        m = mark(snr)
        rows.append(dict(case=name, snr_db=snr, mark_ps=m, with_stamps_ps=float(np.hypot(m, 5.4 / np.sqrt(2))), in_1ms_ps=float(np.hypot(m, 5.4 / np.sqrt(2)) / 10), in_1s_ps=float(np.hypot(m, 5.4 / np.sqrt(2)) / np.sqrt(1e5))))
        print("  %-80s %.0f dB: a mark %.1f ps, with two stamps of 5.4 ps (measured) %.1f; 1e5 a second: %.2f ps in 1 ms, %.3f in 1 s" % (name, snr, m, rows[-1]["with_stamps_ps"], rows[-1]["in_1ms_ps"], rows[-1]["in_1s_ps"]))
    res["marks"] = rows
    # 2. reflections at 5.75 and 5.25 GHz
    MP.F1, MP.F2 = K.F575, K.F525
    T1, T2 = MP.Timer(K.F575), MP.Timer(K.F525)
    out = {}
    for h in (3.0, 10.0, 30.0):
        e = [MP.arrangement_errors(T1, T2, float(d), h, 24.0, None, {"ground": -0.3})["fdd_separate"] for d in np.logspace(np.log10(300), np.log10(1500), 40)]
        c, p = np.abs([x[0] for x in e]), np.abs([x[1] for x in e])
        out["%g m high" % h] = dict(code_median=float(np.median(c)), code_max=float(c.max()), carrier_median=float(np.median(p)), carrier_max=float(p.max()))
        print("  outdoors 0.3 to 1.5 km, dishes %2g m high, two carriers: marks %.1f ps median, %.0f at worst; carrier %.1f and %.1f" % (h, np.median(c), c.max(), np.median(p), p.max()))
    res["outdoor_revc_carriers"] = out
    rng = np.random.default_rng(11)
    for gain, name in ((24.0, "dishes"), (15.0, "horns")):
        e = []
        for _ in range(120):
            L = (rng.uniform(10, 14), rng.uniform(6, 10), rng.uniform(2.8, 4.0))
            x0, y0, h = rng.uniform(0.6, L[0] - 8.6), rng.uniform(1.0, L[1] - 1.0), rng.uniform(1.2, 1.8)
            g = {(ax, w): -(rng.uniform(0.4, 0.7) if ax == 2 and w == 0.0 else rng.uniform(0.3, 0.6)) * np.exp(1j * rng.normal(0, 0.3)) for ax in range(3) for w in (0.0, L[ax])}
            e.append(MP.arrangement_errors(T1, T2, 8.0, h, gain, L, g, y0=y0, x0=x0)["fdd_separate"])
        c = np.abs([x[0] for x in e])
        res["room_" + name] = dict(code_median=float(np.median(c)), code_90=float(np.percentile(c, 90)))
        print("  a room, 8 m, %s, two carriers: marks %.1f ps median, %.1f at the 90th percentile" % (name, np.median(c), np.percentile(c, 90)))
    # 3. one antenna, one carrier: the wave that goes to and fro on the antenna's own cable. It meets the power amplifier when
    # the station sends and the low-noise amplifier when it listens, so it is not the same both ways and does not cancel
    print("  ONE ANTENNA, ONE CARRIER: to and fro between the antenna and the amplifier (antenna 14 dB, amplifiers 10 dB of return loss: GUESS), ps rms over the phases")
    res["antenna_cable"] = []
    for L in (0.3, 1.0, 3.0):
        delay = 2 * L / (0.70 * 0.299792458)                # ns, cable at 0.70 c, plus nothing for the board
        amp = 10 ** (-(14 + 10 + 2 * 0.9 + 2 * 1.0 * L) / 20)   # both ways through the switch, and through a cable of 1.0 dB/m (thin coax)
        code, car = [], []
        for _ in range(60):
            e = [T1.errors([(amp * np.exp(2j * np.pi * rng.random()), delay)]) for _ in range(4)]     # A sends, B listens; B sends, A listens
            code.append((e[0][0] + e[1][0] - e[2][0] - e[3][0]) / 2)
            car.append((e[0][1] + e[1][1] - e[2][1] - e[3][1]) / 2)
        row = dict(cable_m=L, echo_db=20 * np.log10(amp), delay_ns=delay, marks_ps_rms=float(np.std(code)), carrier_ps_rms=float(np.std(car)))
        res["antenna_cable"].append(row)
        print("    %.1f m of cable: echo %.0f dB, %.1f ns late: marks %.1f, carrier %.2f" % (L, row["echo_db"], delay, row["marks_ps_rms"], row["carrier_ps_rms"]))
    # 4. small sums
    res["dropout_1s_ps"] = 0.5 * 1.7e-9 * 1e12
    print("  a dropout of 1 s: half of 1.7e-9 a second, squared time: %.0f ps from the drift alone (the drift is a guess)" % res["dropout_1s_ps"])
    res["adev_1s_from_0p1ps"] = float(np.sqrt(3) * 0.1e-12)
    print("  0.1 ps of white noise a reading at 1 s is an Allan deviation of %.1e" % res["adev_1s_from_0p1ps"])
    parts = dict(lvds_out=(1, 3), lvds_in=(1, 3), drive=(0, 0.1), rf_out=(0.2, 0.5), rf_in=(0.2, 0.5), arms=(0.3, 1), comparator=(0, 0.2))
    tx = np.array([parts["lvds_out"], parts["drive"], parts["rf_out"]]).sum(0)
    rx = np.array([parts["lvds_in"], parts["rf_in"], parts["arms"], parts["comparator"]]).sum(0)
    res["temperature"] = dict(tx=tx, rx=rx, difference=[float(tx[0] - rx[1]), float(tx[1] - rx[0])], carrier_only_tx=[0.2, 0.6], carrier_only_rx=[0.2, 0.5])
    print("  TIME_TRANSFER section 7's table summed: transmit %.1f to %.1f, receive %.1f to %.1f ps/C; the difference anywhere from %.1f to %+.1f; half of it moves the clock" % (*tx, *rx, tx[0] - rx[1], tx[1] - rx[0]))
    K.dump("audit.json", res)


if __name__ == "__main__":
    main()
