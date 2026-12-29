#!/usr/bin/env python3
"""everything.py: all the faults at once. Every other study in this folder takes one thing, or adds up what each takes. Here random boards carry all of them together, and the answer is read behind the gates.

    OMP_NUM_THREADS=1 ~/.local/micromamba/envs/em/bin/python sim/concept/everything.py [boards]      needs iverilog on the PATH; about two minutes in four processes

A made-up board and link, new for each of the boards:
  the parts      unequal pairs, both mixers' angles and sizes, the amplifier's squeeze, the leak 10 C after its trim (points.py)
  the chain      the edges and the ringing of the board as laid (model.py)
  the air        one copy of the message, 0.5 to 30 ns late, at any phase (over_the_air.py); the loops set the idle with its copy. Or, where a carrier stands in the copy's place, no made-up copy: the lab's two grid antennas as they
                 were measured (measured_air.py), each board at a carrier of its own within 30 MHz of that one
  the station    its own transmitter, which idles, and answers 13 ns after each message with a message of its own, any of the grid (own_transmitter.py)
  the trembling  1.17 degrees rms, new for each message; the link's thermal noise
  the thresholds half way between the received messages, each off by its own error (sim/circuit/baseband_mc.py). settled: the messages held until they rest, as clfmc.py windows does it. taken: the points as they stand
                 when the timer ends, still overshooting; for that the thresholds are swept while messages come in, and judged by the answers. idle: by the drawing
Then the eight comparators' edges go through settle.v (settled for 1.2 ns, or as the case says) and quiet.v in simulated gates, as in gateware/fastpath/settle_check.py, and what comes out is judged: right is the message's own answer once,
and nothing else between two idles. Time: from the message's first movement at the comparators' input to the answer at the gates' output; it says how much the answer's moment wanders, not the whole 11.9 ns.
The last two rows are there to see that the test can fail. Writes everything.json. Simulated, nothing measured."""
import json
import math
import multiprocessing
import os
import sys

import numpy as np

import model as M
import own_transmitter as OT
import points as P

sys.path.insert(0, os.path.join(M.ROOT, "gateware", "fastpath"))
import settle_check as SC                                               # noqa: E402

t, f = M.S["t"], M.S["f"]
STAGES, ANSWER_AFTER, ANSWER_LASTS = 11, 13.0, 16.0
CASES = [                                                               # grid, metres, dB between TX and RX, MHz between the carriers, the copy in dB, C since the trim, thresholds, the least share that must come out right, the settling delay's stages if not STAGES
    # every fault at the limit that its own study gave it: the isolation of own_transmitter.json with what the own messages' edges add, the copy of over_the_air.py, 10 C since the trim
    ("3x3", 300, 61, 500, -15, 10, "settled", 1.0),
    ("3x3", 1000, 76, 500, -15, 10, "settled", 1.0),
    ("3x3", 1000, 65, 900, -15, 10, "settled", 1.0),
    ("5x5", 300, 56, 900, -22, 10, "settled", 0.997),
    ("5x5", 1000, 77, 900, -22, 10, "settled", 0.997),
    ("5x5", 1000, 77, 900, -22, 10, "taken", 0.999),
    # 3 dB more between TX and RX, and a copy 2 dB weaker
    ("3x3", 300, 64, 500, -17, 10, "settled", 1.0),
    ("5x5", 1000, 80, 900, -24, 10, "settled", 0.999),
    ("5x5", 1000, 80, 900, -24, 10, "taken", 0.999),
    # the measured antennas in place of the made-up copy, at the level of 1 km between dishes of 24 dBi (0.5 to 0.65 km between these)
    ("3x3", 1000, 76, 500, "5.25 GHz", 10, "settled", 1.0),
    ("3x3", 1000, 76, 500, "5.75 GHz", 10, "settled", 1.0),
    ("5x5", 1000, 88, 500, "5.25 GHz", 10, "taken", 0.997),
    ("5x5", 1000, 88, 500, "5.75 GHz", 10, "taken", 0.97),               # too short a wait for these antennas
    ("5x5", 1000, 88, 500, "5.25 GHz", 10, "taken", 0.999, 14),
    ("5x5", 1000, 88, 500, "5.75 GHz", 10, "taken", 0.997, 14),
    # beyond the limits: the test can fail
    ("3x3", 1000, 61, 500, -15, 10, "settled", None),
    ("5x5", 1000, 77, 900, -12, 20, "idle", None)]


def antennas(fc):
    """the measured pair of antennas, alone, round a carrier: its response at the simulation's own frequencies, the idle's size and angle taken out"""
    import measured_air as MA
    d = {k: v.astype(complex) if k != "f" else v for k, v in np.load(MA.DATA).items()}
    g, h = d["f"], d["link"] / (d["cable_a"] * d["cable_b"])
    h = MA.gated(g, MA.turned(g, h, MA.arrival(g, h)), -4.0, 6.0)
    at = lambda x: np.interp(x, g, h.real, left=0, right=0) + 1j * np.interp(x, g, h.imag, left=0, right=0)      # noqa: E731
    return lambda dfc: at(fc + dfc + f) / at(fc + dfc)


def own_tracks(n, split):
    """{message: the own transmitter at the own comparators, complex, in its own steps}: it idles, and sends the message from ANSWER_AFTER on"""
    tilt = np.exp(2j * np.pi * split * 1e-9 * t)
    h = M.BB.receive(f) / M.BB.receive(0.0)
    tx = M.BB.transmit(f) * M.S["h_rf"] / M.BB.transmit(0.0) / M.S["h_rf"][0]
    out = {}
    for i, j in M.messages(n):
        u = ((t >= ANSWER_AFTER) & (t < ANSWER_AFTER + ANSWER_LASTS)) * (i + 1j * j)
        out[(i, j)] = np.fft.ifft(np.fft.fft((M.A + np.fft.ifft(np.fft.fft(u) * tx)) * tilt) * h)
    return out


def case(rng, boards, grid, metres, iso, split, copy, dT, how):
    G, n = P.Grid(grid), M.GRIDS[grid]
    peak = OT.PEAK + 2 * OT.DISH - OT.ALLOW - OT.fspl(metres)
    snr = P.SNR_CORNER_1KM - 20 * math.log10(metres / 1000.0)
    sg = float(M.sigma(snr - M.corner_over_idle_db(n)))
    ratio = 10 ** ((OT.PEAK - iso - peak) / 20)                         # the own steps over the wanted ones, at the RX jack
    own, tr = own_tracks(n, split * 1e6), M.mean_tracks(n)
    z = G.received(rng, boards, set(P.STATIC) | {"leak"}, dT)            # settled, without the ringing: that comes with the tracks
    nominal = G.ij[:, 0] + 1j * G.ij[:, 1]
    step_ps, ev, said, at, close = (t - t[0]) * 1000.0, [], [], 1000.0, []
    air = antennas(float(copy.split()[0]) * 1e9) if isinstance(copy, str) else None
    for b in range(boards):
        c, late = (0.0 if air else 10 ** (copy / 20) * np.exp(2j * np.pi * rng.random())), rng.uniform(0.5, 30.0)
        if air:
            H = air(rng.uniform(-30e6, 30e6))
        seen = z[b] + 0                                                 # the points without their copy, less the idle: the thresholds stand on messages as they first arrive
        if how == "taken":
            seen = seen + G.ring                                        # where the point is when the timer ends, not where it comes to rest
        if air and how == "taken":                                      # the same points through the antennas, at the moment when the timer ends
            for m, (msg, want) in enumerate(zip(G.ms, nominal)):
                if m:
                    v = M.A + z[b, 0] + (tr[msg][0] + 1j * tr[msg][1]) / want * (z[b, m] - z[b, 0])
                    v = np.fft.ifft(np.fft.fft(v) * H) - M.A
                    k = int(np.argmax(np.maximum(np.abs(v.real), np.abs(v.imag)) > 0.5))
                    seen[m] = v[min(k + int(1.3 / M.DT), len(v) - 1)]
        seen = (M.A + seen + c * (M.A + z[b, 0])) / (1 + c) - M.A
        th = np.zeros((2, 4))
        for ax, x in enumerate((seen.real, seen.imag)):
            for k, e in enumerate((-1.5, -0.5, 0.5, 1.5)):
                lo, hi = x[G.ij[:, ax] == e - 0.5], x[G.ij[:, ax] == e + 0.5]
                th[ax, k] = (lo.mean() + hi.mean()) / 2 if how != "idle" and len(lo) and len(hi) else e
                th[ax, k] += rng.normal(0, 0.016 if n == 1 else 0.028)
                if n == 1 and abs(e) > 1:
                    th[ax, k] = 9.0 * e                                 # the 3 x 3 grid's table does not ask the outer comparators
        for m, (msg, want) in enumerate(zip(G.ms, nominal)):
            if m == 0:
                continue
            d = (tr[msg][0] + 1j * tr[msg][1]) / want * (z[b, m] - z[b, 0])
            x = (M.A + z[b, 0] + d) * np.exp(1j * math.radians(rng.normal(0, P.PHASE_DEG)))
            if air:
                x = np.fft.ifft(np.fft.fft(x) * H)
            x = (x + c * (np.interp(t - late, t, x.real) + 1j * np.interp(t - late, t, x.imag))) / (1 + c) - M.A
            mine = own[M.messages(n)[rng.integers(len(own))]] * ratio * np.exp(2j * np.pi * rng.random())
            x = x + mine + sg * (lambda q: q[0] + 1j * q[1])(M.noise(rng, 2))
            w = np.zeros(len(t), int)
            for k in range(4):
                for v, at_ in ((x.real, k), (x.imag, 4 + k)):           # 1 and 2 watch the negative legs: high below (settle_check.pattern)
                    w |= (v < th[at_ // 4, k] if k < 2 else v > th[at_ // 4, k]).astype(int) << at_
            w[0] = SC.IDLE
            k = np.flatnonzero(np.diff(w, prepend=SC.IDLE))
            ev += [(int(at + step_ps[i]), int(w[i])) for i in k]
            if w[-1] != SC.IDLE:
                ev.append((int(at + step_ps[-1]) + 1, SC.IDLE))
            said.append((at, int(SC.pattern(msg[0], msg[1]))))
            at += step_ps[-1] + SC.GAP
    return ev, said, at, dict(own_wave_steps=round(float(ratio * max(np.abs(v).max() for v in own.values())), 3), noise_rms_steps=round(sg, 3))


def one(job):
    k, boards = job
    grid, metres, iso, split, copy, dT, how, must, stages = (*CASES[k], STAGES)[:9]
    rng = np.random.default_rng(100 + k)
    nb = boards * (3 if grid == "3x3" else 1)                           # it has a third of the messages
    ev, said, end, more = case(rng, nb, grid, metres, iso, split, copy, dT, how)
    out = SC.run("all_%d" % k, ev, stages, quiet=True, tb="tb_all")
    r = SC.judge(ev, said, end, out)
    ys = [(int(o[0]), int(o[2], 16)) for o in out if o[1] == "y"]
    yt, base = np.array([q[0] for q in ys]), M.crossing(t, M.mean_tracks(1)[(1, 0)][0], 0.05)
    first = [next((ys[i][0] - t0 for i in range(np.searchsorted(yt, t0), len(ys)) if ys[i][1] != SC.IDLE), None) for t0, _ in said]
    lat = np.array([v / 1000.0 - (base - t[0]) for v in first if v is not None])
    return dict(grid=grid, metres=metres, tx_to_rx_db=iso, carriers_apart_MHz=split, copy_db=copy, C_since_trim=dT, thresholds=how, settled_for_ns=round(SC.settled(stages), 2), boards=nb, must=must, **more,
                **{q: r[q] for q in ("messages", "right", "another_pattern", "nothing", "answered_twice")}, movement_to_answer_ns=[round(float(v), 2) for v in np.percentile(lat, (1, 50, 99))])


def main():
    boards = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    os.makedirs(SC.OUT, exist_ok=True)
    SC.subprocess.run([SC.shutil.which("iverilog"), "-g2012", "-Ptb.GATE=%d" % SC.GATE, "-Ptb.TABLE=%d" % SC.TABLE, "-Ptb.SKEW=0", "-o", os.path.join(SC.OUT, "tb_all"),
                       os.path.join(SC.HERE, "tb_luts.v"), os.path.join(SC.HERE, "tb_settle.v"), os.path.join(SC.HERE, "settle.v"), os.path.join(SC.HERE, "quiet.v")], check=True)
    with multiprocessing.Pool(4) as pool:
        got = pool.map(one, [(k, boards) for k in range(len(CASES))], chunksize=1)
    ok = True
    for r in got:
        share = r["right"] / r["messages"]
        ok &= share < 0.9 if r["must"] is None else share >= r["must"]
        print("%s %4d m, TX to RX %d dB, %d MHz apart, copy %s, %d C, thresholds on %-8s, settled for %.2f ns: %d of %d right, %d twice; answer after %s ns" % (
            r["grid"], r["metres"], r["tx_to_rx_db"], r["carriers_apart_MHz"], r["copy_db"] if isinstance(r["copy_db"], str) else "%d dB" % r["copy_db"], r["C_since_trim"], r["thresholds"], r["settled_for_ns"], r["right"], r["messages"], r["answered_twice"], r["movement_to_answer_ns"]))
    res = dict(what="simulated: sim/concept/everything.py", boards=boards, settled_for_ns=SC.settled(STAGES), rows=got)
    json.dump(res, open(os.path.join(M.HERE, "everything.json"), "w"), indent=1)
    print("everything:", "PASS" if ok else "FAIL")
    return not ok


if __name__ == "__main__":
    sys.exit(main())
