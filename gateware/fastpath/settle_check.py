#!/usr/bin/env python3
"""settle.v (the settling delay of the clockless decision) in simulation: every message of the 5 x 5 grid, as the concept model brings it to the
comparators through the board's own chains with noise (sim/concept/model.py), against the gates of settle.v. Judged by what comes out.

    ~/.local/micromamba/envs/em/bin/python gateware/fastpath/settle_check.py [runs]      needs iverilog on the PATH; about half a minute

For each setting: how many messages came out right (the message's own pattern and nothing else between two idles), how many showed another
pattern, how many nothing; the time from the first comparator's edge to the answer; and how many answers noise alone made while the link idled.
"Settled for" is the time the pattern has stood still at least when it is taken: the chain and the gate before it, less the table and the gate that
holds the answer. A gate with its wire is taken as 0.15 ns and the table as 0.45 ns; run_settle.tcl has Vivado's figures for a real chip. Writes settle_check.json.
"""
import json
import os
import shutil
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "sim", "concept"))
import model as M                                                       # noqa: E402

OUT = os.path.join(ROOT, "build", "settle")
IDLE, GAP = 0x00, 80000                                                 # the idle's pattern; ps from one message to the next
GATE, TABLE = 150, 450
SKEW = 400                                                              # ps between the first and the last gate that hears the clear: measured on a ZU9EG (chip/), 2026-12-29


def pattern(I, Q):
    """the eight comparators of a level pair (steps from the idle), thresholds at -1.5, -0.5, 0.5, 1.5 on each axis. The lower two watch the arm's negative leg:
    their lines are high below the threshold (gen/blocks2.py, comparators), so the idle reads 0"""
    w = np.zeros(np.broadcast(I, Q).shape, int)
    for k, th in enumerate((-1.5, -0.5, 0.5, 1.5)):
        for v, at in ((I, k), (Q, 4 + k)):
            w |= (np.asarray(v) < th if k < 2 else np.asarray(v) > th).astype(int) << at
    return w


def edges(n, snr, runs, rng, msgs=None, echo=None):
    """[(ps, pattern)], [(start, the message's pattern)]: `runs` times each message of the grid of +-n steps. echo: (size against the direct wave,
    phase in degrees, ns late, windows): the same message over a second way. windows "idle": turned and scaled so that the idle with its copy is where it
    was, as the carrier and level loops do. "message": the loop's angle and the thresholds set on the messages as they first arrive, before their copy."""
    tr = M.mean_tracks(n)
    if echo:
        c, late, tt = echo[0] * np.exp(1j * np.radians(echo[1])), echo[2], M.S["t"]
        for m, (I, Q) in tr.items():
            v = (I + 1j * Q + c * (np.interp(tt - late, tt, I) + 1j * np.interp(tt - late, tt, Q))) / (1 + c if echo[3] == "idle" else 1)
            tr[m] = (v.real, v.imag)
    t = (M.S["t"] - M.S["t"][0]) * 1000.0
    sg = float(M.sigma(snr))
    ev, said, at = [], [], 1000.0
    for r in range(runs):
        for m in (msgs or M.messages(n)):
            z = M.noise(rng, 2)
            I, Q = tr[m][0] + sg * z[0], tr[m][1] + sg * z[1]
            w = pattern(I, Q)
            k = np.flatnonzero(np.diff(w, prepend=IDLE))
            ev += [(int(at + t[i]), int(w[i])) for i in k]
            if w[-1] != IDLE:
                ev.append((int(at + t[-1]) + 1, IDLE))
            said.append((at, int(pattern(m[0], m[1]))))
            at += t[-1] + GAP
    return ev, said, at


def run(name, ev, stages, ring=False, quiet=False, tb="tb"):
    a, b = os.path.join(OUT, name + ".in"), os.path.join(OUT, name + ".out")
    with open(a, "w") as h:
        h.writelines("%d %02x\n" % e for e in ev)
    subprocess.run([shutil.which("vvp"), os.path.join(OUT, tb), "+in=" + name + ".in", "+out=" + name + ".out", "+stages=%d" % stages] + (["+ring"] if ring else []) + (["+quiet"] if quiet else []), check=True, cwd=OUT, stdout=subprocess.DEVNULL)
    return [ln.split() for ln in open(b)]


def judge(ev, said, end, out):
    et, tt = np.array([e[0] for e in ev]), [(int(o[0]), int(o[2], 16)) for o in out if o[1] == "y"]
    good = wrong = none = again = 0
    lat = []
    yt = np.array([o[0] for o in tt])
    for (t0, want), t1 in zip(said, [s[0] for s in said[1:]] + [end]):
        part = tt[np.searchsorted(yt, t0):np.searchsorted(yt, t1)]
        seen = [(t, v) for t, v in part if v != IDLE]
        again += sum(1 for a, b in zip([IDLE] + [v for _, v in part], [v for _, v in part]) if a == IDLE and b != IDLE) > 1      # a second answer to one message
        if not seen:
            none += 1
        elif {v for _, v in seen} == {want}:
            good += 1
            i = np.searchsorted(et, t0)
            lat.append(seen[0][0] - et[i])
        else:
            wrong += 1
    return dict(messages=len(said), right=good, another_pattern=wrong, nothing=none, answered_twice=again,
                first_edge_to_answer_ns=[round(float(v) / 1000, 2) for v in np.percentile(lat, (1, 50, 99))] if lat else None)


def settled(stages):
    return (stages * GATE + GATE - TABLE - GATE) / 1000.0


def idle_noise(rng, snr, us):
    """only the idle, with noise: the comparators' edges"""
    ev, at, n = [], 1000.0, int(1000 / M.DT)
    sg = float(M.sigma(snr))
    for _ in range(us):
        z = M.noise(rng, 2, n)
        w = pattern(sg * z[0], sg * z[1])
        w[0] = w[-1] = IDLE
        k = np.flatnonzero(np.diff(w, prepend=IDLE))
        ev += [(int(at + i * M.DT * 1000), int(w[i])) for i in k]
        at += n * M.DT * 1000
    return ev


def main():
    runs = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    os.makedirs(OUT, exist_ok=True)
    for tb, skew in (("tb", 0), ("tb_uneven", SKEW)):
        subprocess.run([shutil.which("iverilog"), "-g2012", "-Ptb.GATE=%d" % GATE, "-Ptb.TABLE=%d" % TABLE, "-Ptb.SKEW=%d" % skew, "-o", os.path.join(OUT, tb),
                        os.path.join(HERE, "tb_luts.v"), os.path.join(HERE, "tb_settle.v"), os.path.join(HERE, "settle.v"), os.path.join(HERE, "quiet.v")], check=True)
    res = dict(what="simulated: gateware/fastpath/settle_check.py", gate_ps=GATE, table_ps=TABLE, grids={}, idle={})
    rng = np.random.default_rng(1)
    ok = True
    for grid, n, snrs in (("5x5", 2, (25.0, 38.0)), ("3x3", 1, (25.0,))):
        for snr in snrs:
            ev, said, end = edges(n, snr, runs, rng)
            for stages in (0, 5, 7, 9, 11, 13, 15):
                r = judge(ev, said, end, run("%s_%g_%d" % (grid, snr, stages), ev, stages))
                r["settled_for_ns"] = settled(stages) if stages else None
                res["grids"].setdefault("%s at %g dB" % (grid, snr), {})[str(stages)] = r
                print("%s, idle %g dB, %-28s: %4d messages, right %4d, another pattern %4d, nothing %d; first edge to answer %s ns" % (
                    grid, snr, "%d stages, settled for %.2f ns" % (stages, settled(stages)) if stages else "the plain table", r["messages"], r["right"], r["another_pattern"], r["nothing"], r["first_edge_to_answer_ns"]))
    # noise alone, at an idle much too weak, so that there is something to count
    ev = idle_noise(rng, 17.0, 60)
    for stages in (0, 9, 13):
        out = run("noise_%d" % stages, ev, stages)
        n_ = sum(1 for a, b in zip(out, out[1:]) if a[1] == "y" and int(a[2], 16) == IDLE and int(b[2], 16) != IDLE)
        res["idle"][str(stages)] = dict(snr_db=17.0, us=60, answers=n_)
        print("60 us of noise on an idle of 17 dB, %2d stages: %d false answers" % (stages, n_))
    ok &= res["idle"]["0"]["answers"] > 20 * max(1, res["idle"]["13"]["answers"])
    # echoes: the 3 x 3 grid with one copy at each of eight phases, without and with quiet.v
    res["echoes"] = []
    for windows, size, late in (("idle", 0.18, 9.0), ("idle", 0.28, 4.0), ("idle", 0.28, 18.0), ("message", 0.28, 9.0), ("message", 0.4, 4.0), ("message", 0.4, 18.0)):
        tot = {False: [0] * 5, True: [0] * 5}
        for ph in range(0, 360, 45):
            ev, said, end = edges(1, 38.0, 2, rng, echo=(size, ph, late, windows))
            for q in (False, True):
                r = judge(ev, said, end, run("echo_%s_%g_%g_%d_%d" % (windows, size, late, ph, q), ev, 11, quiet=q))
                tot[q] = [a + b for a, b in zip(tot[q], (r["messages"], r["right"], r["another_pattern"], r["nothing"], r["answered_twice"]))]
        res["echoes"].append(dict(windows_set_on=windows, echo_db=round(20 * np.log10(size), 1), ns_late=late, **{k: dict(zip(("messages", "right", "another_pattern", "nothing", "answered_twice"), v))
                                                                                                                 for k, v in (("without_quiet", tot[False]), ("with_quiet", tot[True]))}))
        print("3x3 at 38 dB, windows set on the %-7s, an echo of %.0f dB, %4.1f ns late: of %d messages %d were answered twice, %d showed another pattern; with quiet.v %d and %d" % (
            windows, 20 * np.log10(size), late, tot[False][0], tot[False][4], tot[False][2], tot[True][4], tot[True][2]))
        ok &= tot[True][4] == 0 and tot[True][3] == 0 and (windows == "idle" or tot[True][1] == tot[True][0])
    ok &= any(e["without_quiet"]["answered_twice"] for e in res["echoes"] if e["windows_set_on"] == "message")           # there was something to cure
    # quiet.v alone: when its silence begins after go, and how long it lasts
    subprocess.run([shutil.which("iverilog"), "-g2012", "-o", os.path.join(OUT, "tb_quiet"), os.path.join(HERE, "tb_quiet.v"), os.path.join(HERE, "quiet.v")], check=True)
    a, b, l0, l1 = (float(x) for x in subprocess.run([shutil.which("vvp"), "-n", os.path.join(OUT, "tb_quiet")], check=True, capture_output=True, text=True).stdout.split()[:4])
    res["quiet"] = dict(answer_lasts_ns=[a, b], silence_lasts_ns=[l0, l1])
    print("quiet.v: silence begins %.1f to %.1f ns after go and lasts %.0f to %.0f ns" % (a, b, l0, l1))
    ok &= 5.0 < a and b < 18.0 and l0 == l1 == 96.0
    # the ring: its period against the stages
    per = []
    for stages in (4, 8, 16):
        o = [int(x[0]) for x in run("ring%d" % stages, [(200000, IDLE)], stages, ring=True) if x[1] == "ring"]
        per.append(float(np.mean(np.diff(o))))
    one = (per[2] - per[0]) / 12
    res["ring_period_ps"] = dict(zip(("4", "8", "16"), per))
    print("ring: periods %s ps for 4, 8 and 16 stages, so %.1f ps a stage (it is %d)" % (per, one, GATE))
    ok &= abs(one - GATE) < 1
    # a chip whose wires are not equal: one edge a turn all the same (its period then holds the whole chain), and the messages still right
    per = []
    for stages in (4, 8, 16, 24):
        o = [int(x[0]) for x in run("uring%d" % stages, [(200000, IDLE)], stages, ring=True, tb="tb_uneven") if x[1] == "ring"]
        per.append((stages, float(np.min(np.diff(o))), float(np.max(np.diff(o)))))
        ok &= per[-1][1] == per[-1][2] > stages * GATE
    ev, said, end = edges(2, 25.0, runs, rng)
    r = judge(ev, said, end, run("uneven", ev, 16, tb="tb_uneven"))
    res["uneven"] = dict(skew_ps=SKEW, ring_period_ps={str(a): b for a, b, _ in per}, messages=r)
    print("a chip whose gates hear the clear up to %d ps apart: ring %s ps for 4, 8, 16 and 24 stages; 5x5 at 25 dB, 16 stages: %d of %d messages right" % (SKEW, [round(b) for _, b, _ in per], r["right"], r["messages"]))
    ok &= r["right"] == r["messages"]
    # what must hold: the plain table shows other patterns on the 5 x 5 grid; 15 stages (1.8 ns) show none at 25 dB, 11 (1.2 ns) none at 38
    g = res["grids"]
    ok &= g["5x5 at 25 dB"]["0"]["another_pattern"] > 0.3 * g["5x5 at 25 dB"]["0"]["messages"]
    ok &= g["5x5 at 25 dB"]["15"]["right"] == g["5x5 at 25 dB"]["15"]["messages"] and g["5x5 at 38 dB"]["11"]["right"] == g["5x5 at 38 dB"]["11"]["messages"]
    json.dump(res, open(os.path.join(HERE, "settle_check.json"), "w"), indent=1)
    print("settle_check:", "PASS" if ok else "FAIL")
    return not ok


if __name__ == "__main__":
    sys.exit(main())
