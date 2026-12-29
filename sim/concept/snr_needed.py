#!/usr/bin/env python3
"""How much signal to noise the clockless decision needs: false events at the idle, wrong decisions, the decision's time.

    systemd-run --user --scope -q -p MemoryMax=8G -p MemorySwapMax=0 nice -n 19 python snr_needed.py [--quick]

Two decision rules, because the documents have two:
  plain    gateware/fastpath/fastpath.v, the table Vivado timed and the 9 to 10 ns are for: the output follows the
           comparators. Every threshold crossing at the idle is a false event. The answer is final when the comparators
           last change to the message's own pattern.
  strobe   PLAN.md section 5 ("a settle strobe made from delay elements"), described in CostasLink-PYNQ-Z2's
           docs/NEXT_BOARD_PLAN.md 4.3: the first comparator to move starts a delay "of a nanosecond or two", and at
           its end the table's output is let through. The delay's value is left open there; 0.5, 1 and 2 ns are run.
Writes snr_needed.json.
"""
import json
import os
import sys
import time

import numpy as np
from scipy.optimize import brentq
from scipy.stats import norm

import model as M

QUICK = "--quick" in sys.argv
OUT = os.path.join(M.HERE, "snr_needed.json")
NU0 = np.sqrt(M.F1 * M.F2)                              # Hz: the noise's rms frequency (two poles: sqrt(f1 f2))
TS = (0.5, 1.0, 2.0)
rng = np.random.default_rng(20261228)
t = M.S["t"] - M.T0


# ---- (a) false events at the idle -------------------------------------------------------------------------------
def rate_plain(snr_idle):
    """upward crossings a second of the four nearest thresholds (Rice), the hysteresis' half added to each"""
    u = (0.5 + M.HYST) / M.sigma(snr_idle)
    return 4 * NU0 * np.exp(-u * u / 2)


def rate_strobe(snr_idle, ts):
    """the same, and the axis still (or on the other side) past its threshold ts later: given a crossing at u, the
    slope is Rayleigh, and n(ts) is Gaussian about rho u - rho'/w0^2 slope"""
    s = M.sigma(snr_idle)
    u, back = (0.5 + M.HYST) / s, (0.5 - M.HYST) / s
    w0 = 2 * np.pi * NU0 * 1e-9
    r = M.rho(ts)
    dr = (M.rho(ts + 1e-4) - M.rho(ts - 1e-4)) / 2e-4
    v = np.linspace(0, 12, 4001)                        # the slope in units of w0
    m = r * u - dr / w0 * v
    sd = np.sqrt(max(1 - r * r - (dr / w0) ** 2, 1e-12))
    p = np.trapezoid(v * np.exp(-v * v / 2) * (norm.sf((back - m) / sd) + norm.cdf((-u - m) / sd)), v)
    return rate_plain(snr_idle) * (p + 2 * norm.sf(u))


def false_mc(snrs, chunks, N=2 ** 20):
    """counted crossings of the four thresholds, and those that a strobe of each delay lets through"""
    res = {s: dict(n=0, **{"s%g" % x: 0 for x in TS}) for s in snrs}
    for _ in range(chunks):
        x = M.noise(rng, 2, N)
        for s in snrs:
            sg = M.sigma(s)
            hi, lo = (0.5 + M.HYST) / sg, (0.5 - M.HYST) / sg
            for a in (0, 1):
                for sign in (1, -1):
                    y = sign * x[a]
                    # a comparator with hysteresis: +1 above hi, -1 below lo, else as it was
                    mark = np.where(y > hi, 1, np.where(y < lo, -1, 0)).astype(np.int8)
                    idx = np.flatnonzero(mark)
                    st = mark[idx]
                    up = idx[1:][(st[1:] == 1) & (st[:-1] == -1)]
                    res[s]["n"] += len(up)
                    for ts in TS:
                        q = up + int(round(ts / M.DT))
                        q = q[q < N]
                        res[s]["s%g" % ts] += int(np.sum((np.abs(x[a][q]) > lo) | (np.abs(x[1 - a][q]) > lo)))
    T = chunks * N * M.DT * 1e-9
    return [dict(snr_idle_db=s, seconds=T, counted=r["n"], plain_per_s=r["n"] / T, plain_rice_per_s=float(rate_plain(s)),
                 strobe={str(x): dict(counted=r["s%g" % x], per_s=r["s%g" % x] / T,
                                      analytic_per_s=float(rate_strobe(s, x))) for x in TS})
            for s, r in res.items()]


# ---- (b), (c) messages ----------------------------------------------------------------------------------------------
def message_mc(tracks, n, snr_idle, runs):
    """each message `runs` times: the plain rule's final time, the strobe's decisions. A loop over time carries the
    comparators' hysteresis."""
    sg = float(M.sigma(snr_idle))
    k0, k1 = int(0.0 / M.DT), int((M.T0 + 14.0) / M.DT)
    final, wrong, never, total, strobe_t = [], {x: 0 for x in TS}, 0, 0, []
    for (i, j), (I, Q) in tracks.items():
        x = M.noise(rng, 2 * runs)
        vi, vq = I[k0:k1] + sg * x[:runs, k0:k1], Q[k0:k1] + sg * x[runs:, k0:k1]
        ci = cq = np.zeros(runs, np.int8)
        right = np.zeros((k1 - k0, runs), bool)
        idle = np.zeros((k1 - k0, runs), bool)
        for k in range(k1 - k0):
            ci, cq = M.cell(vi[:, k], n, ci), M.cell(vq[:, k], n, cq)
            right[k] = (ci == i) & (cq == j)
            idle[k] = (ci == 0) & (cq == 0)
        kk = np.arange(k1 - k0)[:, None]
        last_bad = np.max(np.where(~right, kk, -1), axis=0)
        ok = last_bad < k1 - k0 - 1
        final.append((last_bad[ok] + 1) * M.DT - M.T0)
        never += int(np.sum(~ok))
        after = kk >= int(M.T0 / M.DT)                   # a comparator that moves before the message is (a)'s
        first = np.argmax(~idle & after, axis=0)
        strobe_t.append(first * M.DT - M.T0)
        for ts in TS:
            q = np.minimum(first + int(round(ts / M.DT)), k1 - k0 - 1)
            wrong[ts] += int(np.sum(~right[q, np.arange(runs)]))
        total += runs
    f = np.concatenate(final)
    per_msg_sd = float(np.sqrt(np.mean([np.var(a) for a in final])))
    q = np.percentile(f, [1, 5, 50, 95, 99])
    return dict(snr_idle_db=float(snr_idle), messages=total, not_final_by_14ns=never,
                final_ns=dict(p1=q[0], p5=q[1], median=q[2], p95=q[3], p99=q[4], mean=float(f.mean()), sd=float(f.std()),
                              sd_within_a_message=per_msg_sd),
                first_move_ns_median=float(np.median(np.concatenate(strobe_t))),
                strobe_wrong={str(x): wrong[x] / total for x in TS})


def wrong_strobe(tracks, n, snr_idle, ts, skew=0.0):
    """the strobe's wrong decisions, averaged over the messages, by Gaussian tails: started by the first crossing of
    either axis (t0, slope s0), the value on each axis at t0 + ts against the thresholds each side of its cell. The
    start's own jitter, -n(t0)/s0, moves the sample; noise at the two instants is correlated on the same axis. skew:
    ns by which every other comparator's edge comes later than the one that starts the delay."""
    sg = float(M.sigma(snr_idle))
    p = []
    for (i, j), (I, Q) in tracks.items():
        v = {"I": I, "Q": Q}
        starts = []
        for a, m in (("I", i), ("Q", j)):
            if m:
                s = np.sign(m)
                tc = M.crossing(t[:2500], s * v[a][:2500], 0.5)
                starts.append((tc, a, np.interp(tc, t, np.gradient(v[a], M.DT))))
        tc, a0, s0 = min(starts)
        e = 0.0
        for a, m in (("I", i), ("Q", j)):
            at = tc + ts - skew
            y, sl = np.interp(at, t, v[a]), np.interp(at, t, np.gradient(v[a], M.DT))
            r = sl / s0
            var = 1 + r * r - (2 * r * M.rho(ts - skew) if a == a0 else 0.0)
            sd = sg * np.sqrt(max(var, 1e-9))
            if m < n:
                e += norm.sf((m + 0.5 - y) / sd)
            if m > -n:
                e += norm.sf((y - (m - 0.5)) / sd)
        p.append(min(e, 1.0))
    return float(np.mean(p)), float(np.max(p))


def main():
    t_start = time.time()
    res = dict(what="sim/concept/snr_needed.py; all simulated or computed", noise=dict(
        enbw_mhz=M.ENBW / 1e6, rms_frequency_mhz=NU0 / 1e6, sigma_steps_at_38dB=float(M.sigma(38.0)), idle_steps=M.A,
        hysteresis_half_steps=M.HYST), grids={})
    per_hour = brentq(lambda s: rate_plain(s) * 3600 - 1, 15, 40)
    res["need_idle_db"] = dict(plain=per_hour, **{"strobe_%g_ns" % x: brentq(
        lambda s: rate_strobe(s, x) * 3600 - 1, 12, 40) for x in TS})
    offs = 5e-3 / M.STEP_LEG_V                          # the TLV3801's worst offset, if it were not trimmed out
    res["need_idle_db"]["plain_with_5mV_untrimmed_offset"] = per_hour - 20 * np.log10(1 - offs / 0.5)
    print("one false event an hour: idle's SNR", {k: round(float(v), 2) for k, v in res["need_idle_db"].items()})
    for name, n in M.GRIDS.items():
        c = float(M.corner_over_idle_db(n))
        res["grids"][name] = dict(corner_over_idle_db=c, need_corner_db={k: float(v) + c for k, v in res["need_idle_db"].items()})
        print(name, "corner over idle %.2f dB; need at the corner %.2f dB" % (c, per_hour + c))
    snr = np.arange(20, 45.01, 0.25)
    res["curve"] = dict(snr_idle_db=snr.tolist(), false_per_hour_plain=(rate_plain(snr) * 3600).tolist(),
                        **{"false_per_hour_strobe_%g_ns" % x: [float(rate_strobe(s, x) * 3600) for s in snr] for x in TS})
    res["false_mc"] = false_mc([12.0, 14.0, 16.0, 17.5, 19.0], 6 if QUICK else 300)
    for r in res["false_mc"]:
        print("idle %.1f dB: counted %d, %.3g /s, Rice %.3g; strobes " % (r["snr_idle_db"], r["counted"], r["plain_per_s"],
              r["plain_rice_per_s"]), {k: ("%d" % v["counted"], "%.2g" % v["per_s"], "%.2g" % v["analytic_per_s"]) for k, v in r["strobe"].items()})
    for name, n in M.GRIDS.items():
        tr = M.mean_tracks(n)
        g = res["grids"][name]
        fin, inter = {}, []
        for (i, j), (I, Q) in tr.items():
            cs = []
            for m, v in ((i, I), (j, Q)):
                for lev in range(abs(m)):
                    cs.append(float(M.crossing(t[:2500], np.sign(m) * v[:2500], lev + 0.5)))
            fin["%d,%d" % (i, j)] = [min(cs), max(cs)]
            inter.append(max(cs) - min(cs))
        g["noiseless_first_and_last_crossing_ns"] = fin
        g["longest_wrong_pattern_ns"] = max(inter)
        last = [b for _, b in fin.values()]
        print(name, "last crossing %.2f to %.2f ns after the first transmit edge at the modulator; longest passing pattern %.2f ns"
              % (min(last), max(last), max(inter)))
        g["messages"] = []
        for s in ([16.0, 25.0, 38.0] if QUICK else [14.0, 16.0, 18.0] + list(np.arange(20.0, 45.1, 2.5)) + [38.0]):
            r = message_mc(tr, n, s, 100 if QUICK else (2000 if n == 1 else 800))
            r["strobe_wrong_analytic"] = {str(x): wrong_strobe(tr, n, s, x)[0] for x in TS}
            g["messages"].append(r)
            print("  idle %.1f dB: final %.2f ns (1-99 %%: %.2f to %.2f), sd in a message %.0f ps, not final %d of %d; strobe wrong MC %s analytic %s" % (
                s, r["final_ns"]["median"], r["final_ns"]["p1"], r["final_ns"]["p99"], 1e3 * r["final_ns"]["sd_within_a_message"],
                r["not_final_by_14ns"], r["messages"], {k: "%.1e" % v for k, v in r["strobe_wrong"].items()},
                {k: "%.1e" % v for k, v in r["strobe_wrong_analytic"].items()}))
        g["messages"].sort(key=lambda r: r["snr_idle_db"])
        # the shortest strobe delay that leaves 1e-9 wrong, against the noise and against late comparators
        g["shortest_strobe_ns"] = {}
        for s in (per_hour, 30.0, 38.0):
            for skew in (0.0, 0.2, 0.4):
                ok = [x for x in np.arange(0.02, 6, 0.02) if wrong_strobe(tr, n, s, x, skew)[1] < 1e-9]
                g["shortest_strobe_ns"]["%.1f dB, skew %.1f ns" % (s, skew)] = float(min(ok)) if ok else None
        g["wrong_curve"] = {str(x): [wrong_strobe(tr, n, s, x)[0] for s in snr] for x in TS}
        print("  shortest strobe for 1e-9 wrong:", g["shortest_strobe_ns"])
    res["seconds"] = round(time.time() - t_start, 1)
    json.dump(res, open(OUT if not QUICK else os.path.join(M.ROOT, "build", "concept", "snr_quick.json"), "w"), indent=1)
    print("%.0f s" % res["seconds"])


if __name__ == "__main__":
    main()
