#!/usr/bin/env python3
"""The turnaround, RX jack to TX jack: leg by leg with each leg's source, and whole in the time domain.

    python latency.py            (seconds; writes latency.json)

The whole: a message leaves a far module's TX jack (its edge shaped by that module's drive, modulator and transmit
chain), arrives at this RX jack with no path between, passes the receive chain as laid, the demodulator, the copper and
the arms to the comparators' thresholds; the comparators' 225 ps, their copper, the decision logic taken as ONE CONSTANT
DELAY; then a step of the transmit pairs through the drive, the modulator and the transmit chain to the TX jack. Both
jacks are read where the envelope has gone half its step. The RF chains' delay is their phase slope (sim/aslaid).
"""
import json
import os

import numpy as np

import model as M

S, f, t, DT = M.S, M.S["f"], M.S["t"], M.DT
FC = 5.8e9


def pole(fc, f=f):
    return 1 / (1 + 1j * f / fc)


def chains():
    """(h_rx, h_tx) over the offset from the carrier, normalised there, as iq_chain interpolates them"""
    cj = json.load(open(os.path.join(M.ROOT, "sim", "aslaid", "out", "cascade.json")))
    out = []
    for c in ("rx", "tx"):
        fr = np.array(cj[c]["f"])
        h = np.array(cj[c]["aslaid_re"]) + 1j * np.array(cj[c]["aslaid_im"])
        mag, ph = np.abs(h), np.unwrap(np.angle(h))
        g = lambda x: np.interp(x, fr, mag) * np.exp(1j * np.interp(x, fr, ph))        # noqa: E731
        out.append(g(FC + f) / g(FC))
    return out


HRX, HTX = chains()


def ps(group, pat=""):
    d = json.load(open(os.path.join(M.ROOT, "hardware", "checks", "fastpath_lengths.json")))
    return max(r["ps"] for r in d[group] if r["net"].startswith(pat)) * 1e-3


COP = dict(rx=ps("demodulator's pins to their 22 ohm") + ps("demodulator to baseband amplifiers", "DEM") +
           ps("demodulator to baseband amplifiers", "I_INP") + ps("baseband amplifiers to their output resistors") +
           ps("output resistors to the comparators"),
           cmp=ps("window comparators to the FMC (LVDS)"), tx=ps("transmit pairs, connector to divider") + 0.005)


def step(H, edge=0.3, at=5.0, tail=22.0):
    """the response to a unit step with a linear edge, complex envelope (I step only, so the real part is I)"""
    u = np.clip((t - at) / edge, 0, 1) - np.clip((t - at - tail) / edge, 0, 1)
    return np.fft.ifft(np.fft.fft(u) * H)


def t50(y, lev=0.5, frm=0):
    k = t < 26
    return M.crossing(t[k], y[k], lev)


def rise(y):
    return t50(y, 0.9) - t50(y, 0.1)


def main():
    txbb = M.BB.transmit(f)
    arm = M.BB.receive(f)
    ref = 5.15                                                          # the middle of the pairs' 0.3 ns edge
    jack = step(txbb * HTX).real                                        # at the far TX jack, so at this RX jack
    t_jack = t50(jack)
    d = lambda ns: np.exp(-2j * np.pi * f * ns * 1e-9)                  # noqa: E731
    at_dem = step(txbb * HTX * HRX).real
    at_cmp = step(txbb * HTX * HRX * arm * d(COP["rx"])).real
    legs = dict(rx_rf=t50(at_dem) - t_jack, rx_copper=COP["rx"], rx_edge=t50(at_cmp) - t50(at_dem) - COP["rx"],
                comparator=0.225, cmp_copper=COP["cmp"], tx_copper=COP["tx"], tx_drive=t50(step(txbb).real) - ref,
                tx_rf=t_jack - t50(step(txbb).real))
    res = dict(what="sim/concept/latency.py: simulated with the chain model; measured: the FPGA's scaling (gateware/fastpath/chip) and the carrier's traces (gateware/fastpath/wires), on a bare ZCU102", copper_ns=COP,
               modelled_legs_ns={k: float(v) for k, v in legs.items()},
               edge_10_90_ns=dict(rx_jack=rise(jack), at_comparators=rise(at_cmp)))
    # whole, by message, from the README's own functions (both axes, the copper pair by pair)
    tau = t - M.T0
    last = {}
    for n in (1, 2):
        ends = []
        for (i, j), (I, Q) in M.mean_tracks(n).items():
            ends.append(max(M.crossing(tau[:2500], np.sign(m) * v[:2500], abs(m) - 0.5) for m, v in ((i, I), (j, Q)) if m))
        last[n] = (min(ends), max(ends))
    # iq_receive's zero is the START of the first pair's edge where it reaches the modulator
    jack0 = t_jack - 5.0
    res["turnaround"] = {}
    for name, n in M.GRIDS.items():
        for lab, D in (("fast corner 1.7", 1.7), ("scaled 3.0", 3.0), ("scaled 3.4", 3.4), ("slow corner 4.6", 4.6)):
            v = [x - jack0 + 0.225 + COP["cmp"] + D + COP["tx"] + (t_jack - ref) for x in last[n]]
            res["turnaround"]["%s, FPGA %s ns" % (name, lab)] = [float(x) for x in v]
    fixed = sum(legs.values())
    res["sum_of_modelled_legs_without_fpga_ns"] = float(fixed)
    # the sensitivity of the receive edge to the arm: the 0.5 pF across its 402 ohm left out, the strays five times what they
    # are taken to be (sim/baseband.py), and the receive baseband half as fast as it should be, whatever the reason
    res["edge_leg_by_arm_ns"] = {}
    for lab, h in (("as built", arm), ("without the 0.5 pF", M.BB.receive(f, 0.0)), ("strays times five", M.BB.receive(f, k=5.0)), ("half as fast", M.BB.receive(2 * f))):
        y = step(txbb * HTX * HRX * h).real
        res["edge_leg_by_arm_ns"][lab] = [t50(y) - t50(at_dem), rise(y)]
    # the arm's noise bandwidth with the receive chain's own ripple in it (iq_receive leaves that out)
    k = np.abs(f) < 1.3e9
    w = np.abs(arm) ** 2
    res["noise_bandwidth_with_the_receive_chain_mhz"] = float(np.sum((np.abs(HRX) ** 2 * w)[k]) / 2 * (f[1] - f[0]) / 1e6)
    res["noise_bandwidth_same_span_flat_mhz"] = float(np.sum(w[k]) / 2 * (f[1] - f[0]) / 1e6)
    # what a passing wrong pattern does to the reply: a pulse of the transmit drive w wide, at the FAR receiver's
    # comparators, as a fraction of its height (a threshold is half a step away)
    res["passing_pulse_peak"] = {}
    H = txbb * HTX * HRX * arm
    for wd in (0.08, 0.2, 0.3, 0.4, 0.6, 0.85, 1.0):
        res["passing_pulse_peak"]["%.2f ns" % wd] = float((step(H) - step(H * d(wd))).real[t < 20].max())
    # the legs: this board. (low, typical, high) and where from. Typical FPGA: Vivado's slow corner, 4.2 to 4.6 on a ZCU102, times
    # 0.71 to 0.73, which a real ZU9EG measured at about 30 C (gateware/fastpath/chip, 2026-12-29). It was 2.8, with rev A's 0.6 to 0.67
    e = res["edge_leg_by_arm_ns"]
    r2 = lambda x: round(float(x), 2)                                   # noqa: E731
    res["legs"] = [
        ["receive RF, jack to demodulator", r2(legs["rx_rf"]), r2(legs["rx_rf"]) , 1.3, "simulated; high: the documents' estimate"],
        ["edge to its threshold", r2(e["without the 0.5 pF"][0]), r2(e["as built"][0]), r2(e["half as fast"][0]), "simulated (sim/baseband.py); low: without the 0.5 pF; high: half as fast"],
        ["comparator", 0.21, 0.23, 0.25, "data sheet (6.5; figure 6-15)"],
        ["copper, demodulator to connector", r2(COP["rx"] + COP["cmp"]), r2(COP["rx"] + COP["cmp"]), r2(COP["rx"] + COP["cmp"]), "routed copper"],
        ["connector and the carrier's traces, in and out", 3.0, 3.1, 3.2, "measured on a ZCU102 by the pins' own echo (gateware/fastpath/wires): 1.46 to 1.53 ns each way; 0.05 for the connector's other half, from its maker"],
        ["FPGA, pin to pin", 1.7, 3.2, 4.6, "Vivado's fast corner; its slow corner times 0.72, measured on that chip; slow corner"],
        ["copper, connector to modulator", r2(COP["tx"]), r2(COP["tx"]), r2(COP["tx"]), "routed copper"],
        ["drive network and modulator's baseband", r2(legs["tx_drive"]), r2(legs["tx_drive"]), r2(legs["tx_drive"] + 0.15), "simulated (sim/baseband.py); high: a guess"],
        ["transmit RF, modulator to jack", 0.9, r2(legs["tx_rf"]), 1.2, "low: the documents' estimate; simulated; high: a guess"],
    ]
    res["total_ns"] = [round(sum(r[k] for r in res["legs"]), 1) for k in (1, 2, 3)]
    res["document_row_sum_ns"] = [round(1.3 + 1.1 + 0.23 + 0.3 + x + 0.3 + 0.9 + 4.5, 2) for x in (3.0, 3.4)]
    json.dump(res, open(os.path.join(M.HERE, "latency.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
