#!/usr/bin/env python3
"""The card times itself: its transmitter's answer goes back into its own receiver, and the table answers "Q is high" with "Q low" and the other way round.
The loop rings, and half its period is the turnaround plus the way from TX to RX. What this file asks, before anybody trusts a number got that way:

  memory   does a ring's edge, which comes 12 ns after the one before, cross its threshold as late as a message's single edge does?
  noise    what one reading of 0.16 ms is worth, and does noise make edges of its own?
  offset   a threshold that is not in the middle: the rising and the falling half differ, the sum hardly
  one pair of the four toggled alone, or all four: the same delay, if their copper is equal

The chains are model.py's (linear, so an edge is a sum of steps). Writes ring.json.      ~/.local/micromamba/envs/em/bin/python sim/concept/ring.py      (half a minute)
"""
import json
import os

import numpy as np

import model as M
import readme_figures as rf

HERE = os.path.dirname(os.path.abspath(__file__))
t0, _, sq = rf.iq_steps()
t0 = np.asarray(t0, float)
STEP = np.imag(sq)                                                       # Q at the comparators for one step on Q, t from the first pair's edge at the connector
if STEP[-1] < 0:
    STEP = -STEP
END = float(STEP[t0 <= t0[0] + 26][-1])
DT = t0[1] - t0[0]


def ring(fixed, turns=60, thr=0.0, hyst=M.HYST, amp=2.0, seed=None, snr=30.0):
    """edges at the connector's transmit pins, ns. fixed: comparator, wires, FPGA: from a threshold crossed to the next edge at those pins. amp: Q goes from -amp/2 to +amp/2"""
    rng = np.random.default_rng(seed)
    s = lambda x: np.interp(x, t0, STEP / END, left=0.0, right=1.0)      # noqa: E731
    edges, up = [0.0], True
    extra = 0
    if seed is not None:
        n_all = M.noise(rng, 1, 1 << 19)[0] * float(M.sigma(snr))
    while len(edges) < turns:
        last = edges[-1]
        t = np.arange(last - 1.0, last + 14.0, 0.002)
        v = np.full(t.shape, -amp / 2)
        for k, e in enumerate(edges[-8:]):
            j = len(edges) - len(edges[-8:]) + k
            v += (amp if j % 2 == 0 else -amp) * s(t - e)
        if len(edges) > 8 and (len(edges) - 8) % 2:                      # the edges left out have summed to a full step
            v += amp
        if seed is not None:
            v = v + np.interp(t, np.arange(len(n_all)) * DT, n_all)
        lim = thr + (hyst if up else -hyst)
        hit = v > lim if up else v < lim
        hit[t < last + 0.2] = False
        k = int(np.argmax(hit))
        if not hit[k]:
            return None
        back = (v < thr - hyst if up else v > thr + hyst)
        back[:k] = False
        extra += int(back[: np.searchsorted(t, last + 11.0)].any())       # after the crossing it came back: a second edge
        edges.append(t[k] + fixed)
        up = not up
    return np.array(edges), extra


def single(amp=2.0, hyst=M.HYST):
    v = -amp / 2 + amp * STEP / END
    return float(M.crossing(t0, v, hyst))


def main():
    lat = json.load(open(os.path.join(HERE, "latency.json")))
    out = {"what": "sim/concept/ring.py: the card's own loop as a ring; simulated with the chain model, ns"}
    alone = single()
    out["edge_alone_ns"] = alone
    print("a single edge crosses after %.4f ns" % alone)
    for fixed in (5.0, 8.0, 10.0, 12.0):
        e, x = ring(fixed)
        half = np.diff(e)[-20:]
        out["fixed %g" % fixed] = dict(half_period=float(half.mean()), less_single=float(half.mean() - fixed - alone), spread=float(half.std()))
        print("fixed part %4.1f: half a period %.4f, less a single edge's %+.1f ps, spread %.2f ps" % (fixed, half.mean(), 1e3 * (half.mean() - fixed - alone), 1e3 * half.std()))
    for thr in (0.05, 0.1, 0.2, 0.4):
        e, x = ring(8.0, thr=thr)
        h = np.diff(e)[-20:]
        out["threshold off by %g" % thr] = dict(up=float(h[::2].mean()), down=float(h[1::2].mean()), mean_less_single=float(h.mean() - 8 - alone))
        print("threshold %.2f of a step off: halves %.3f and %.3f, their mean %+.1f ps" % (thr, h[::2].mean(), h[1::2].mean(), 1e3 * (h.mean() - 8 - alone)))
    for snr in (20.0, 30.0, 40.0):
        hs, xs = [], 0
        for seed in range(6):
            r = ring(8.0, turns=300, seed=seed, snr=snr)
            hs.append(np.diff(r[0])[5:]), None
            xs += r[1]
        h = np.concatenate(hs)
        per = 164e3 / (2 * h.mean())
        out["snr %g" % snr] = dict(jitter_ps=float(1e3 * h.std()), extra_edges=xs, edges=len(h), one_reading_ps=float(1e3 * h.std() / np.sqrt(2 * per)))
        print("snr %g dB: an edge's jitter %.1f ps, %d second edges in %d, the mean over 0.16 ms good to %.2f ps" % (snr, 1e3 * h.std(), xs, len(h), 1e3 * h.std() / np.sqrt(2 * per)))
    json.dump(out, open(os.path.join(HERE, "ring.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
