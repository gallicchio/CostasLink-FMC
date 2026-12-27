#!/usr/bin/env python3
"""compare_runs.py RUN1.json RUN2.json - what a correction made from the first run of run_timing.py does to the second, and whose error it is. Numbers of a board or of nothing: it makes none itself."""
import json
import sys

import numpy as np


def f(x):
    return "%.2f ps rms, %.1f at most" % (np.std(x), np.abs(x - np.mean(x)).max())


def eight(ns):
    """How late each ns of a tick leaves, from the sixteen steps 1 to 16."""
    return (ns[7:15] + np.r_[ns[15], ns[:7]]) / 2


def main():
    a, b = ({k: np.array(v, float) for k, v in json.load(open(p)).items() if k != "faults"} for p in sys.argv[1:3])
    fold = np.array([a["step%d" % k].reshape(4, 84).mean(0) for k in range(4)])
    print("the stamper against the stepped clock (step 5): second run; less the first run place by place; less the mean of the OTHER three inputs in the first run")
    for k in range(4):
        y = b["step%d" % k]
        print("  input %d: %s | %s | %s" % (k, f(y), f(y - a["step%d" % k]), f(y - np.tile(np.delete(fold, k, 0).mean(0), 4))))
    c = fold.mean(0)
    h = 2 * (np.abs(np.fft.rfft(c)) / 84) ** 2
    print("  what the four share: %.1f ps rms; %.0f %% of its square repeats every 666.7 ps, the period of the stepped clock's own oscillator (a third by chance)" % (c.std(), 100 * h[3::3].sum() / h[1:].sum()))
    for k in range(1, 4):
        r = [np.corrcoef(fold[0], np.roll(fold[k], s))[0, 1] for s in range(84)]
        s = int(np.argmax(r))
        print("  input %d is most like input 0 when moved by %.0f ps (correlation %.2f); on the line it stands %.0f ps away" % (k, (s - 84 if s > 42 else s) * 23.81, r[s], -a["pair0%d" % k][1]))
    print("the 1 ns steps at the pads (step 6): second run; less the first run's")
    for k in range(4):
        if "ns%d" % k in a:
            y = b["ns%d" % k]
            print("  pad %d: %.1f ps rms, %.1f at most | %.2f, %.1f" % (k, y.std(), np.abs(y).max(), (y - a["ns%d" % k]).std(), np.abs(y - a["ns%d" % k]).max()))
    rng, taps, ns7 = np.random.default_rng(4), np.arange(0, 512, 4), []            # step 8 as run_timing.py asks for its edges: which ns of a tick each has
    for _ in range(40):
        for i in range(8):
            rng.uniform(0, 1000)
            ns7.append((i * 2000 + int(rng.integers(0, 900))) & 7)
    e, t = b["edges"], eight(a["ns0"])
    print("edges at random times (step 8), not used for the table: second run %s; with the first run's 1 ns table of pad 0 taken off %s; with that table one ns wrong %s" % (f(e), f(e - t[ns7]), f(e - t[(np.array(ns7) + 1) & 7])))


if __name__ == "__main__":
    main()
