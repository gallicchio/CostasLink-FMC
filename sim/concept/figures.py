#!/usr/bin/env python3
"""The five t1_* figures of this folder, from its JSON files: python figures.py [name ...] (after snr_needed.py, latency.py,
position.py). docs/tutorials/img/<name>.svg and .png; each figure's data beside this script as fig_<name>.json."""
import json
import os
import sys

import numpy as np

import model as M

import figstyle as fs                                                   # noqa: E402  (docs/, on the path by model)

plt = fs.setup()
load = lambda n: json.load(open(os.path.join(M.HERE, n + ".json")))     # noqa: E731


def keep(name, data):
    json.dump(data, open(os.path.join(M.HERE, "fig_%s.json" % name), "w"), indent=1)


DESIGN = {"3x3": 32.1, "5x5": 36.2}                                    # dB, the documents' figures: they hold from 0.6 ns of settling delay


def snr():
    d = load("snr_needed")
    c = d["curve"]
    fig, ax = fs.chart("The noise allows 1 of 8 from 32 dB, 1 of 24 from 36 dB",
                       "False messages while the link idles, against signal to noise", "simulated", rect=(0.085, 0.175, 0.865, 0.665))
    # 32.1 and 36.2 dB are the documents' figures (sim/concept/NOTES.md, section 1); the band says what they rest on
    data = {}
    for (g, lab), col in zip((("3x3", "3 x 3 grid: 1 of 8"), ("5x5", "5 x 5 grid: 1 of 24")), (fs.BLUE, fs.ORANGE)):
        x = np.array(c["snr_idle_db"]) + d["grids"][g]["corner_over_idle_db"]
        y, y1 = np.array(c["false_per_hour_plain"]), np.array(c["false_per_hour_strobe_1_ns"])
        need, waits = (d["grids"][g]["need_corner_db"][k] for k in ("plain", "strobe_1_ns"))
        assert waits < DESIGN[g] < need, (waits, need)
        ax.fill_between(x, np.maximum(y1, 1e-30), y, color=col, alpha=0.22, lw=0)
        ax.plot(x, y, color=col)
        ax.plot(x, y1, color=col)
        fs.dot(ax, DESIGN[g], 1, col, size=13)
        ax.text(need + 0.12, 4, "%.0f dB" % DESIGN[g], fontsize=22, fontweight="bold", color=fs.INK, ha="left", va="bottom")
        data[g] = dict(snr_full_power_db=x.tolist(), false_per_hour=y.tolist(), false_per_hour_waits_1_ns=y1.tolist(), need_db=need, need_waits_1_ns_db=waits, design_db=DESIGN[g])
    ax.set_yscale("log")
    ax.set_xlim(27, 40)
    ax.set_ylim(1e-9, 1e10)
    ax.set_yticks([1e-9, 1e-6, 1e-3, 1, 1e3, 1e6, 1e9])
    ax.set_yticklabels(["$10^{%d}$" % k if k else "1" for k in (-9, -6, -3, 0, 3, 6, 9)])
    ax.minorticks_off()
    fs.refline(ax, 1, "one an hour")
    ax.text(31.9, 1e-6, "3 x 3 grid:\n1 of 8", fontsize=fs.T_BODY, color=fs.INK, ha="right", va="center")
    ax.text(36.2, 1e7, "5 x 5 grid:\n1 of 24", fontsize=fs.T_BODY, color=fs.INK, ha="left", va="center")
    fs.footer(fig, "Each band: from logic that waits 1 ns for the signal to settle (left edge) to logic that does not wait (right edge).")
    ax.set_xlabel("signal to noise at full transmit power, in 200 MHz (dB)")
    ax.set_ylabel("false messages an hour")
    keep("t1_snr_needed", data)
    fs.save(fig, "t1_snr_needed")


def decision():
    d = load("snr_needed")
    fig, axs = fs.chart("Decided in 4.2 to 4.8 ns, noise and all", "From the first edge at the far modulator to the last "
                        "comparator. Line: median. Band: 98 % of decisions.", "simulated", ncols=2, sharey=True, wspace=0.1,
                        rect=(0.085, 0.135, 0.865, 0.63))
    data = {}
    for ax, (g, lab), col in zip(axs, (("3x3", "3 x 3 grid: 1 of 8"), ("5x5", "5 x 5 grid: 1 of 24")), (fs.BLUE, fs.ORANGE)):
        q = d["grids"][g]
        need = DESIGN[g]
        m = [r for r in q["messages"] if r["snr_idle_db"] >= 25 - 1e-6]
        x = np.array([r["snr_idle_db"] for r in m]) + q["corner_over_idle_db"]
        lo, mid, hi = (np.array([r["final_ns"][k] for r in m]) for k in ("p1", "median", "p99"))
        ax.fill_between(x, lo, hi, color=col, alpha=0.25, lw=0)
        ax.plot(x, mid, color=col)
        data[g] = dict(snr_full_power_db=x.tolist(), p1=lo.tolist(), median=mid.tolist(), p99=hi.tolist(),
                       sd_within_a_message_ns=[r["final_ns"]["sd_within_a_message"] for r in m], need_db=need)
        fs.refline(ax, need, "needed: %.0f dB" % need, axis="x")
        fs.panel_title(ax, lab)
        ax.set_xlim(30, 50)
        ax.set_xticks([30, 35, 40, 45, 50])
        ax.set_ylim(3, 5.4)
        ax.set_yticks([3, 3.5, 4, 4.5, 5])
        ax.set_xlabel("signal to noise at full power (dB)")
    axs[1].tick_params(labelleft=False)
    axs[0].set_ylabel("time to the decision (ns)")
    keep("t1_decision_time", data)
    fs.save(fig, "t1_decision_time")


REVA = [(1.1, 1.1), (5.0, 10.0), (2.5, 3.1), (1.6, 1.6), (5.0, 6.25), (2.4, 2.4), (0.5, 0.5), (1.0, 1.5)]


def legs():
    L = {r[0]: r[1:4] for r in load("latency")["legs"]}
    tot = load("latency")["total_ns"]
    k = list(L)
    add = lambda *n: tuple(sum(L[k[i]][j] for i in n) for j in range(3))  # noqa: E731
    rows = [("Edge to its threshold", REVA[1], add(1)), ("FPGA, pin to pin", REVA[4], add(5)),
            ("Comparator, into the FPGA", (4.1, 4.7), add(2)), ("Drive to the modulator", REVA[5], add(7)),
            ("RF chains, both ways", (1.6, 1.6), add(0, 8)), ("Copper and connectors", REVA[7], add(3, 4, 6))]
    fig, ax = fs.chart("Rev A took 20 to 25 ns; this board should take about %.0f" % tot[1],
                       "Receive jack to transmit jack, leg by leg", "estimated", rect=(0.255, 0.155, 0.70, 0.62))
    fs.legend_row(fig, [(fs.ORANGE, "rev A: total measured, most legs modelled", "box"),
                        (fs.BLUE, "this board: %.1f ns, range %.0f to %.0f" % (tot[1], tot[0], tot[2]), "box")], y=0.82)
    h = 0.36
    data = []
    for i, (name, a, b) in enumerate(rows):
        y = -i
        for (lo, mid, hi), dy, col in (((a[0], sum(a) / 2, a[1]), 0.2, fs.ORANGE), (b, -0.2, fs.BLUE)):
            ax.barh(y + dy, mid, height=h, color=col, lw=0, zorder=3)
            if hi - lo > 0.15:
                ax.plot([lo, hi], [y + dy] * 2, color=fs.INK, lw=2, zorder=4)
                for e in (lo, hi):
                    ax.plot([e, e], [y + dy - 0.09, y + dy + 0.09], color=fs.INK, lw=2, zorder=4)
            ax.text(max(hi, mid) + 0.15, y + dy, "%.1f" % mid, fontsize=fs.T_BODY, color=fs.INK, va="center")
        data.append(dict(leg=name, rev_a_ns=a, this_board_low_typical_high_ns=b))
    ax.set_yticks([-i for i in range(len(rows))])
    ax.set_yticklabels([r[0] for r in rows], fontsize=fs.T_BODY, color=fs.INK)
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, 11)
    ax.set_xlabel("ns (bar: typical or middle; black line: the range)")
    keep("t1_latency_legs", dict(rows=data, this_board_total_ns=tot, rev_a_total_measured_ns=[20.4, 25.0]))
    fs.footer(fig, "Not counted: a settling delay of 1 to 1.6 ns, if the logic uses one.")
    fs.save(fig, "t1_latency_legs")


def position():
    d = load("position")
    fig, ax = fs.chart("10 ns of electronics leaves 3 m of doubt, at any distance",
                       "The stretch the prover could be anywhere in, as a share of the distance between verifiers", "computed",
                       rect=(0.085, 0.17, 0.68, 0.655))
    names = (("a software radio in an FPGA", "clocked software radio,\n1.7 µs (published): 516 m", fs.AQUA),
             ("rev A", "rev A, 20 to 25 ns\n(measured): 6 to 7.5 m", fs.ORANGE),
             ("this board", "this board, 10 ns\n(estimated): 3 m", fs.BLUE))
    for (n, lab, col), dy in zip(names, (0, 16, -14)):
        r = [q for q in d["rows"] if q["prover"] == n]
        x = np.array([q["L_km"] for q in r])
        lo, hi = (100 * np.array([q["share"][k] for q in r]) for k in (0, 1))
        if n.startswith("a soft"):                                      # the corner where it reaches the whole distance
            x = np.r_[x[0], 0.51564, x[1:]]
            lo = hi = np.r_[100, 100, hi[1:]]
        ax.fill_between(x, lo, hi, color=col, alpha=0.3, lw=0)
        ax.plot(x, np.sqrt(lo * hi), color=col)
        keepk = np.isin(x, [0.3, 1, 3, 10])
        ax.plot(x[keepk], np.sqrt(lo * hi)[keepk], "o", color=col, clip_on=False, zorder=5)
        fs.end_label(ax, x[-1], np.sqrt(lo * hi)[-1], lab, dx=14, dy=dy, size=fs.T_BODY)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(0.27, 10)
    ax.set_ylim(0.009, 200)
    ax.set_xticks([0.3, 1, 3, 10])
    ax.set_xticklabels(["0.3 km", "1 km", "3 km", "10 km"])
    ax.set_yticks([0.1, 1, 10, 100])
    ax.set_yticklabels(["0.1 %", "1 %", "10 %", "100 %"])
    ax.minorticks_off()
    ax.set_xlabel("distance between the two verifiers")
    ax.set_ylabel("share of that distance")
    keep("t1_position_slack", d)
    fs.footer(fig, "Region = c × turnaround, the radio's share only. Software radio: arXiv:2404.09660.")
    fs.save(fig, "t1_position_slack")


def eye():
    rng = np.random.default_rng(38)
    tr = M.mean_tracks(1)
    last = load("snr_needed")["grids"]["3x3"]["noiseless_first_and_last_crossing_ns"]
    dec = (min(v[1] for v in last.values()), max(v[1] for v in last.values()))
    t = M.S["t"] - M.T0
    fig, axs = fs.chart("On the way out each threshold is crossed once, at %.1f ns" % np.mean(dec), "All 8 messages of the 3 x 3 grid at the comparators, "
                        "6 traces each, 38 dB of idle signal to noise", "simulated", ncols=1, nrows=2, rect=(0.105, 0.125, 0.85, 0.665), hspace=0.36, sharex=True)
    sg = float(M.sigma(38.0))
    show = (t >= -1) & (t <= 30)
    data = dict(t_ns=t[show][::10].round(3).tolist(), sigma_steps=sg, decided_ns=dec, threshold_steps=[-0.5, 0.5], tracks={})
    for ax, k, name, col in ((axs[0], 0, "I", fs.BLUE), (axs[1], 1, "Q", fs.ORANGE)):
        for th in (0.5, -0.5):
            fs.refline(ax, th, "threshold", side="right")
        for m, v in tr.items():
            n = M.noise(rng, 6)
            ax.plot(t[show], (v[k][None] + sg * n)[:, show].T, color=col, lw=0.9, alpha=0.45, zorder=2)
            data["tracks"].setdefault("%d,%d" % m, {})[name] = v[k][show][::10].round(4).tolist()
        ax.axvline(np.mean(dec), color=fs.INK, lw=2.0, zorder=4)
        for th in (0.5, -0.5):
            fs.dot(ax, np.mean(dec), th, fs.INK, size=11)
        ax.set_ylim(-1.35, 1.35)
        ax.set_yticks([-1, 0, 1])
        ax.set_ylabel("%s, from the idle (steps)" % name, color=fs.INK)
        ax.set_xlim(-1, 30)
        ax.grid(axis="y", visible=False)
    axs[0].text(np.mean(dec), 1.42, "decided: %.1f ns" % np.mean(dec), fontsize=fs.T_BODY, fontweight="bold", color=fs.INK, ha="center", va="bottom")
    axs[1].set_xlabel("time since the first edge at the far modulator (ns)")
    keep("t1_eye", data)
    fs.save(fig, "t1_eye")


if __name__ == "__main__":
    todo = dict(t1_snr_needed=snr, t1_decision_time=decision, t1_latency_legs=legs, t1_position_slack=position, t1_eye=eye)
    for n in sys.argv[1:] or todo:
        todo[n]()
