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
IDLE, GAP = 0x33, 80000                                                 # the idle's pattern; ps from one message to the next
GATE, TABLE = 150, 450


def pattern(I, Q):
    """the eight comparators of a level pair (steps from the idle), thresholds at -1.5, -0.5, 0.5, 1.5 on each axis"""
    w = np.zeros(np.broadcast(I, Q).shape, int)
    for k, th in enumerate((-1.5, -0.5, 0.5, 1.5)):
        w |= (np.asarray(I) > th).astype(int) << k
        w |= (np.asarray(Q) > th).astype(int) << (4 + k)
    return w


def edges(n, snr, runs, rng, msgs=None):
    """[(ps, pattern)], [(start, the message's pattern)]: `runs` times each message of the grid of +-n steps"""
    tr = M.mean_tracks(n)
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


def run(name, ev, stages, ring=False):
    a, b = os.path.join(OUT, name + ".in"), os.path.join(OUT, name + ".out")
    with open(a, "w") as h:
        h.writelines("%d %02x\n" % e for e in ev)
    subprocess.run([shutil.which("vvp"), os.path.join(OUT, "tb"), "+in=" + name + ".in", "+out=" + name + ".out", "+stages=%d" % stages] + (["+ring"] if ring else []), check=True, cwd=OUT, stdout=subprocess.DEVNULL)
    return [ln.split() for ln in open(b)]


def judge(ev, said, end, out):
    et, tt = np.array([e[0] for e in ev]), [(int(o[0]), int(o[2], 16)) for o in out if o[1] == "y"]
    good = wrong = none = 0
    lat = []
    yt = np.array([o[0] for o in tt])
    for (t0, want), t1 in zip(said, [s[0] for s in said[1:]] + [end]):
        seen = [(t, v) for t, v in tt[np.searchsorted(yt, t0):np.searchsorted(yt, t1)] if v != IDLE]
        if not seen:
            none += 1
        elif {v for _, v in seen} == {want}:
            good += 1
            i = np.searchsorted(et, t0)
            lat.append(seen[0][0] - et[i])
        else:
            wrong += 1
    return dict(messages=len(said), right=good, another_pattern=wrong, nothing=none,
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
    subprocess.run([shutil.which("iverilog"), "-g2012", "-Ptb.GATE=%d" % GATE, "-Ptb.TABLE=%d" % TABLE, "-o", os.path.join(OUT, "tb"),
                    os.path.join(HERE, "tb_settle.v"), os.path.join(HERE, "settle.v")], check=True)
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
    # the ring: its period against the stages
    per = []
    for stages in (4, 8, 16):
        o = [int(x[0]) for x in run("ring%d" % stages, [(200000, IDLE)], stages, ring=True) if x[1] == "ring"]
        per.append(float(np.mean(np.diff(o))))
    one = (per[2] - per[0]) / 12
    res["ring_period_ps"] = dict(zip(("4", "8", "16"), per))
    print("ring: periods %s ps for 4, 8 and 16 stages, so %.1f ps a stage (it is %d)" % (per, one, GATE))
    ok &= abs(one - GATE) < 1
    # what must hold: the plain table shows other patterns on the 5 x 5 grid; 15 stages (1.8 ns) show none at 25 dB, 11 (1.2 ns) none at 38
    g = res["grids"]
    ok &= g["5x5 at 25 dB"]["0"]["another_pattern"] > 0.3 * g["5x5 at 25 dB"]["0"]["messages"]
    ok &= g["5x5 at 25 dB"]["15"]["right"] == g["5x5 at 25 dB"]["15"]["messages"] and g["5x5 at 38 dB"]["11"]["right"] == g["5x5 at 38 dB"]["11"]["messages"]
    json.dump(res, open(os.path.join(HERE, "settle_check.json"), "w"), indent=1)
    print("settle_check:", "PASS" if ok else "FAIL")
    return not ok


if __name__ == "__main__":
    sys.exit(main())
