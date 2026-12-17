#!/usr/bin/env python3
"""Independent arithmetic for A6, A7, B1 and B2. Writes only beside this script."""
import cmath
import itertools
import json
import math
import os
import numpy as np
from scipy import signal, special

OUT = {}


def pll():
    # MAX2871 pin 22 / charge-pump description: Icp = 1.63/RSET*(1+code).
    rset = 5100.0
    code = 7
    icp = 1.63 / rset * (code + 1)
    n = 232
    f_pfd = 25e6
    nom = dict(C1=390e-12, C2=6.8e-9, C3=160e-12, R2=820.0, R3=2000.0)
    tol = dict(C1=.01, C2=.05, C3=.05, R2=.01, R3=.01, RSET=.01)

    def filt(f, p):
        s = 2j * math.pi * f
        # Three shunt branches at CP_OUT, then the R3/C3 voltage divider to TUNE.
        y = s*p["C1"] + 1/(p["R2"] + 1/(s*p["C2"])) + 1/(p["R3"] + 1/(s*p["C3"]))
        return (1/y) / (1 + s*p["R3"]*p["C3"])

    def open_loop(f, p, kv, ip):
        s = 2j * math.pi * f
        return ip/(2*math.pi) * filt(f, p) * (2*math.pi*kv)/(s*n)

    def metrics(p, kv, ip):
        lo, hi = 1e2, 3e7
        for _ in range(90):
            mid = math.sqrt(lo*hi)
            if abs(open_loop(mid, p, kv, ip)) > 1:
                lo = mid
            else:
                hi = mid
        fc = lo
        pm = 180 + math.degrees(cmath.phase(open_loop(fc, p, kv, ip)))
        peak = 0.0
        for f in np.logspace(2, 7, 1200):
            g = open_loop(f, p, kv, ip)
            peak = max(peak, abs(g/(1+g)))
        return fc, pm, 20*math.log10(peak)

    rows = []
    keys = list(nom)
    for kv in (40e6, 60e6, 80e6, 100e6, 130e6):
        for signs in itertools.product((-1, 1), repeat=6):
            p = {k: nom[k]*(1+s*tol[k]) for k, s in zip(keys, signs[:5])}
            rs = rset*(1+signs[5]*tol["RSET"])
            ip = 1.63/rs*(code+1)
            fc, pm, pk = metrics(p, kv, ip)
            rows.append(dict(kv=kv, signs=signs, fc=fc, pm=pm, peak=pk))
    summary = {}
    for kv in sorted({r["kv"] for r in rows}):
        rr = [r for r in rows if r["kv"] == kv]
        summary[str(round(kv/1e6))] = dict(fc_khz=[min(r["fc"] for r in rr)/1e3, max(r["fc"] for r in rr)/1e3],
                                            pm_deg=[min(r["pm"] for r in rr), max(r["pm"] for r in rr)],
                                            peak_db=max(r["peak"] for r in rr))
    # Linear frequency-step settling for the slowest 40 MHz/V corner (1% error band).
    slow = min((r for r in rows if r["kv"] == 40e6), key=lambda r: r["fc"])
    signs = slow["signs"]
    p = {k: nom[k]*(1+s*tol[k]) for k, s in zip(keys, signs[:5])}
    ip = 1.63/(rset*(1+signs[5]*tol["RSET"]))*(code+1)
    s = np.poly1d([1.0, 0.0])
    D = (s*p["C1"]*np.poly1d([p["R3"]*p["C3"], 1])*np.poly1d([p["R2"]*p["C2"], 1])
         + s*p["C2"]*np.poly1d([p["R3"]*p["C3"], 1])
         + s*p["C3"]*np.poly1d([p["R2"]*p["C2"], 1]))
    K = ip*40e6/n
    num = K*np.poly1d([p["R2"]*p["C2"], 1])
    den = s*D + num
    sys = signal.TransferFunction(num, den)
    t, y = signal.step(sys, T=np.linspace(0, 300e-6, 30001))
    settle = next((tt for tt in t if np.all(np.abs(y[t >= tt]-1) <= .01)), None)
    spur0 = 20*math.log10(abs(filt(f_pfd, nom)))
    spurs = []
    for signs in itertools.product((-1, 1), repeat=5):
        pp = {k: nom[k]*(1+s*tol[k]) for k, s in zip(keys, signs)}
        spurs.append(20*math.log10(abs(filt(f_pfd, pp)))-spur0)
    result = dict(rset_ohm=rset, cp_code=code, icp_a=icp,
                  icp_1pct_a=[1.63/(rset*1.01)*8, 1.63/(rset*.99)*8],
                  pfd_hz=f_pfd, n=n, rf_hz=f_pfd*n, components=nom,
                  tolerances=tol, corners=summary,
                  pfd_transimpedance_db_ohm=spur0,
                  pfd_filter_relative_corner_db=[min(spurs), max(spurs)],
                  slowest_corner=dict(fc_hz=slow["fc"], pm_deg=slow["pm"],
                                      one_pct_frequency_step_settling_s=settle))
    print("A6", json.dumps(result, indent=1))
    return result


def power():
    base_ma = 1172.0
    pa_added_ma = 183.0 - 175.0
    eff = .88
    vbus = 5.52
    vin = 12.0
    # PENDING_LOADS still carries four legacy output drivers at 10 mA typical on 5V0_A,
    # scaled to 12.5 mA, although D+2 moved all six to 5V0_OUT.
    stale_output_5v_ma = 12.5
    stale_output_12v_ma = vbus*stale_output_5v_ma/(eff*vin)
    i_load = 4.98/(50+2+.52)
    rows = {}
    for name, internal_ma in (("datasheet_30MHz_typ", 40.0), ("25pct_scaling", 50.0), ("dc_high", .075)):
        duty = .5 if name != "dc_high" else 1.0
        per_driver = internal_ma + duty*i_load*1000
        out5_ma = 6*per_driver
        added12_ma = vbus*out5_ma/(eff*vin)
        total = base_ma + pa_added_ma + added12_ma
        rows[name] = dict(internal_ma=internal_ma, load_duty=duty, per_driver_ma=per_driver,
                          output_rail_ma=out5_ma, added_12v_ma=added12_ma,
                          total_12v_ma=total, total_12v_w=total*vin/1000,
                          total_without_legacy_double_count_ma=total-stale_output_12v_ma,
                          with_two_mast_feeds_a=(total+1000)/1000)
    print("A7", json.dumps(rows, indent=1))
    return dict(base_max_ma=base_ma, pa_voltage_corner_ma=183, output_load_a=i_load,
                legacy_output_5v_ma=stale_output_5v_ma,
                legacy_output_12v_ma=stale_output_12v_ma,
                buck_efficiency=eff, buck_output_v=vbus, cases=rows)


def latency():
    rx_parts = dict(demod_series_ps=8, demod_to_amp_ps=712, amp_to_series_ps=10,
                    series_to_comparator_ps=49, comparator_to_fmc_ps=120)
    tx_pair_ps = 920
    tx_mod_pin_ps = 5
    rx = sum(rx_parts.values())
    tx = tx_pair_ps + tx_mod_pin_ps
    copper = rx+tx
    other_ns = 1.3+1.0+.225+.3+.9+copper/1000
    result = dict(rx_copper_ps=rx, tx_copper_ps=tx, copper_ps=copper,
                  non_fpga_ns=other_ns,
                  typical_scaled_fpga_ns=[2.6, 3.0],
                  typical_total_ns=[other_ns+2.6, other_ns+3.0],
                  zcu102_j5_slow_total_ns=[other_ns+4.2, other_ns+4.4],
                  zcu102_j4_slow_total_ns=[other_ns+4.2, other_ns+4.6],
                  zedboard_slow_total_ns=[other_ns+8.2, other_ns+8.8],
                  carrier_choice_reduction_ns=8.8-4.4)
    print("B1", json.dumps(result, indent=1))
    return result


def ranges():
    # Given range-table convention: SNR at 1 km, before cable, in a 200 MHz arm.
    c = 299792458.0
    f = 5.8e9
    d = 1000.0
    fspl = 20*math.log10(4*math.pi*d*f/c)
    noise = -174+10*math.log10(200e6)+3
    rx_ideal = 20+24+24-fspl
    snr_ideal = rx_ideal-noise
    peak_table_snr = 45.0
    idle_below = 11.0
    idle_snr = peak_table_snr-idle_below
    losses = {"module_at_dish": .7, "lab_20m_LMR400": 14.0, "lab_20m_LMR600": 9.6,
              "mast_20dBm": .7, "mast_27dBm": .7-7.0, "mast_30dBm": .7-10.0}
    rr = {}
    for name, loss in losses.items():
        rr[name] = {}
        for grid, need in (("3x3", 30), ("5x5", 34)):
            reserve = 6
            pub = 10**((peak_table_snr-loss-need-reserve)/20)
            corrected = 10**((idle_snr-loss-need-reserve)/20)
            rr[name][grid] = dict(published_formula_km=pub, idle_referenced_km=corrected)
    # Gaussian threshold model matching docs/readme_figures.py's sigma definition.
    A = 1/.98
    enbw = math.pi/2*390e6*283e6/(390e6+283e6)
    slot_rate = 2e6
    gaussian = {}
    for grid, m in (("3x3", 8), ("5x5", 24)):
        q_target = 1/(3600*slot_rate*m)
        x = special.ndtri(1-q_target)
        need_linear = (x*A/.5)**2*enbw/200e6
        gaussian[grid] = dict(messages=m, q_target=q_target, q_argument=x,
                              required_idle_snr_db=10*math.log10(need_linear),
                              at_30db_q=.5*special.erfc((.5/A*math.sqrt(10**(30/10)*200e6/enbw))/math.sqrt(2)),
                              at_34db_q=.5*special.erfc((.5/A*math.sqrt(10**(34/10)*200e6/enbw))/math.sqrt(2)))
    for km in (3.0,):
        margins = {}
        for pa in (20, 27, 30):
            snr = idle_snr+(pa-20)-.7-20*math.log10(km)
            margins[str(pa)] = dict(idle_snr_db=snr, margin_to_3x3_plus_reserve_db=snr-36)
    result = dict(fspl_1km_db=fspl, noise_dbm=noise, rx_peak_ideal_dbm=rx_ideal,
                  ideal_peak_snr_db=snr_ideal, table_peak_snr_db=peak_table_snr,
                  idle_snr_db=idle_snr, ranges=rr, gaussian_slot_model=gaussian,
                  margins_at_3km=margins, enbw_hz=enbw)
    print("B2", json.dumps(result, indent=1))
    return result


def main():
    OUT["A6"] = pll()
    OUT["A7"] = power()
    OUT["B1"] = latency()
    OUT["B2"] = ranges()
    with open(os.path.join(os.path.dirname(__file__), "budget_calc.json"), "w") as f:
        json.dump(OUT, f, indent=1)


if __name__ == "__main__":
    main()
