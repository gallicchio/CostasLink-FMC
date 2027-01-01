#!/usr/bin/env python3
"""monitor.py: the transmit monitor of rev C: what its mixer gives, what its converter's noise is worth in time, and what the data,
the idle's offset and the oscillator's level do to it.

    ~/.local/micromamba/envs/em/bin/python sim/twtt/revc/monitor.py

From the data sheets: LTC5510 (5510fa.pdf): conversion gain about +0.8 dB at 5.3 GHz in, matched, balanced (page 26, read off the curve);
flat for an LO of -12 to +6 dBm at 1.8 GHz (page 7), specified for -6 to +6 dBm up to 5 GHz (page 2); output resistance 245 ohm (table 4);
LO pin about 40 + j7 ohm at 5.3 GHz (table 2). ADS1115 (table 6-1): 7.81 uV rms at +-0.256 V, 860 readings a second.
The converter is taken as running without a pause, 860 readings a second, the first of each dwell dropped. The bring-up program does not read it so: clfmc.py starts eight single conversions for each
direction, at least 1 ms + 8 x 1.2 ms, so four directions take 42.4 ms of waiting alone and the bus and the PC come on top (Astra's H11, 2026-12-31). That is a test, not a tracker: one that needs the
rate below has to let the converter run and note when each reading was taken.
The circuit: gen/blocks3.py monitor(): 24.9 ohm to the supply at each output, 1 kohm and 100 nF, 499 ohm from the ANT jack.
"""
import numpy as np

import common as K
import tone as T

FS_ADC, V_N = 860.0, 7.81e-6
DWELL = 10e-3
CORNER_STEPS = np.hypot(3, 2)                           # idle at one step, the 5 x 5 grid's corner two further on I and two on Q
SYMBOL = 500e-9                                         # a message every 500 ns, 300 ns of it away from the idle (sim/lock)
ON = 0.6


def output_mv(pin_dbm, gain_db):
    """the DC between the mixer's legs, mV, for the two phases in line"""
    p = 1e-3 * 10 ** ((pin_dbm + gain_db) / 10)         # what a matched 200 ohm load would get at an ordinary IF
    i = np.sqrt(2 * p / 200) * (245 + 200) / 245        # the peak current behind 245 ohm
    rl = 1 / (1 / 245 + 1 / (2 * 24.9))
    return i * rl * 1e3


def noise_ps(a_mv, share, f, seconds=1.0):
    n = int(DWELL * FS_ADC) - 1                         # readings that fall whole into a dwell, one dropped
    per_dir = n * seconds / (4 * DWELL)
    sig = V_N / np.sqrt(per_dir) / np.sqrt(2)           # (+I less -I) / 2
    return sig / (a_mv * 1e-3 * share) / (2 * np.pi * f) * 1e12, per_dir


def data_ps(share, f, grid, seconds=1.0):
    """Random data: the mixer limits, so it gives the direction of each point, not its size. What is left of their mean, against the pilots."""
    pts = np.array([1 + i + 1j * j for i in range(-grid, grid + 1) for j in range(-grid, grid + 1) if (i, j) != (0, 0)])
    u = np.where(abs(pts) > 0, pts / np.maximum(abs(pts), 1e-9), 0)
    x = ON * u + (1 - ON) * 1.0                          # one message: the point for 300 ns, the idle for 200
    s = np.sqrt((np.var(x.real) + np.var(x.imag)) / 2)
    n = seconds / 4 / SYMBOL * (1 - share)
    return s * (1 - share) / np.sqrt(n) / np.sqrt(2) / share / (2 * np.pi * f) * 1e12


def main():
    res = dict(signal={}, noise=[], data=[], lo={}, geometry={})
    print("THE SIGNAL between the mixer's legs")
    for n in T.N:
        f = n * T.F0
        pin = float(T.dbm(T.harmonic_vpk(n, 0.75, 50e-12))) - 0.034 * 18
        row = {"%+.1f dB of gain" % g: float(output_mv(pin, g)) for g in (0.8, -2.0)}
        row["duty 49 %, -2 dB"] = float(output_mv(float(T.dbm(T.harmonic_vpk(n, 0.75, 50e-12, duty=0.49))) - 0.6, -2.0))
        row["slowest edges, 400 mV, -2 dB"] = float(output_mv(float(T.dbm(T.harmonic_vpk(n, 0.4, 80e-12))) - 0.6, -2.0))
        res["signal"]["%.2f GHz" % (f / 1e9)] = dict(input_dbm=pin, mv=row)
        print("  %.2f GHz: %.1f dBm in; " % (f / 1e9, pin) + ", ".join("%s: %.1f mV" % kv for kv in row.items()))
    print("THE CONVERTER'S NOISE in one second (four directions, 10 ms each)")
    for a in (8.0, 2.0):
        for share in (1.0, 0.1, 0.01):
            for f in (K.F525,):
                ps, nr = noise_ps(a, share, f)
                res["noise"].append(dict(mv=a, share=share, ps_1s=ps, readings_per_direction=nr))
                print("  %.0f mV, pilots %3.0f %%: %.4f ps (%.0f readings a direction)" % (a, 100 * share, ps, nr))
    one = dict(readings_per_direction=8, round_ms_at_least=4 * (1 + 8 * 1.2))
    one["ps_per_round_8mV_pilots_only"] = float(V_N / np.sqrt(8) / np.sqrt(2) / 8e-3 / (2 * np.pi * K.F525) * 1e12)
    res["bringup_program"] = one
    print("  the bring-up program's own reading, 8 single conversions a direction: %.1f ms a round or more, %.4f ps in one round at 8 mV" % (one["round_ms_at_least"], one["ps_per_round_8mV_pilots_only"]))
    print("RANDOM DATA, not balanced, in one second")
    for grid, nm in ((1, "3 x 3"), (2, "5 x 5")):
        for share in (0.1, 0.01):
            v = data_ps(share, K.F525, grid)
            res["data"].append(dict(grid=nm, share=share, ps_1s=v))
            print("  %s grid, pilots %.0f %%: %.3f ps" % (nm, 100 * share, v))
    print("THE MIXER'S OSCILLATOR: 499 ohm from the ANT jack")
    z = 39.8 + 8.0j
    tap = 20 * np.log10(abs(z / (499 + z)))
    for nm, steps in (("the 5 x 5 corner", CORNER_STEPS), ("a pilot, trims at zero (2 steps)", 2.0), ("the pilot at -I with the idle's offset on (1 step)", 1.0), ("the idle (1 step)", 1.0)):
        jack = 20.0 + 20 * np.log10(steps / CORNER_STEPS)
        res["lo"][nm] = dict(tx_out_dbm=jack, lo_dbm=jack - 0.9 - 0.3 + tap)
        print("  %-52s TX OUT %+.1f dBm, less 1.2 dB of switch and cable, less %.1f: LO %+.1f dBm (the sheet asks -6 to +6)" % (nm, jack, -tap, jack - 1.2 + tap))
    # the mixer limits: its output follows the pilot's direction. With the idle's offset left on, +-Q pilots point at +-63 degrees, not 90
    th = np.linspace(-np.pi, np.pi, 3601)
    for nm, off in (("offset off (trims at zero)", 0.0), ("offset on (the idle at +1 step)", 1.0)):
        pil = np.array([off + 2, off - 2, off + 2j, off - 2j])
        v = [np.cos(np.angle(p) + th) for p in pil]
        est = np.arctan2(-(v[2] - v[3]) / 2, (v[0] - v[1]) / 2)
        e = np.angle(np.exp(1j * (est - th)))
        slope = np.gradient(np.unwrap(est), th)
        r = dict(worst_deg=float(np.degrees(np.max(abs(e)))), worst_ps=float(np.max(abs(e)) / (2 * np.pi * K.F525) * 1e12), slope_least=float(slope[2:-2].min()), slope_most=float(slope[2:-2].max()))
        res["geometry"][nm] = r
        print("  %-34s the reading is off by up to %.1f deg (%.2f ps), and a change reads %.2f to %.2f of itself" % (nm, r["worst_deg"], r["worst_ps"], r["slope_least"], r["slope_most"]))
    dens = V_N * np.sqrt(2 / FS_ADC)
    e_mix = np.sqrt(4 * 1.38e-23 * 290 * 41.4) * 10 ** (13 / 20) * 1.0
    res["flicker"] = dict(adc_uv_rthz=dens * 1e6, mixer_white_nv_rthz=e_mix * 1e9, corner_that_equals_adc_at_25hz_khz=25 * (dens / e_mix) ** 2 / 1e3)
    print("  the converter's noise is %.2f uV/rtHz; the mixer's white noise about %.0f nV/rtHz (NF 13 dB): its 1/f corner, in no sheet, would have to be %.0f kHz to double the noise at the 25 Hz of the pilots' round"
          % (dens * 1e6, e_mix * 1e9, res["flicker"]["corner_that_equals_adc_at_25hz_khz"]))
    K.dump("monitor.json", res)


if __name__ == "__main__":
    main()
