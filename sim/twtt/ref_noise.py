#!/usr/bin/env python3
"""ref_noise.py: the carrier's phase noise when the transmit synthesizer runs on REF IN, what the far receiver makes
of it, and how quietly the far module's recovered clock follows (docs/TIME_TRANSFER.md section 5).

    ~/.local/micromamba/envs/em/bin/python sim/twtt/ref_noise.py

Station A puts its reference into REF IN, and its transmit synthesizer (MAX2871, the filter as built) multiplies it to
the carrier. Station B's carrier loop (the FPGA's, 3.1 kHz, sim/lock/carrier_loop.py) locks B's VCXO to that carrier.
B's FPGA, and any 10 MHz or 1 pps it makes, run on that VCXO.

The references compared, each into the transmit synthesizer:
  TCXO 25 MHz            as built, the transmit reference at rest (no REF IN)
  GPSDO sine +7 dBm      a 10 MHz sine into REF IN, 50 ohm, threshold at 0 V: the comparator squares it
  GPSDO sine +13 dBm     the same, 6 dB more
  10 MHz CMOS square     3.3 V logic from 50 ohm (a Leo Bodnar LBE-1420 or a module's REF OUT)
  VCXO via the FPGA      B's recovered 25 MHz forwarded by its FPGA (no MMCM) out of an OUT jack and cabled into its
                         own REF IN: how B's transmitter can run on A's frequency with the board as it is
With a 10 MHz reference the synthesizer's phase detector runs at 10 MHz (N 580, the charge pump at its 5.12 mA
maximum, short of the 6.4 mA that would keep the loop as at 25 MHz) or, with its reference doubler, at 20 MHz
(N 290, 3.2 mA: the same loop as at 25 MHz).

The squarer's jitter is the comparator's input noise over the sine's slope at its crossing. The TLV3801's sheet
gives no input noise; 0.3 mV rms is taken (est., the usual figure for GHz comparators; 0.15 and 0.6 are swept). The
front end halves the jack's voltage (two 24.9 ohm). Each oscillator's phase noise without a sheet figure is a
typical part's (est.): the GPSDO's an OCXO-disciplined one, the VCXO's a cheap 25 MHz VCXO's. The MAX2871's own:
its sheet's normalised floor (-230 dBc/Hz), 1/f (-122) and open-loop VCO.

Writes sim/twtt/out/ref_noise.json and docs/images/twtt_ref_noise.svg.
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "sim", "lock"))
import chain  # noqa: E402
import carrier_loop as CL  # noqa: E402

OUT = os.path.join(HERE, "out")
FC = 5.8e9
F = np.logspace(0, 7.3, 1400)                         # 1 Hz to 20 MHz
C1, C2, C3, R2, R3 = 390e-12, 6.8e-9, 160e-12, 820.0, 2000.0
KVCO = 60e6


def interp_db(points):
    """L(f) in dBc/Hz from (offset, dBc/Hz) points, straight lines on log f, flat beyond the ends"""
    fx, lx = zip(*points)
    return np.interp(np.log10(F), np.log10(fx), lx)


def lin(db):
    return 10 ** (db / 10)


def db(x):
    return 10 * np.log10(np.maximum(x, 1e-300))


# typical parts' phase noise (est.), dBc/Hz at their own frequency
GPSDO_10M = [(1, -95), (10, -125), (100, -145), (1e3, -155), (1e4, -160), (2e7, -160)]
TCXO_25M = [(1, -50), (10, -80), (100, -110), (1e3, -130), (1e4, -145), (1e5, -150), (2e7, -152)]  # its sheet from 100 Hz
VCXO_25M = [(1, -40), (10, -70), (100, -100), (1e3, -125), (1e4, -140), (1e5, -145), (2e7, -150)]
SQUARE_10M = [(1, -90), (10, -110), (100, -125), (1e3, -135), (1e4, -140), (2e7, -145)]  # a GPS-locked synthesiser
VCO_58 = [(1e4, -69), (1e5, -99), (1e6, -128), (5e6, -144), (2e7, -150)]                   # MAX2871 open loop


def pll(fpfd, n, icp):
    """The MAX2871 with the filter as built: closed loop for the reference (times N) and for the VCO."""
    s = 2j * np.pi * F
    z = 1 / (s * C1 + 1 / (R2 + 1 / (s * C2)) + 1 / (R3 + 1 / (s * C3)))
    G = icp / (2 * np.pi) * z / (1 + s * R3 * C3) * KVCO * 2 * np.pi / (s * n)
    H = G / (1 + G)
    lo, hi = 1e3, 1e7
    for _ in range(80):
        mid = math.sqrt(lo * hi)
        g = icp / (2 * np.pi) * (1 / (2j * np.pi * mid * C1 + 1 / (R2 + 1 / (2j * np.pi * mid * C2)) + 1 / (R3 + 1 / (2j * np.pi * mid * C3)))) / (1 + 2j * np.pi * mid * R3 * C3) * KVCO * 2 * np.pi / (2j * np.pi * mid * n)
        lo, hi = (mid, hi) if abs(g) > 1 else (lo, mid)
    return H, lo, 180 + math.degrees(np.angle(g))


def synth_out(ref_db, f_ref, fpfd, icp):
    """A synthesizer's output L(f) at FC: the reference (and its squarer) times N, the in-band floor and 1/f, the VCO"""
    n = FC / fpfd
    H, bw, pm = pll(fpfd, n, icp)
    inband = lin(-230 + 10 * math.log10(fpfd) + 20 * math.log10(n)) + \
        lin(-122 + 20 * math.log10(FC / 1e9) + 10 * np.log10(1e4 / F))
    ref = lin(ref_db) * (FC / f_ref) ** 2
    out = np.abs(H) ** 2 * (ref + inband) + np.abs(1 - H) ** 2 * lin(interp_db(VCO_58))
    return out, dict(n=n, icp_ma=icp * 1e3, bw_khz=bw / 1e3, pm_deg=pm)


def squarer_db(f_ref, vpk_jack, vn=0.3e-3, src_floor_db=-160.0, src_bw=50e6):
    """A squarer's white jitter as L(f) at f_ref: the comparator's noise over the slope (the jack's voltage halved),
    and the source's own floor out to src_bw. Returns (flat dBc/Hz, rms jitter in ps)"""
    slope = 2 * np.pi * f_ref * vpk_jack / 2
    sj = vn / slope
    sj_src = math.sqrt(2 * lin(src_floor_db) * src_bw) / (2 * np.pi * f_ref)
    sj = math.hypot(sj, sj_src)
    # white jitter sampled at f_ref: L = (2 pi f_ref)^2 sj^2 / f_ref (one-sided S_phi / 2 ... see the note in main)
    return db((2 * np.pi * f_ref) ** 2 * sj ** 2 / f_ref), sj * 1e12


def edge_squarer_db(f_ref, edge_ns, swing_v, vn=0.3e-3, extra_ps=0.0):
    """the same for a logic edge: slope = swing (halved at the comparator) over 0.8 of its 10-90 % time"""
    slope = swing_v / 2 * 0.8 / (edge_ns * 1e-9)
    sj = math.hypot(vn / slope, extra_ps * 1e-12)
    return db((2 * np.pi * f_ref) ** 2 * sj ** 2 / f_ref), sj * 1e12


def integ(l_lin, fmin, fmax):
    k = (F >= fmin) & (F <= fmax)
    return float(np.trapezoid(2 * l_lin[k], F[k]))       # rad^2, both sidebands


def main():
    res = {"cases": {}}
    Lc, _ = CL.response(F)                     # the carrier loop's open loop (B)
    Hc = Lc / (1 + Lc)
    Ec = 1 / (1 + Lc)
    # B's LO when free: its VCXO through its receive synthesizer at 25 MHz, the synthesizer's own noise
    b_lo, _ = synth_out(interp_db(VCXO_25M), 25e6, 25e6, 2.5569e-3)
    cases = {}
    sq7, j7 = squarer_db(10e6, math.sqrt(2 * 50 * 10 ** (0.7 - 3)))
    sq13, j13 = squarer_db(10e6, math.sqrt(2 * 50 * 10 ** (1.3 - 3)))
    sqc, jc = edge_squarer_db(10e6, 1.5, 3.3 * 50 / (50 + 50))          # 3.3 V logic from 50 ohm: 1.65 V at the jack
    sqv, jv = edge_squarer_db(25e6, 1.0, 4.8, extra_ps=3.0)              # an OUT jack: 4.8 V, ~1 ns, FPGA's 3 ps
    gps = interp_db(GPSDO_10M)
    vcxo, tcxo, sqw = interp_db(VCXO_25M), interp_db(TCXO_25M), interp_db(SQUARE_10M)
    # (name, the source's own noise, its squarer's, f_ref, the detector's frequency, Icp, the squarer's jitter)
    defs = [
        ("TCXO 25 MHz (as built, no REF IN)", tcxo, None, 25e6, 25e6, 2.5569e-3, 0.0),
        ("GPSDO sine +7 dBm, 10 MHz detector", gps, sq7, 10e6, 10e6, 5.12e-3, j7),
        ("GPSDO sine +7 dBm, doubled to 20 MHz", gps, sq7, 10e6, 20e6, 3.2e-3, j7),
        ("GPSDO sine +13 dBm, doubled to 20 MHz", gps, sq13, 10e6, 20e6, 3.2e-3, j13),
        ("10 MHz CMOS square, doubled", sqw, sqc, 10e6, 20e6, 3.2e-3, jc),
        ("B's VCXO via its FPGA and REF IN", vcxo, sqv, 25e6, 25e6, 2.5569e-3, jv),
    ]
    for name, src, sq, f_ref, fpfd, icp, sj in defs:
        ref_db = src if sq is None else db(lin(src) + lin(sq))
        a_out, info = synth_out(ref_db, f_ref, fpfd, icp)
        # B's demodulator: what B's loop does not follow of (A's carrier less B's free LO)
        resid = np.abs(Ec) ** 2 * (a_out + b_lo)
        # B's recovered clock against A's reference, in time: what A's synthesizer and squarer added to the
        # reference (its carrier less N times the source) through B's loop, and B's own LO noise outside the loop
        H = pll(fpfd, FC / fpfd, icp)[0]
        a_added = np.maximum(a_out - np.abs(H) ** 2 * lin(src) * (FC / f_ref) ** 2, 0)
        x_rel = (np.abs(Hc) ** 2 * a_added + np.abs(Ec) ** 2 * b_lo) / (2 * np.pi * FC) ** 2   # s^2/Hz (as L)
        cases[name] = dict(
            synth=info, squarer_ps=sj,
            carrier_deg_100hz_20mhz=math.degrees(math.sqrt(integ(a_out, 100, 2e7))),
            b_demod_deg=math.degrees(math.sqrt(integ(resid, 1, 2e7))),
            b_clock_ps_1hz_3khz=math.sqrt(integ(x_rel, 1, 3e3)) * 1e12,
            b_clock_ps_1hz_20mhz=math.sqrt(integ(x_rel, 1, 2e7)) * 1e12,
            curve_a=db(a_out).tolist(), curve_resid=db(resid).tolist())
    res["cases"] = cases
    res["f"] = F.tolist()
    # the squarer against the comparator's unknown noise, +7 dBm, doubled
    sweep = []
    for vn in (0.15e-3, 0.3e-3, 0.6e-3):
        sq, sj = squarer_db(10e6, math.sqrt(2 * 50 * 10 ** (0.7 - 3)), vn=vn)
        a_out, _ = synth_out(db(lin(gps) + lin(sq)), 10e6, 20e6, 3.2e-3)
        sweep.append(dict(vn_mv=vn * 1e3, jitter_ps=sj,
                          b_demod_deg=math.degrees(math.sqrt(integ(np.abs(Ec) ** 2 * (a_out + b_lo), 1, 2e7)))))
    res["squarer_sweep"] = sweep
    # the transmit synthesizer's charge pump (software, 0.32 to 5.12 mA) against a +7 dBm sine, doubled: a narrower
    # loop passes less of the squarer's jitter and more of the VCO's own noise
    cp = []
    for code in range(16):
        icp = 0.32e-3 * (code + 1)
        a_out, info = synth_out(db(lin(gps) + lin(sq7)), 10e6, 20e6, icp)
        cp.append(dict(icp_ma=icp * 1e3, bw_khz=info["bw_khz"], pm_deg=info["pm_deg"],
                       carrier_deg=math.degrees(math.sqrt(integ(a_out, 100, 2e7))),
                       b_demod_deg=math.degrees(math.sqrt(integ(np.abs(Ec) ** 2 * (a_out + b_lo), 1, 2e7)))))
        print("  +7 dBm sine, doubled, Icp %.2f mA: loop %5.1f kHz PM %4.1f | carrier %.2f deg, B's demodulator %.2f deg"
              % (cp[-1]["icp_ma"], cp[-1]["bw_khz"], cp[-1]["pm_deg"], cp[-1]["carrier_deg"], cp[-1]["b_demod_deg"]))
    res["icp_sweep_7dbm"] = cp
    # the transmit loop's attenuation of the detector's spur: at 10 and 20 MHz against 25 MHz
    def filt(fs):
        s = 2j * np.pi * fs
        z = 1 / (s * C1 + 1 / (R2 + 1 / (s * C2)) + 1 / (R3 + 1 / (s * C3)))
        return 20 * math.log10(abs(z / (1 + s * R3 * C3)))
    res["pfd_spur_vs_25mhz_db"] = {"10 MHz": filt(10e6) - filt(25e6), "20 MHz": filt(20e6) - filt(25e6)}
    json.dump(res, open(os.path.join(OUT, "ref_noise.json"), "w"))
    print("ref_noise: A's transmit synthesizer on each reference; B's carrier loop 3.1 kHz")
    for name, c in cases.items():
        s = c["synth"]
        print("  %-38s N %5.0f Icp %.2f mA loop %5.1f kHz PM %4.1f | squarer %5.1f ps | carrier %5.2f deg rms "
              "(100 Hz-20 MHz) | B's demodulator %5.2f deg | B's clock vs A's ref %.3f ps (1 Hz-3 kHz), %.2f ps "
              "(to 20 MHz)" % (name, s["n"], s["icp_ma"], s["bw_khz"], s["pm_deg"], c["squarer_ps"],
                               c["carrier_deg_100hz_20mhz"], c["b_demod_deg"], c["b_clock_ps_1hz_3khz"],
                               c["b_clock_ps_1hz_20mhz"]))
    for s in sweep:
        print("  the comparator's noise %.2f mV: squarer %.1f ps, B's demodulator %.2f deg" % (s["vn_mv"], s["jitter_ps"],
                                                                                              s["b_demod_deg"]))
    print("  the detector's spur through the transmit loop's filter, against 25 MHz: 10 MHz %+.1f dB, 20 MHz %+.1f dB"
          % (res["pfd_spur_vs_25mhz_db"]["10 MHz"], res["pfd_spur_vs_25mhz_db"]["20 MHz"]))
    figure(res, Ec)


def figure(res, Ec):
    RF = chain.RF
    plt = RF._plt()
    fig, axs = plt.subplots(1, 2, figsize=(13.5, 4.8))
    cols = [RF.INK2, RF.ORANGE, RF.BLUE, RF.AQUA, RF.SEQ[5], "#a05195"]
    for ax, key, title, sub in ((axs[0], "curve_a", "A's carrier, 5.8 GHz", "the transmit synthesizer on each reference"),
                                (axs[1], "curve_resid", "What B's demodulator sees",
                                 "A's carrier and B's LO, less what B's 3.1 kHz carrier loop follows")):
        for (name, c), col in zip(res["cases"].items(), cols):
            if "10 MHz detector" in name:
                continue
            ax.semilogx(F, c[key], color=col, lw=1.5, label="%s: %.1f deg" % (name, c["carrier_deg_100hz_20mhz"] if key == "curve_a" else c["b_demod_deg"]))
        ax.set_xlim(10, 2e7)
        ax.set_ylim(-160, -50)
        ax.set_xlabel("offset (Hz)")
        ax.set_ylabel("dBc/Hz")
        ax.set_title(title)
        RF._subtitle(ax, sub)
        ax.legend(loc="lower left", fontsize=8.2)
    RF._source(fig, "sim/twtt/ref_noise.py: the MAX2871's loop as built; its sheet's floor, 1/f and VCO; the TLV3801 "
               "squarer at 0.3 mV rms input noise (est.); typical oscillators (est.).")
    fig.tight_layout()
    RF._save(fig, "twtt_ref_noise")


if __name__ == "__main__":
    main()
