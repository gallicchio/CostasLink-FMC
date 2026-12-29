#!/usr/bin/env python3
"""station_clock.py: the jitter of rev C's station clock (Si549 at 250 MHz) at the FPGA, at the CLK OUT jack and at the
synthesizers' reference, and what it becomes on the carriers at 5.25 and 5.75 GHz.

    ~/.local/micromamba/envs/em/bin/python sim/twtt/revc/station_clock.py

From the data sheets (datasheets/revC):
  Si549, table 2.4, 200 MHz LVDS, 100 Hz to 20 MHz, typical; to 250 MHz by 20 log(250/200) = +1.94 dB, that is the same time
    error. Table 2.3: 95 fs typical, 150 at most, 12 kHz to 20 MHz, "I2C lines not active". Below 100 Hz the sheet is silent:
    -30 dB a decade is taken (GUESS; -20 and -40 are printed too)
  LMK1D1204, phase noise at 156.25 MHz (table, typical): its own source is in it, so it is an upper bound of what the buffer
    adds. Table: 50 fs typical, 60 at most
  MC100EP52, table 11: random clock jitter 0.2 ps rms typical, 1 at most, no band given: taken as white over the output's
    Nyquist band
  LMK00105: 30 fs typical (table); 67.7 fs in its own 125 MHz example (figure 12), which is used
  SN74LVC2G157, two in a row before the transmit synthesizer: its sheet has no jitter. 0.3 ps rms each, white (GUESS)
  MAX2871: -230 dBc/Hz normalised floor, -122 normalised 1/f, its open-loop VCO (sim/twtt/ref_noise.py, the filter as built)
White edge noise is sampled again by every divider: the synthesizer's R = 5 looks at 25 million edges a second, so the same
rms lies in 12.5 MHz there, not in 62.5.
"""
import numpy as np

import common as K

SI_200 = [(100, -104), (1e3, -126), (1e4, -135), (1e5, -140), (1e6, -147), (1e7, -161), (2e7, -161)]
SI_156 = [(100, -107), (1e3, -130), (1e4, -137), (1e5, -143), (1e6, -149), (1e7, -160), (2e7, -161)]
SI_644 = [(100, -92), (1e3, -117), (1e4, -126), (1e5, -131), (1e6, -138), (1e7, -153), (2e7, -155)]
LMK1D = [(1e3, -143), (1e4, -152), (1e5, -157), (1e6, -160), (1e7, -164)]
EP52_TYP, EP52_MAX = 0.2e-12, 1.0e-12
LMK00105 = 67.7e-15                                    # 12 kHz to 20 MHz, at 125 MHz
MUX = 0.3e-12                                          # GUESS, each gate
F = np.logspace(0, np.log10(125e6), 6000)


def white(sigma, fs):
    """sigma rms spread evenly over 0..fs/2"""
    return np.where(F <= fs / 2, sigma ** 2 / (fs / 2), 0.0)


def si549(below=-30.0, extra_db=0.0):
    return K.sx(K.points(F, SI_200, below) + 20 * np.log10(250 / 200) + extra_db, 250e6)


def lmk1d():
    # below 1 kHz: 10 dB a decade, flicker of phase (GUESS)
    return K.sx(K.points(F, LMK1D, -10.0), 156.25e6)


def synth(fc, ref_sx):
    """A MAX2871 on the 125 MHz: (S_x of its output, S_x of what it adds itself)."""
    import ref_noise as RN
    keep, RN.FC, RN.F = (RN.FC, RN.F), fc, F
    h, bw, pm = RN.pll(25e6, fc / 25e6, 2.5569e-3)
    n = fc / 25e6
    inband = RN.lin(-230 + 10 * np.log10(25e6) + 20 * np.log10(n)) + RN.lin(-122 + 20 * np.log10(fc / 1e9) + 10 * np.log10(1e4 / F))
    own = np.abs(h) ** 2 * inband + np.abs(1 - h) ** 2 * RN.lin(RN.interp_db(RN.VCO_58))
    RN.FC, RN.F = keep
    own = 2 * own / (2 * np.pi * fc) ** 2
    return np.abs(h) ** 2 * ref_sx + own, own, dict(bw_khz=bw / 1e3, pm_deg=pm)


def main():
    si = si549()
    res = dict(f0_hz=250e6)
    # does the table give the sheet's own jitter?
    chk = {n: K.rms(F, K.sx(K.points(F, p), f0), 12e3, 20e6) * 1e15 for n, p, f0 in
           (("156.25 MHz", SI_156, 156.25e6), ("200 MHz", SI_200, 200e6), ("644.53 MHz", SI_644, 644.53125e6))}
    res["si549_table_integrated_fs"] = chk
    print("Si549's table integrated, 12 kHz to 20 MHz:", {k: round(v) for k, v in chk.items()}, "fs; the sheet says 95 typical, 150 at most")
    for ep, tag in ((EP52_TYP, "typical"), (EP52_MAX, "worst")):
        s_si = si if tag == "typical" else si * (150 / (K.rms(F, si, 12e3, 20e6) * 1e15)) ** 2
        s_lmk = lmk1d() * (1 if tag == "typical" else (60 / 50.0) ** 2)
        s_buf = white(LMK00105 / np.sqrt((20e6 - 12e3) / 62.5e6), 125e6)
        gbt = s_si + s_lmk
        ref = gbt + white(ep, 125e6) + s_buf                        # after the divide-by-2 and its buffer
        jack = ref                                                  # the CLK flip-flop and its buffer: the same two chips
        # at the phase detector: the white parts folded into 12.5 MHz (Si549 and LMK1D floors above it too)
        gates = (2, 1)                                              # transmit: U1602 and U1603; receive: U1607
        fold = K.rms(F, s_si + s_lmk, 12.5e6, 125e6)
        pfd = [np.where(F <= 12.5e6, s_si + s_lmk, 0) + white(np.sqrt(ep ** 2 + LMK00105 ** 2 * 62.5 / 20 + g * MUX ** 2 + fold ** 2), 25e6) for g in gates]
        r = {}
        for name, s in (("GBTCLK0", gbt), ("CLK OUT at 125 MHz", jack), ("synthesizers' 125 MHz", ref)):
            r[name] = {b: K.rms(F, s, lo, hi) * 1e15 for b, lo, hi in
                       (("1 Hz - 3 kHz", 1, 3e3), ("20 Hz - 3 kHz", 20, 3e3), ("3 kHz - 80 kHz", 3e3, 80e3), ("12 kHz - 20 MHz", 12e3, 20e6),
                        ("20 Hz - 62.5 MHz", 20, 62.5e6))}
        r["parts, 12 kHz - 20 MHz"] = {n: K.rms(F, np.maximum(s, 1e-60), 12e3, 20e6) * 1e15 for n, s in
                                       (("Si549", s_si), ("LMK1D1204", s_lmk), ("MC100EP52", white(ep, 125e6)), ("LMK00105", s_buf))}
        car = {}
        for fc, m in ((K.F525, 42), (K.F575, 46)):
            out, own, info = synth(fc, pfd[0])
            deg = lambda s, a, b: float(np.degrees(K.rms(F, np.maximum(s, 1e-60), a, b) * 2 * np.pi * fc))
            car["%.2f GHz" % (fc / 1e9)] = dict(
                factor_from_125=m, loop=info, reference_alone_deg_100hz_20mhz=deg(out - own, 100, 20e6), synthesizer_alone_deg_100hz_20mhz=deg(own, 100, 20e6),
                carrier_deg_100hz_20mhz=deg(out, 100, 20e6), carrier_deg_20hz_80khz=deg(out, 20, 80e3), carrier_ps_20hz_80khz=K.rms(F, out, 20, 80e3) * 1e12)
        r["carrier"] = car
        res[tag] = r
        print("\n%s" % tag.upper())
        for k, v in r.items():
            if k != "carrier":
                print("  %-26s" % k, ", ".join("%s %.0f fs" % kv for kv in v.items()))
        for k, v in car.items():
            print("  %s (x%d): the reference brings %.2f deg, the synthesizer itself %.2f; together %.2f deg rms, 100 Hz to 20 MHz; 20 Hz to 80 kHz %.2f deg, %.2f ps"
                  % (k, v["factor_from_125"], v["reference_alone_deg_100hz_20mhz"], v["synthesizer_alone_deg_100hz_20mhz"], v["carrier_deg_100hz_20mhz"], v["carrier_deg_20hz_80khz"], v["carrier_ps_20hz_80khz"]))
    # free running, two stations: what is left of their difference after steering with a loop that follows phase and frequency
    # (type II, both poles at fb: what is left is |s / (s + wb)|^2)
    st = []
    for slope in (-20.0, -30.0, -40.0):
        s = 2 * (si549(slope) + lmk1d())
        for fb in (1.0, 5.0, 20.0, 100.0, 300.0, 1000.0, 3000.0):
            f = np.logspace(-3, 7.3, 8000)
            sf = 2 * K.sx(K.points(f, SI_200, slope), 200e6)
            hp = 1 / (1 + (fb / f) ** 2) ** 2
            st.append(dict(slope_db_decade=slope, loop_hz=fb, left_ps=float(np.sqrt(np.trapezoid(sf * hp, f))) * 1e12))
    res["steered_pair"] = st
    print("\nTWO STATION CLOCKS, the difference left by a type-II steering loop (ps rms, 1 mHz to 20 MHz)")
    for slope in (-20.0, -30.0, -40.0):
        print("  below 100 Hz %d dB a decade: " % slope + ", ".join("%g Hz %.2f" % (r["loop_hz"], r["left_ps"]) for r in st if r["slope_db_decade"] == slope))
    # what no averaging of the exchange removes quickly: the synthesizers' own flicker (four of them, halved: one's worth)
    _, own, _ = synth(K.F525, si)
    f = np.logspace(-4, 7.3, 12000)
    flick = 2 * K.lin(-122 + 20 * np.log10(5.25) + 10 * np.log10(1e4 / f)) + 2 * K.lin(-230 + 10 * np.log10(25e6) + 20 * np.log10(210))
    flick = flick / (1 + (f / 80e3) ** 2) / (2 * np.pi * K.F525) ** 2
    taus = np.logspace(-3, 3, 25)
    res["carrier_floor"] = dict(tau_s=taus, tdev_ps=[K.tdev(np.logspace(np.log10(1e-3 / t), np.log10(3e3 / t), 60000), np.interp(np.logspace(np.log10(1e-3 / t), np.log10(3e3 / t), 60000), f, flick), t) * 1e12 for t in taus])
    print("  the synthesizers' flicker in the two-way result, as a time deviation: %.3f ps at 1 ms, %.3f at 1 s, %.3f at 1000 s"
          % tuple(np.interp(np.log([1e-3, 1, 1e3]), np.log(taus), res["carrier_floor"]["tdev_ps"])))
    step = 0.0001164e-6
    res["steering_step"] = dict(ppb=step * 1e9, ps_per_ms=step * 1e-3 * 1e12)
    print("  the Si549's smallest step, 0.0001164 ppm: %.2f ps gained or lost in 1 ms" % (step * 1e-3 * 1e12))
    k = np.unique(np.round(np.linspace(0, len(F) - 1, 500)).astype(int))
    res["curves_dbc_at_250MHz"] = dict(f=F[k], **{n: K.dB(s[k] * (2 * np.pi * 250e6) ** 2 / 2) for n, s in
                                                  (("Si549", si), ("GBTCLK0", si + lmk1d()), ("LMK1D1204", lmk1d()),
                                                   ("CLK OUT", np.maximum(si + lmk1d() + white(EP52_TYP, 125e6) + white(LMK00105 / np.sqrt((20e6 - 12e3) / 62.5e6), 125e6), 1e-60)))})
    K.dump("station_clock.json", res)


if __name__ == "__main__":
    main()
