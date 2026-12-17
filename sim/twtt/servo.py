#!/usr/bin/env python3
"""servo.py: station B's clock steered by two-way time transfer while the link changes (docs/TIME_TRANSFER.md
section 6).

    ~/.local/micromamba/envs/em/bin/python sim/twtt/servo.py

The model:
- B's raw clock is its VCXO, locked to A's carrier: it runs at A's frequency, delayed by the one-way path tau_AB(t),
  with the recovered clock's own noise (0.2 ps rms, sim/twtt/ref_noise.py).
- Every update (1 ms) the two-way exchange gives B's offset: (B - A) + (tau_AB - tau_BA)/2 + noise. The noise is
  the mark centre's (sim/twtt/edge_timing.py: per mark, with a time stamp's spread) over the marks in that ms, both
  directions.
- B steers its own timescale (its 10 MHz, its 1 pps, its time stamps) with an integrating loop of bandwidth fs. An
  update whose offset jumps by more than 6 sigma is taken as a carrier cycle slip or a re-lock and applied at once.
- When the link drops, B coasts on its VCXO with the DAC held: the VCXO's frequency then walks with temperature (its
  sheet's +-50 ppm over -40 to 85 C, taken as 1 ppm/C at the worst, at 0.1 C/min with the fan on: 1.7e-9 a second)
  and with its own noise (5e-10 at 1 s, est.). When the link returns the carrier loop re-locks (about 1.2 ms,
  README) at an unknown carrier cycle, and the code exchange finds the offset again.

What two-way transfer cannot see is the part of the path that differs between the directions: the modules'
transmit-less-receive delays (their temperature), reflections at two carriers, antennas that move apart. It goes
straight into B's error (half of it). Each scenario prints both parts.

Writes sim/twtt/out/servo.json and docs/images/twtt_servo.svg.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chain  # noqa: E402

OUT = os.path.join(HERE, "out")
TS = 1e-3                                  # s an update
C = 0.299792458                            # m/ns


_NOISE = json.load(open(os.path.join(OUT, "edge_timing.json")))["noise"]


def per_mark_ps(snr_db, tdc_ps=12.0):
    """a mark's centre spread at this S/N (edge_timing.json) with two time stamps"""
    s = np.interp(snr_db, [r["snr_db"] for r in _NOISE], [r["centre_ps"] for r in _NOISE])
    return np.hypot(s, tdc_ps / np.sqrt(2))


def run(T, path_ps, nonrecip_ps, snr_db, rate=1e5, fs=20.0, outage=None, seed=1, tdc_ps=12.0, noise=True):
    """B's error against A's clock (ps) over T seconds of 1 ms updates.
    path_ps(t): the reciprocal path's change; nonrecip_ps(t): tau_AB - tau_BA; snr_db(t); outage (t0, t1) s."""
    rng = np.random.default_rng(seed)
    n = int(T / TS)
    t = np.arange(n) * TS
    r = path_ps(t)
    d = nonrecip_ps(t)
    snr = snr_db(t)
    sig_mark = per_mark_ps(snr, tdc_ps)
    noise_c = rng.normal(0, 0.2, n) * noise
    noise_m = rng.normal(0, 1.0, n) * noise
    sig_upd = sig_mark / np.sqrt(rate * TS) / np.sqrt(2)          # both directions, halved
    g = 2 * np.pi * fs * TS                                        # integrator gain per update
    x_raw = np.zeros(n)                                            # B's VCXO timescale less A's (ps)
    u = 0.0
    err = np.zeros(n)
    meas_ok = np.ones(n, bool)
    drift = 0.0                                                     # ps a second, while coasting
    vc_noise = 0.0
    c_slip = 0.0                                                    # the carrier cycles taken on re-lock (ps)
    period = 1e12 / 5.8e9
    lock_at = None
    for k in range(n):
        tk = t[k]
        coasting = outage is not None and outage[0] <= tk < outage[1]
        if coasting:
            meas_ok[k] = False
            dt_c = tk - outage[0]
            # frequency walking with temperature (1.7e-9 /s) and the VCXO's own noise (random walk of frequency)
            vc_noise += rng.normal(0, 5e-10 * np.sqrt(TS)) * 1e12 * TS
            x_raw[k] = x_raw[k - 1] + (1.7e-9 * dt_c) * 1e12 * TS + vc_noise
            lock_at = tk + 1.2e-3
        else:
            if lock_at is not None and tk >= lock_at and outage is not None and tk >= outage[1]:
                # re-locked: the carrier loop pulls the coasted VCXO onto the nearest carrier cycle (the drift is
                # a few Hz at the LO: no search, so no jump of more than half a cycle from where it coasted to)
                c_slip += np.round((x_raw[k - 1] - (-r[k] + c_slip)) / period) * period
                lock_at = None
            if outage is not None and outage[1] <= tk < outage[1] + 1.2e-3:
                meas_ok[k] = False
                x_raw[k] = x_raw[k - 1]
            else:
                x_raw[k] = -r[k] + c_slip + noise_c[k]
        e = x_raw[k] + u
        err[k] = e
        if meas_ok[k]:
            m = e + d[k] / 2 + noise_m[k] * sig_upd[k]
            if abs(m) > max(6 * sig_upd[k], 20.0):
                u -= m                                              # a jump: a slip or a re-lock, applied at once
            else:
                u -= g * m
    seen = err + d / 2                # the offset the exchange measures: B steers it to zero, so B's true error,
    return t, err, seen, sig_upd      # err, settles at minus half the part of the path it cannot see


def summary(name, t, err, seen, settle=1.0):
    """B's true error against A (err), and the offset the exchange still sees after steering (seen)"""
    k = t > settle
    return dict(name=name, rms_ps=float(np.std(err[k])), mean_ps=float(np.mean(err[k])),
                max_ps=float(np.max(np.abs(err[k]))), seen_max_ps=float(np.max(np.abs(seen[k]))))


def main():
    res = {"scenarios": [], "sway": [], "bandwidth": []}
    Z = lambda t: np.zeros_like(t)
    snr38 = lambda t: np.full_like(t, 38.0)
    scen = [
        ("quiet, 38 dB, across the lab", Z, Z, snr38, None),
        ("air drifting outdoors: 300 ps over 10 min (humidity, 1 km)", lambda t: 300 * t / 600, Z, snr38, None),
        ("mast sway 1 cm at 0.5 Hz (33 ps)", lambda t: 33.4 * np.sin(2 * np.pi * 0.5 * t), Z, snr38, None),
        ("vibration 0.1 mm at 30 Hz (0.33 ps)", lambda t: 0.334 * np.sin(2 * np.pi * 30 * t), Z, snr38, None),
        ("fade to 25 dB for 20 s", Z, Z, lambda t: np.where((t > 10) & (t < 30), 25.0, 38.0), None),
        ("link lost for 10 ms", Z, Z, snr38, (20.0, 20.01)),
        ("link lost for 1 s", Z, Z, snr38, (20.0, 21.0)),
        ("B warming 10 C in 10 min, 2 ps/C (not corrected)", Z, lambda t: 2.0 * 10 * np.clip(t / 600, 0, 1), snr38,
         None),
        ("a person crossing, FDD with horns (multipath.py)", Z, None, snr38, None),
    ]
    mp = json.load(open(os.path.join(OUT, "multipath.json")))["walk"]
    ys = np.array([w["y"] for w in mp])
    code = np.array([w["fdd_separate"][0] for w in mp])
    for name, pth, nr, sn, out in scen:
        T = 60.0 if "warming" not in name and "drifting" not in name else 600.0
        if nr is None:   # walking at 1 m/s across 6 m, from t = 20 s; the two-way error (already halved) doubled back
            nr = lambda t: np.where((t > 20) & (t < 26), 2 * np.interp(np.clip(t - 20.0, 0, 6.0) - 3.0, ys, code), 0.0)
        t, err, seen, sig = run(T, pth, nr, sn, outage=out)
        s = summary(name, t, err, seen)
        res["scenarios"].append(s)
        if name.startswith(("mast", "link lost for 1 s", "a person", "fade")):
            k = slice(None, None, 10)
            s["trace"] = dict(t=t[k].tolist(), err=err[k].tolist())
        print("  %-60s B less A: mean %+7.2f ps, %6.2f rms, %8.2f max | the offset still seen: %7.2f max"
              % (name, s["mean_ps"], s["rms_ps"], s["max_ps"], s["seen_max_ps"]))
    # how fast: a reciprocal sway of 10 ps amplitude at f, against the loop's bandwidth
    for fs in (2.0, 20.0, 100.0):
        for f in (0.01, 0.03, 0.1, 0.3, 1.0, 2.0, 5.0, 10.0, 20.0, 50.0):
            t, err, tot, _ = run(max(30.0, 20 / f), lambda t: 10 * np.sin(2 * np.pi * f * t), Z, snr38, fs=fs, seed=3,
                                 noise=False)
            k = t > 2.0
            res["sway"].append(dict(fs=fs, f=f, rms_ps=float(np.std(err[k])), amp_fraction=float(np.std(err[k]) * np.sqrt(2) / 10)))
    # the loop's bandwidth against the noise it lets through, quiet, at three S/N
    for snr in (25.0, 30.0, 38.0):
        for fs in (0.5, 2.0, 5.0, 20.0, 50.0, 100.0):
            t, err, tot, _ = run(30.0, Z, Z, lambda t, s=snr: np.full_like(t, s), fs=fs, seed=5)
            res["bandwidth"].append(dict(snr=snr, fs=fs, rms_ps=float(np.std(err[t > 2]))))
    for snr in (25.0, 30.0, 38.0):
        print("  quiet at %2d dB: B's noise %s" % (snr, ", ".join("%.2f ps at %g Hz" % (b["rms_ps"], b["fs"])
                                                                 for b in res["bandwidth"] if b["snr"] == snr)))
    for fs in (2.0, 20.0, 100.0):
        print("  loop %5.0f Hz: a 10 ps sway leaves %s" % (fs, ", ".join("%.2f ps rms at %g Hz" % (s["rms_ps"], s["f"])
                                                                         for s in res["sway"] if s["fs"] == fs)))
    json.dump(res, open(os.path.join(OUT, "servo.json"), "w"))
    figure(res)


def figure(res):
    RF = chain.RF
    plt = RF._plt()
    fig, axs = plt.subplots(1, 3, figsize=(15.5, 4.6))
    ax = axs[0]
    for fs, col in ((2.0, RF.BLUE), (20.0, RF.ORANGE), (100.0, RF.AQUA)):
        rows = [s for s in res["sway"] if s["fs"] == fs]
        ax.loglog([s["f"] for s in rows], [s["amp_fraction"] for s in rows], "o-", color=col, ms=4)
        ax.text(rows[1]["f"], rows[1]["amp_fraction"] * 1.7, "loop %g Hz" % fs, color=col, fontsize=9, ha="right",
                va="bottom")
    ax.set_xlim(0.006, 80)
    ax.set_xlabel("how fast the path changes (Hz)")
    ax.set_ylabel("fraction left in B's clock")
    ax.set_title("A path change both ways: followed")
    RF._subtitle(ax, "a reciprocal sway; what B's steering leaves of it (no noise)")
    ax = axs[1]
    for snr, col in ((25.0, RF.ORANGE), (30.0, RF.BLUE), (38.0, RF.AQUA)):
        rows = [b for b in res["bandwidth"] if b["snr"] == snr]
        ax.loglog([b["fs"] for b in rows], [b["rms_ps"] for b in rows], "o-", color=col, ms=4)
        ax.text(rows[-1]["fs"] * 1.2, rows[-1]["rms_ps"], "%g dB" % snr, color=col, fontsize=9, va="center")
    ax.set_xlim(0.3, 300)
    ax.set_xlabel("B's steering bandwidth (Hz)")
    ax.set_ylabel("B's clock noise (ps rms)")
    ax.set_title("Noise against bandwidth")
    RF._subtitle(ax, "1e5 marks a second each way; Zynq-7000 time stamps (12 ps)")
    ax = axs[2]
    for s, col in zip([s for s in res["scenarios"] if "trace" in s], (RF.BLUE, RF.ORANGE, RF.AQUA, RF.INK2)):
        tr = s["trace"]
        ax.plot(tr["t"], tr["err"], color=col, lw=1.0, label=s["name"])
    ax.set_ylim(-60, 60)
    ax.text(21.3, 52, "link lost 20-21 s: to\n0.8-1.4 ns, off scale", fontsize=8.5, color=RF.AQUA)
    ax.set_xlabel("s")
    ax.set_ylabel("B's clock less A's (ps)")
    ax.set_title("Four disturbances")
    RF._subtitle(ax, "B's true error, including what the exchange cannot see")
    ax.legend(fontsize=7.8, loc="lower left")
    RF._source(fig, "sim/twtt/servo.py: 1 ms updates; the mark noise of sim/twtt/edge_timing.py; an integrating "
               "steer, jumps over 6 sigma applied at once.")
    fig.tight_layout()
    RF._save(fig, "twtt_servo")


if __name__ == "__main__":
    main()
