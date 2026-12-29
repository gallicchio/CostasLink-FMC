#!/usr/bin/env python3
"""tone.py: the calibration tone of rev C: the 21st and 23rd harmonics of a 250 MHz ECL square wave, from the NB7L1008's pin to
the receiver's input, and what the receiver can do with them.

    ~/.local/micromamba/envs/em/bin/python sim/twtt/revc/tone.py

From the data sheet (datasheets/revC/nb7l1008.pdf, table 5): rise and fall 20 to 80 %: 20 / 50 / 80 ps (least, typical, most);
amplitude 400 mV at least for a clock under 5 GHz, about 750 mV typical at low frequency (table and figure 2); the output's duty
cycle 45 / 49-51 / 55 %. The edge's shape is in no sheet: Gaussian (docs/REVC_PLAN.md's), a straight ramp and one pole are compared.
The network is gen/blocks3.py's (R1670 to R1674, the 47 pF, two SKY13370, R801); track lengths from the board file.
"""
import os
import sys

import numpy as np

import common as K

F0, N = 250e6, (21, 23)
TR = dict(fastest=20e-12, typical=50e-12, slowest=80e-12)
LINE_DB_MM = 0.034                                     # sim/aslaid/cascade.py: 0.034 dB/mm at 5.8 GHz on this stack
TRACK_MM = 5.1 + 1.1 + 52.8 + 1.0 + 0.7 + 30.4         # TONE_PAD, TONE_SW, TONE_RX, INJ_TONE, INJ_C, INJ_LINE
SW_DB = 1.15                                           # SKY13370, 3.8 to 5.85 GHz, typical (1.30 most)


def edge(f, tr, shape):
    if shape == "gaussian":
        s = tr / (2 * 0.841621)                        # 20 to 80 % of a Gaussian step = 1.683 sigma
        return np.exp(-(2 * np.pi * f * s) ** 2 / 2)
    if shape == "ramp":
        return np.abs(np.sinc(f * tr / 0.6))
    return 1 / np.sqrt(1 + (2 * np.pi * f * tr / np.log(4)) ** 2)     # one pole


def harmonic_vpk(n, vpp, tr, shape="gaussian", duty=0.5):
    """The peak voltage of the n-th harmonic of a pulse train vpp high with the given duty cycle."""
    return 2 * vpp / (np.pi * n) * abs(np.sin(np.pi * n * duty)) * edge(n * F0, tr, shape)


def dbm(vpk):
    return 10 * np.log10(np.maximum(vpk, 1e-12) ** 2 / 100 / 1e-3)


def fft_check(n, vpp, tr, duty):
    """The same from a sampled wave with Gaussian edges, as a check of the formula"""
    from scipy.special import erf
    m = 1 << 14
    t = np.arange(m) / m / F0
    s = tr / (2 * 0.841621)
    v = np.zeros(m)
    for k in (-1, 0, 1, 2):
        v += 0.5 * (erf((t - k / F0) / s / np.sqrt(2)) - erf((t - (k + duty) / F0) / s / np.sqrt(2)))
    return 2 * abs(np.fft.fft(vpp * v)[n]) / m


def feed(f, c402=0.0, c1k=0.0):
    """dB from the level the pin would give 50 ohm to the level in the 50 ohm receive line, and its parts. The pin is taken as a
    stiff source (an emitter follower), so the level at the pad's input is the pin's own voltage."""
    z = lambda r, c: 1 / (1 / r + 2j * np.pi * f * c)
    zs, r2 = z(402.0, c402), 51.0
    voc = r2 / (r2 + zs)                               # the pad's open-circuit voltage
    zout = r2 * zs / (r2 + zs)
    # a 50 ohm line to R801, which stands at its end into 50 || 50: the wave that arrives, doubled at the nearly open end
    wave = 50 / (50 + zout) * voc
    zl = z(1000.0, c1k) + 25.0
    v_end = wave * 2 * zl / (zl + 50)
    v_rx = v_end * 25.0 / zl
    loss = 2 * SW_DB + LINE_DB_MM * TRACK_MM
    return 20 * np.log10(abs(v_rx)) - loss, dict(pad_db=20 * np.log10(abs(wave)), r801_db=20 * np.log10(abs(v_rx / wave)), switches_db=-2 * SW_DB, track_db=-LINE_DB_MM * TRACK_MM)


def adc_fold():
    """How much the ADC's sampling adds to the noise density near zero: 80 MS/s of an arm (sim/baseband.py) and the ADC's own 200 MHz."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    import baseband as BB
    h2 = lambda f: np.abs(BB.receive(f)) ** 2 / (1 + (f / 200e6) ** 2)
    k = np.arange(-200, 201) * 80e6
    return float(np.sum(h2(k)))


def main():
    res = dict(lines={}, chain={}, duty=[], snr=[])
    print("THE LINES AT THE PIN, dBm into 50 ohm, 750 mV and 50 % duty")
    for n in N:
        for name, tr in TR.items():
            row = {s: float(dbm(harmonic_vpk(n, 0.75, tr, s))) for s in ("gaussian", "ramp", "one pole")}
            res["lines"]["%d x 250 MHz, %s edges" % (n, name)] = row
            print("  %d x 250 MHz = %.2f GHz, %-8s %2.0f ps: " % (n, n * 0.25, name, tr * 1e12) + ", ".join("%s %.1f" % kv for kv in row.items()))
        a, b = harmonic_vpk(n, 0.75, 50e-12), fft_check(n, 0.75, 50e-12, 0.5)
        assert abs(a / b - 1) < 0.01, (a, b)
    print("  the least amplitude of the sheet, 400 mV, takes off %.1f dB" % (20 * np.log10(0.75 / 0.4)))
    print("FROM THE PIN TO THE RECEIVER'S INPUT")
    lv = {}
    for n in N:
        f = n * F0
        ideal, parts = feed(f)
        real, _ = feed(f, 0.03e-12, 0.04e-12)
        at_pin = float(dbm(harmonic_vpk(n, 0.75, 50e-12)))
        slow = float(dbm(harmonic_vpk(n, 0.75, 80e-12)))
        lv[n] = dict(freq_ghz=f / 1e9, pin_dbm=at_pin, feed_db=ideal, parts=parts, receiver_dbm=at_pin + ideal, receiver_dbm_with_parasitics=at_pin + real,
                     receiver_dbm_slowest=slow + ideal, receiver_dbm_slowest_400mV=slow + ideal - 20 * np.log10(0.75 / 0.4))
        print("  %.2f GHz: pin %.1f; pad %.1f, R801 %.1f, two switches %.1f, %.0f mm of track %.1f: %.1f dBm at the receiver; with 0.03 and 0.04 pF across the "
              "402 ohm and the 1 kohm (GUESS) %.1f; slowest edges %.1f, and 400 mV %.1f" % (f / 1e9, at_pin, parts["pad_db"], parts["r801_db"], parts["switches_db"], TRACK_MM, parts["track_db"],
                                                                         at_pin + ideal, at_pin + real, slow + ideal, lv[n]["receiver_dbm_slowest_400mV"]))
    res["chain"] = {"%.2f GHz" % (n / 4): v for n, v in lv.items()}
    print("DUTY CYCLE (dB against 50 %): the n-th line goes with |sin(pi n d)|")
    ds = np.linspace(0.45, 0.55, 401)
    for n in (20, 21, 22, 23, 24):
        rel = 20 * np.log10(np.maximum(np.abs(np.sin(np.pi * n * ds)), 1e-4))
        res["duty"].append(dict(n=n, duty=ds[::4], rel_db=rel[::4]))
        print("  n = %d: " % n + ", ".join("%.1f %%: %+.1f" % (100 * d, 20 * np.log10(max(abs(np.sin(np.pi * n * d)), 1e-4))) for d in (0.45, 0.47, 0.475, 0.48, 0.49, 0.495, 0.50)))
    res["duty_null_percent"] = {str(n): 50 - 50.0 / n for n in N}
    print("  the lines vanish at a duty cycle of %.2f %% (5.25 GHz) and %.2f %% (5.75 GHz), and at 100 % less that; 45 to 55 %% is allowed to the Si549, the LMK1D1204 and the NB7L1008 each"
          .replace("100 % less", "100 %% less") % (50 - 50 / 21, 50 - 50 / 23))
    # how likely: three parts in a row, each error Gaussian. The sheets give limits only, so the spread is a GUESS, and swept
    rng = np.random.default_rng(3)
    res["duty_chance"] = []
    for sig in (0.25, 0.5, 1.0, 1.7):
        d = 0.5 + rng.normal(0, sig / 100, 400000)
        loss = {n: 20 * np.log10(np.maximum(np.abs(np.sin(np.pi * n * d)), 1e-6)) for n in N}
        row = dict(sigma_percent=sig, p_5p25_down_10db=float(np.mean(loss[21] < -10)), p_5p75_down_10db=float(np.mean(loss[23] < -10)),
                   p_either=float(np.mean((loss[21] < -10) | (loss[23] < -10))), median_loss_db=float(np.median(loss[23])))
        res["duty_chance"].append(row)
        print("  if the whole chain's duty error is %.2f %% rms (GUESS): a line is 10 dB down or more on %.1f %% of boards" % (sig, 100 * row["p_either"]))
    fold = adc_fold()
    res["adc_fold_db"] = 10 * np.log10(fold)
    print("NOISE: the arms and the converter's divider pass far more than its 40 MHz: folding adds %.1f dB to the noise density" % res["adc_fold_db"])
    for n in N:
        f = n * F0
        for nf in (3.0, 6.0):
            for lab, lev in (("typical", lv[n]["receiver_dbm"]), ("slowest edges, 400 mV", lv[n]["receiver_dbm_slowest_400mV"]), ("duty 48 %", lv[n]["receiver_dbm"] + 20 * np.log10(abs(np.sin(np.pi * n * 0.48))))):
                cn0 = lev - (K.KT + nf)
                for T in (1e-3, 1e-2, 0.1, 1.0, 10.0):
                    # on all the time, noise alone; then as it is used: on half the time, off half (the difference: 4 x the variance), folded noise, in 5 % guard time
                    base = 1 / np.sqrt(2 * 10 ** (cn0 / 10) * T)
                    used = base * np.sqrt(4 * fold / 0.05)
                    res["snr"].append(dict(ghz=f / 1e9, nf_db=nf, case=lab, level_dbm=lev, cn0_dbhz=cn0, T=T, snr_db=cn0 + 10 * np.log10(T), ps=base / (2 * np.pi * f) * 1e12, ps_as_used=used / (2 * np.pi * f) * 1e12))
    for r in res["snr"]:
        if r["T"] in (1e-3, 1.0):
            print("  %.2f GHz, noise figure %g dB, %-22s %6.1f dBm, C/N0 %.0f dBHz: in %g s S/N %.0f dB, %.5f ps; on and off in 5 %% of the time, noise folded: %.4f ps"
                  % (r["ghz"], r["nf_db"], r["case"], r["level_dbm"], r["cn0_dbhz"], r["T"], r["snr_db"], r["ps"], r["ps_as_used"]))
    # the comb itself, for the figure: every multiple from 4.5 to 6.5 GHz at the receiver, 50 % and a 1 % duty error (the sheet's typical 49/51)
    comb = []
    for n in range(18, 27):
        fd = feed(n * F0)[0]
        comb.append(dict(n=n, ghz=n * 0.25, dbm_50=float(dbm(harmonic_vpk(n, 0.75, 50e-12, duty=0.5)) + fd) if n % 2 else None, dbm_49=float(dbm(harmonic_vpk(n, 0.75, 50e-12, duty=0.49)) + fd)))
    res["comb"] = comb
    # is it linear? the tone rides on the far station's carrier
    res["gate_tempco_fs_per_c"] = 25
    res["gate_tempco_note"] = "tPLH TC in the sheet's table 5; docs/TIME_TRANSFER_OPTIONS.md 9.1 guessed 500 fs/C"
    K.dump("tone.json", res)


if __name__ == "__main__":
    main()
