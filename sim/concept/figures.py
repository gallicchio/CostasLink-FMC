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
        ax.annotate("%.0f dB" % DESIGN[g], (DESIGN[g], 1), xytext=(need + 0.95, 3e-2), fontsize=22, fontweight="bold", color=fs.INK, ha="left", va="center",
                    arrowprops=dict(arrowstyle="-", color=fs.INK2, lw=1.4, shrinkB=9, shrinkA=2))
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
    fs.footer(fig, "Left edge: the logic waits 1 ns for the signal to settle, and the card answers in 13 ns. Right edge: no wait, and 12.")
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
            ("RF chains, both ways", (1.6, 1.6), add(0, 8)), ("Copper, on both boards", REVA[7], add(3, 4, 6))]
    fig, ax = fs.chart("The last board took 20 to 25 ns; this one should take %.0f" % tot[1],
                       "Receive jack to transmit jack, leg by leg", "estimated", rect=(0.255, 0.155, 0.70, 0.62))
    fs.legend_row(fig, [(fs.ORANGE, "the last board: total measured, most legs modelled", "box"),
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
            words = "%.1f" % mid + (" (%.1f to %.1f)" % (lo, hi) if hi - lo > 0.5 else "")          # a bare 7.5 at the end of a line that reaches 10 was read as the line's end
            ax.text(max(hi, mid) + 0.15, y + dy, words, fontsize=fs.T_BODY, color=fs.INK, va="center")
        data.append(dict(leg=name, rev_a_ns=a, this_board_low_typical_high_ns=b))
    ax.set_yticks([-i for i in range(len(rows))])
    ax.set_yticklabels([r[0] for r in rows], fontsize=fs.T_BODY, color=fs.INK)
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, 12.8)
    ax.set_xticks(range(0, 11, 2))
    ax.set_xlabel("ns (bar: typical or middle; black line: the range)")
    keep("t1_latency_legs", dict(rows=data, this_board_total_ns=tot, rev_a_total_measured_ns=[20.4, 25.0]))
    fs.footer(fig, "Of this board's copper, %.1f ns are the FPGA board's own wires, measured there. Not counted: a settling delay of 1 to 1.7 ns." % L[k[4]][1])
    fs.save(fig, "t1_latency_legs")


def position():
    """The stretch the prover could be anywhere in: c times the turnaround. Drawn to scale, on a link of 1 km and on its middle 20 m."""
    from matplotlib.patches import Circle, FancyBboxPatch, Rectangle
    d = load("position")
    c_ = 0.299792458                                                      # metres a nanosecond
    soft, a_lo, a_hi, new = 1720.0, 20.4, 25.0, 12.0                      # nanoseconds: arXiv:2404.09660; rev A's bench; this board
    assert abs(c_ * soft - 515.6) < 0.2 and abs(c_ * a_hi - 7.49) < 0.01 and abs(c_ * new - 3.6) < 0.003
    fig, ax = fs.canvas("12 ns of electronics leaves 3.6 m of doubt, at any distance", "Where could the prover be? The stretch light crosses while the electronics work, drawn to scale.", "computed")
    x0, x1 = 56.0, 152.0
    xm = (x0 + x1) / 2
    rows = [("a clocked software radio", "1.72 µs (published)", soft, soft, fs.AQUA, "516 m"), ("this card's predecessor", "20 to 25 ns (measured)", a_lo, a_hi, fs.ORANGE, "6 to 7.5 m"),
            ("this card", "about 12 ns (estimated)", new, new, fs.BLUE, "3.6 m")]
    fs.text(ax, xm, 74.6, "verifiers 1 km apart", size=fs.T_SMALL, weight="bold")
    k = (x1 - x0) / 1000.0
    for (name, sub, lo, hi, col, m), y in zip(rows, (66.5, 57.5, 48.5)):
        fs.text(ax, 7.0, y + 1.6, name, size=fs.T_BODY, weight="bold", ha="left"), fs.text(ax, 7.0, y - 2.6, sub, size=fs.T_MIN, color=fs.INK2, ha="left")
        ax.plot([x0, x1], [y, y], color=fs.AXIS, lw=2.0, zorder=1)
        for x in (x0, x1):
            ax.plot([x], [y], "s", ms=10, color=fs.INK, zorder=4)
        w = max(k * c_ * hi, 0.35)
        ax.add_patch(Rectangle((xm - w / 2, y - 2.6), w, 5.2, fc=col, ec="none", zorder=3))
        fs.text(ax, xm + max(w / 2, 0.4) + 1.6, y + 3.0, m, size=fs.T_BODY, weight="bold", ha="left")
    # the middle, enlarged
    kk = (x1 - x0) / 20.0
    ax.plot([xm - 0.4, x0], [45.0, 39.5], color=fs.GRID, lw=1.6, zorder=1), ax.plot([xm + 0.4, x1], [45.0, 39.5], color=fs.GRID, lw=1.6, zorder=1)
    ax.add_patch(Rectangle((x0, 12.0), x1 - x0, 27.5, fc=fs.PANEL, ec="none", zorder=0))
    fs.text(ax, 7.0, 36.5, "the middle 20 m,", size=fs.T_SMALL, weight="bold", ha="left"), fs.text(ax, 7.0, 32.4, "enlarged 50 times", size=fs.T_SMALL, weight="bold", ha="left")
    for (name, sub, lo, hi, col, m), y, h in ((rows[1], 28.5, 6.0), (rows[2], 21.0, 6.0)):
        w, wl = kk * c_ * hi, kk * c_ * lo
        ax.add_patch(Rectangle((xm - w / 2, y - h / 2), w, h, fc=col, ec="none", alpha=0.45, zorder=2)), ax.add_patch(Rectangle((xm - wl / 2, y - h / 2), wl, h, fc=col, ec="none", zorder=3))
        fs.text(ax, xm + w / 2 + 2.0, y, m, size=fs.T_BODY, weight="bold", ha="left")
    # a person, 1.75 m, and a scale
    px, py, u = x0 + 9.0, 15.5, kk * 1.75
    ax.add_patch(Circle((px, py + 0.90 * u), 0.10 * u, fc=fs.INK2, ec="none", zorder=4))
    ax.add_patch(FancyBboxPatch((px - 0.10 * u, py + 0.40 * u), 0.20 * u, 0.34 * u, boxstyle="round,pad=0.12,rounding_size=0.5", fc=fs.INK2, ec="none", zorder=4))
    for s_ in (-1, 1):
        ax.plot([px + s_ * 0.05 * u] * 2, [py + 0.42 * u, py], color=fs.INK2, lw=5, solid_capstyle="round", zorder=4)
    fs.text(ax, px + 3.0, py + 4.0, "a person", size=fs.T_MIN, color=fs.INK2, ha="left")
    ax.annotate("", (x1 - 3.0 - kk * 5, 15.0), (x1 - 3.0, 15.0), arrowprops=dict(arrowstyle="<->", color=fs.INK2, lw=1.5, shrinkA=0, shrinkB=0))
    fs.text(ax, x1 - 3.0 - kk * 2.5, 17.2, "5 m", size=fs.T_MIN, color=fs.INK2)
    keep("t1_position_slack", d)
    fs.footer(fig, "The stretch is the speed of light times the turnaround; the radio's share only. Software radio: arXiv:2404.09660.")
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
