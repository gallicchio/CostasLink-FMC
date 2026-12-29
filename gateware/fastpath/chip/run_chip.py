#!/usr/bin/env python3
"""run_chip.py - settle.v and quiet.v on a bare ZCU102: what their gates and wires take on a real chip, against what Vivado says of the same nets.

    run_chip.py --sim                                   the same steps against tb_chip.v (needs iverilog on the PATH; a few minutes)
    run_chip.py --host petalinux@BOARD preflight        looks only, and writes down how the board was found
    run_chip.py --host petalinux@BOARD load             copies and loads build/chip/chip.bin over Linux (volatile)
    run_chip.py --host petalinux@BOARD run              the steps (about two minutes); numbers into build/chip/run_<time>.json
    run_chip.py keep                                    the last run's numbers and waveforms into measured.json, beside this file
    run_chip.py --host petalinux@BOARD back             loads the keeper's own bitstream again, if it is the file that preflight saw

With --memory: the build whose table software fills (build.tcl's "memory", all in build/chip_mem); it is loaded first, and three things more are looked at. Its numbers: measured_memory.json.

The rules for that board and what the helper on it does: gateware/timing/nocard/BOARD_TEST.md. This design drives four pins of the memory chip that Linux does not use, as that test does, and nothing on a connector. ZCU_SUDO: the board's sudo password, from the
environment only; ZCU_KEY: the login's key file. Times here are from the sequencer's step, as the scope sees them; the edge of the comparator IW2 itself is the zero."""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
OUT = os.path.join(ROOT, "build", "chip")
sys.path.insert(0, os.path.join(ROOT, "gateware", "timing", "nocard"))
import run_timing as RT                                                 # noqa: E402
from timing import Fault, Link                                          # noqa: E402

if "--memory" in sys.argv:
    OUT = os.path.join(ROOT, "build", "chip_mem")
RT.OUT, RT.FOUND = OUT, os.path.join(OUT, "board_found.json")
STEP, TICK, N = 2000.0 / 168, 4000.0, 24                                # ps: the moved clocks' step, a step of the sequencers; the chain's gates
TURN = 336                                                              # clock steps in 4 ns
IDLE, IW2 = 0x00, 0x02
NETS = {"iw2": 0, "go": 1, "y0": 2, "y1": 3, "y2": 4, "y3": 5, "mute": 6, "ruler": 7}
T = [int(x, 16) for x in re.findall(r"256'h([0-9A-F]{64})", open(os.path.join(HERE, "chip_core.v")).read())][::-1]
bit = lambda j, p: T[j] >> p & 1                                        # noqa: E731  what output j says to a pattern


class Scope:
    def __init__(self, link, sim):
        self.l, self.sim, self.at = link, sim, {"s": 0, "b": 0}
        self.k, self.every = (2, 6) if sim else (8, 1)                  # 2^k rounds a point; clock steps between points

    def asks(self, lines):
        """Many commands at once, their answers in order. Not more than the pipe holds."""
        out = []
        for a in range(0, len(lines), 60):
            part = lines[a:a + 60]
            self.l.p.stdin.write("\n".join(part) + "\n")
            self.l.p.stdin.flush()
            for _ in part:
                s = self.l.p.stdout.readline()
                if not s:
                    raise Fault("the board's program is gone")
                out.append(s.strip())
        return out

    def rd(self, a, n=1):
        return [int(x, 16) for x in self.l.ask("r %x %d" % (a, n)).split()]

    def set(self, n=0, ring=False, hush=False, over=False, loop=False):
        """n gates of delay; 0: the plain table"""
        self.asks(["w 8 %x" % (1 << (N - n) if n else 1), "w c %x" % ((n == 0) | ring << 1 | hush << 2 | over << 3 | loop << 4)])

    def play(self, a, b=None):
        """The first sequencer's 64 patterns, and what the second one turns over in them"""
        b = [0] * 64 if b is None else b
        self.asks(["w %x %x" % (0x100 + 4 * i, v) for i, v in enumerate(a)] + ["w %x %x" % (0x200 + 4 * i, v) for i, v in enumerate(b)])

    def moves(self, which, to):
        """the commands that bring a clock to a place"""
        d = to - self.at[which]
        self.at[which] = to
        return ["w 10 %x" % (abs(d) << 16 | (which == "s") | (d < 0) << 1)] + ["s %d" % (1 + abs(d) // 6)] * (1 + abs(d) // 6 if self.sim else 1) if d else []

    def move(self, which, to):
        self.asks(self.moves(which, to))
        for _ in range(100):
            if not self.rd(0x10)[0] & 1:
                break
        want = self.rd(0x14 if which == "s" else 0x18)[0]
        if (want ^ (to & 0xFFFFFFFF)) != 0:
            raise Fault("the clock did not go where it was sent: %x, %d" % (want, to))

    def wave(self, lo, hi, every=None):
        """times in ps, and how often each net was 1, for the steps lo to hi of the round"""
        ph = np.arange(0, TURN, every or self.every)
        if self.at["s"] > TURN / 2:
            ph = ph[::-1]                                               # there and back again, instead of the long way home
        cmds, n = [], 0
        for p in ph:
            m = self.moves("s", int(p)) + ["w 1c %x" % self.k] + (["s 1"] * 3 if self.sim else ["s 150"]) + ["r 10", "r %x %d" % (0x400 + 16 * lo, 4 * (hi - lo + 1))]
            cmds += m
            n = len(m)
        got, i, rows = self.asks(cmds), 0, []
        for c, g in zip(cmds, got):
            if c == "r 10" and int(g, 16) & 3:
                raise Fault("the scope was read before it was ready")
            if c[:2] == "r " and c != "r 10":
                rows.append([int(x, 16) for x in g.split()])
        w = np.array(rows, dtype=np.int64).reshape(len(ph), hi - lo + 1, 4)
        cnt = np.stack([w & 0xFFFF, w >> 16], -1).reshape(len(ph), hi - lo + 1, 8) / float(1 << self.k)
        t = np.arange(lo, hi + 1)[None, :] * TICK + ph[:, None] * STEP
        o = np.argsort(t.ravel())
        self.shift = 0
        return t.ravel()[o], {name: cnt[:, :, j].ravel()[o] for name, j in NETS.items()}


def edges(t, p):
    """[(time, +1 up or -1 down, rms width)] of a net that changes"""
    out, high = [], p > 0.5
    for i in np.flatnonzero(high[1:] != high[:-1]):
        a, b = np.searchsorted(t, t[i] - 400), np.searchsorted(t, t[i] + 400)
        up = 1 if high[i + 1] else -1
        q = p[a:b] if up > 0 else 1 - p[a:b]
        q, x = np.maximum.accumulate(q), t[a:b]                          # the share of rounds in which the edge had come
        d = np.diff(np.r_[q, 1.0])                                       # a count belongs to the middle between two points
        if d.sum() <= 0:                                                 # it was there already less than 0.4 ns before: a spike, not an edge
            out.append((float(t[i]), up, 0.0))
            continue
        m = np.r_[(x[1:] + x[:-1]) / 2, x[-1]]
        c = float((d * m).sum() / d.sum())
        out.append((c, up, float(np.sqrt(max((d * (m - c) ** 2).sum() / d.sum(), 0)))))
    return out


def edge(t, p, up=None, after=-1e9, before=1e9):
    e = [x for x in edges(t, p) if (up is None or x[1] == up) and after < x[0] < before]
    return e[0] if e else None


def pulse(base, new, a=10, n=5):
    return [new if a <= i < a + n else base for i in range(64)]


def fit(n, t):
    k, c = np.polyfit(n, t, 1)
    return float(k), float(c), float(np.std(np.asarray(t) - k * np.asarray(n) - c))


def table(s, res, say):
    """A table that software fills: empty, filled, filled with another, and written while it is read"""
    word = lambda p, turn=0: sum(bit((j + turn) % 8, p) << j for j in range(8))      # noqa: E731
    fill = lambda f: s.asks(["w %x %x" % (0x800 + 4 * p, f(p)) for p in range(256)])  # noqa: E731

    def says(f):
        """how many of the 4 x 256 entries that the scope can see are right, at the best of eight moments of a step"""
        seen = []
        for q in range(4):
            s.play([64 * q + i for i in range(64)])
            seen.append(np.concatenate([np.stack([s.wave(a, a + 31, TURN // 8)[1]["y%d" % j].reshape(32, -1) for j in range(4)], -1) for a in (0, 32)]))
        want = np.array([[[f(64 * q + i) >> j & 1 for j in range(4)] for i in range(64)] for q in range(4)])
        return max(int((np.roll(np.stack(seen)[:, :, m], -late, axis=1) == want).sum()) for m in range(seen[0].shape[1]) for late in range(4))

    s.set(0)
    empty = says(lambda p: 0)
    got = [empty if empty == 1024 else None]                             # not empty: an earlier run has filled it, and only a fresh load empties it
    for turn in (4, 0):                                                  # outputs 4 to 7 of the table are seen on the first four nets once, too
        fill(lambda p: word(p, turn))
        got.append(says(lambda p: word(p, turn)))
    res["filled"] = dict(entries=1024, empty_right=got[0], first_right=got[1], second_right=got[2])
    say("1b a table that software fills: %s; of 1024 entries %d right when filled, %d when filled with another" % ("empty at first" if got[0] else "filled by an earlier run", *got[1:]))
    # written while it is read: one pattern stands, and all others are turned over and back
    p, k = 0x37, 4 if s.sim else 11
    s.play([p] * 64)
    moved = {}
    for own in (False, True):
        others = [p] if own else [x for x in range(256) if x != p]
        n, bad, at = 0, 0, 0
        for ph in range(0, TURN, 56 if s.sim else 3):
            w = []
            for _ in range(4 if s.sim else 29):
                x = others[at % len(others)]
                w += ["w %x %x" % (0x800 + 4 * x, word(x) ^ 0xFF), "w %x %x" % (0x800 + 4 * x, word(x))]
                at += 1
            cmds = s.moves("s", ph) + ["w 1c %x" % k] + w + (["s 1"] * 8 if s.sim else ["s 700"]) + ["r 10"] + ["r %x 64" % a for a in (0x400, 0x500, 0x600, 0x700)]
            got = s.asks(cmds)
            if int(got[-5], 16) & 3:
                raise Fault("the scope was read before it was ready")
            v = np.array([int(x, 16) for g in got[-4:] for x in g.split()]).reshape(64, 4)
            for j, c in enumerate((v[:, 1] & 0xFFFF, v[:, 1] >> 16, v[:, 2] & 0xFFFF, v[:, 2] >> 16)):
                bad += int((c if bit(j, p) == 0 else (1 << k) - c).sum())
            n += len(w)
        moved["its own entry" if own else "the others"] = dict(writes=n, looks_that_saw_it=bad)
    s.move("s", 0)
    res["written_while_read"] = moved
    say("1c one entry stands and is read: %d writes to the others moved it in %d looks; %d to itself in %d" % (*moved["the others"].values(), *moved["its own entry"].values()))


def steps(s, res):
    say = lambda *a: print(*a, flush=True)                              # noqa: E731
    name = s.rd(0, 2)
    st = s.rd(0x10)[0]
    if name[0] != 0x54494D45 or name[1] not in (0x5345544C, 0x5345544D) or (name[1] == 0x5345544D) != ("--memory" in sys.argv) or st >> 2 != 7 or st & 3:
        raise Fault("not this design, or a clock is not locked: %s %x" % (name, st))
    s.at = {w: (lambda v: v - (1 << 32) if v >> 31 else v)(s.rd(a)[0]) for w, a in (("s", 0x14), ("b", 0x18))}
    s.move("s", 0), s.move("b", 0)
    say("1  the design answers, three MMCMs locked, both moved clocks at their start")

    if name[1] == 0x5345544D:
        table(s, res, say)

    # 2: the comparator's net itself, the ruler, and the plain table
    pats = {}
    for j in range(4):
        pats.setdefault(next(p for p in range(256) if bit(j, p) != bit(j, p ^ IW2) and all(bit(i, p) != bit(i, p ^ IW2) for i in range(4))
                             ) if any(all(bit(i, p) != bit(i, p ^ IW2) for i in range(4)) for p in range(256)) else next(p for p in range(256) if bit(j, p) != bit(j, p ^ IW2)), []).append(j)
    plain = {}
    for p, js in pats.items():
        s.set(0), s.play(pulse(p, p ^ IW2))
        t, w = s.wave(8, 22)
        e0 = [edge(t, w["iw2"])] + [edge(t, w["iw2"], after=edge(t, w["iw2"])[0] + 5000)]
        for net in ["ruler"] + ["y%d" % j for j in js]:
            e = [edge(t, w[net], after=e0[0][0] - 500), None]
            e[1] = edge(t, w[net], after=e[0][0] + 5000)
            plain[net] = [round(e[i][0] - e0[i][0], 1) for i in (0, 1)]
    res["plain_ps"], res["edge_rms_ps"], res["message_ps"] = plain, round(e0[0][2], 1), round(e0[1][0] - e0[0][0], 1)
    zero = e0[0][0]
    say("2  after the comparator's net: " + "; ".join("%s %.0f and %.0f ps" % (k, *v) for k, v in plain.items()) + ".  One edge: %.0f ps rms; 20 ns measured as %.1f ps" % (res["edge_rms_ps"], res["message_ps"]))

    # 2b: the same net out of two pins and back in: an output buffer, its pin, an input buffer, and the way there and back
    s.set(0, loop=True)
    t, w = s.wave(8, 22)
    e0 = [edge(t, w["iw2"])] + [edge(t, w["iw2"], after=edge(t, w["iw2"])[0] + 5000)]
    for net, name in (("mute", "a0"), ("ruler", "a1")):
        e = [edge(t, w[net], after=e0[0][0] - 500), None]
        e[1] = edge(t, w[net], after=e[0][0] + 5000)
        plain[name] = [round(e[i][0] - e0[i][0], 1) for i in (0, 1)]
    say("2b out of a pin and back in: %.0f and %.0f ps; %.0f and %.0f ps" % (*plain["a0"], *plain["a1"]))

    # 3: the chain, gate by gate
    s.play(pulse(IDLE, IDLE ^ IW2))
    ns = [4, 8, 16, 24] if s.sim else list(range(1, N + 1))
    up, down, ans = [], [], {j: [] for j in range(4) if bit(j, IDLE) != bit(j, IDLE ^ IW2)}
    for n in ns:
        s.set(n)
        t, w = s.wave(8, 18)
        z = edge(t, w["iw2"])
        g = edge(t, w["go"], 1)
        up.append(g[0] - z[0]), down.append(edge(t, w["go"], -1)[0] - edge(t, w["iw2"], after=z[0] + 5000)[0])
        for j in ans:
            e = edge(t, w["y%d" % j], after=z[0] - 500)                  # none: go came before the table had its answer, and what is held is still the idle's
            ans[j].append(e[0] - z[0] if e else np.nan)
    k, c, r = fit(ns, up)
    res["chain"] = dict(gates=ns, go_ps=np.round(up, 1).tolist(), clears_ps=np.round(down, 1).tolist(), answer_ps={"y%d" % j: [None if np.isnan(x) else round(x, 1) for x in v] for j, v in ans.items()}, gate_ps=round(k, 2), fixed_ps=round(c, 1), off_the_line_ps=round(r, 1))
    say("3  a gate of the chain: %.1f ps (go comes %.0f ps + that times the gates, %.0f ps rms off that line); it clears within %.0f to %.0f ps" % (k, c, r, min(down), max(down)))

    # 4: the ring, which is how the card will measure the same thing
    ring, nr = [], [8, 16] if s.sim else list(range(10, N + 1, 2))
    s.play([IDLE] * 64)
    clocks = 1 << (10 if s.sim else 20)
    for n in nr:
        s.set(n, ring=True)
        s.l.ask("w 20 1")
        for _ in range(40 if s.sim else 1):
            s.l.ask("s 12000")
        v = s.rd(0x20)[0]
        if v >> 31:
            raise Fault("the ring's counter still runs")
        ring.append(clocks * 10000.0 / v)
    k2, c2, r2 = fit(nr, ring)
    res["ring"] = dict(gates=nr, period_ps=np.round(ring, 1).tolist(), gate_ps=round(k2, 2), fixed_ps=round(c2, 1), off_the_line_ps=round(r2, 1))
    res["ring"]["less_the_scopes_ps"] = [round(p - up[ns.index(n)], 1) if n in ns else None for n, p in zip(nr, ring)]     # one and the same number, if the counter sees one edge a turn
    say("4  the ring's word for a gate: %.1f ps, %+.1f %% against the scope's" % (k2, 100 * (k2 / k - 1)))
    s.set(0)

    # where the second sequencer's clock stands against the first's: the same net moved by each
    s.play(pulse(IDLE, IDLE ^ IW2))
    t, w = s.wave(8, 12)
    za = edge(t, w["iw2"])[0]
    s.play([IDLE] * 64, pulse(0, IW2))
    t, w = s.wave(8, 12)
    zb = edge(t, w["iw2"])[0]
    res["second_later_ps"] = round(zb - za, 1)

    # 5: a pattern on the way that is wrong: one threshold crossed, the second D later. An output that says the same to the idle and to the message, and another thing on the way
    a, b, j = next((a, b, j) for a in (4, 2, 32, 64) for b in range(8) if 1 << b != a for j in range(4) if bit(j, IDLE) == bit(j, IDLE ^ a ^ 1 << b) != bit(j, IDLE ^ a))
    s.play(pulse(IDLE, IDLE ^ a, 10, 5), pulse(0, 1 << b, 10, 5))
    say("   (the wrong pattern: %02x between %02x and %02x, seen on y%d)" % (IDLE ^ a, IDLE, IDLE ^ a ^ 1 << b, j))
    gaps, tries = {}, [0, 6, 12] if s.sim else [0, 4, 6, 8, 10, 12, 16]
    base = bit(j, IDLE)
    for n in tries:
        s.set(n)
        row = []
        for D in ((300, 700, 1500) if s.sim else range(100, 2501, 100)):
            s.move("b", int(round((D - (zb - za)) / STEP)))
            t, w = s.wave(9, 13, 6 if s.sim else 3)
            bad = float((w["y%d" % j] if base == 0 else 1 - w["y%d" % j])[t < zero + 12000].max())
            row.append((D, bad))
        gaps[n] = [d for d, x in row if x > 0.01]
    res["wrong_pattern"] = dict(first=IDLE ^ a, message=IDLE ^ a ^ 1 << b, net="y%d" % j, shown_at_ps={str(n): v for n, v in gaps.items()})
    for n, v in gaps.items():
        say("5  %-9s a wrong pattern on the way shows if it lasts %s" % ("plain:" if n == 0 else "%d gates:" % n, "%d ps or more" % min(v) if v else "more than was tried"))

    # 6: a peak of noise: away from the idle and back
    s.play(pulse(IDLE, IDLE ^ 4, 10, 5), pulse(0, 4, 10, 5))
    peaks = {}
    for n in ([6] if s.sim else [4, 8, 12, 16]):
        s.set(n)
        seen = []
        for D in ((400, 1400) if s.sim else range(100, 3001, 50)):
            s.move("b", int(round((D - (zb - za)) / STEP)))
            t, w = s.wave(9, 13, 6 if s.sim else 3)
            if float(w["go"][t < zero + 9000].max()) > 0.01:
                seen.append(D)
        peaks[str(n)] = min(seen) if seen else None
    res["peak_let_through_ps"] = peaks
    say("6  a peak of noise gets through from: " + ", ".join("%s ps with %s gates" % (v, n) for n, v in peaks.items()))
    s.move("b", 0)

    # 6b: away, back at the idle for a moment, away again. The chain waits longer than either half, so it may answer only if the moment did not clear all of it
    n = N
    s.set(n)
    s.play([IDLE ^ 4 if i == 10 else IDLE for i in range(64)])
    alone = float(s.wave(9, 16, 6 if s.sim else 3)[1]["go"].max())
    if alone > 0.004:                                                   # the chain is shorter from this comparator than from IW2
        res["break_that_clears_ps"] = "not asked: 4 ns alone get through %d gates" % n
        say("6b not asked: 4 ns away from the idle get through all %d gates here" % n)
    elif up[-1] > 4060:                                                 # one half alone, 4 ns, does not get through
        s.play([IDLE ^ 4 if i == 10 else IDLE for i in range(64)], [4 if i == 11 else 0 for i in range(64)])
        cleared = []
        for D in list(range(20, 301, 20)) + list(range(350, 1501, 50)):
            s.move("b", int(round((D - (zb - za)) / STEP)))
            t, w = s.wave(9, 16, 3)
            if float(w["go"].max()) < 0.004:
                cleared.append(D)
            elif cleared:
                cleared = []                                            # the shortest from which every longer one clears it
        res["break_that_clears_ps"] = min(cleared) if cleared else None
        say("6b back at the idle for %s ps or more clears the chain of %d gates" % (min(cleared) if cleared else "more than was tried", n))
        s.move("b", 0)

    # 7: silence after an answer. A message of 20 ns, 4 ns of idle, a ghost of 12 ns
    msg, gh = IDLE ^ IW2, IDLE ^ 4
    s.play([msg if 10 <= i < 15 else gh if 16 <= i < 19 else IDLE for i in range(64)])
    hush = {}
    for on in (False, True):
        s.set(8, hush=on)
        t, w = s.wave(8, 45, 12 if s.sim else 2)
        j = next(j for j in range(4) if bit(j, IDLE) != bit(j, msg))
        g = [e for e in edges(t, w["go"]) if e[1] > 0]
        e = edges(t, w["y%d" % j])
        hush[on] = dict(go_rises=len(g), answers=[round((e[i + 1][0] - e[i][0]) / 1000, 2) for i in range(0, len(e) - 1, 2)])
        # any output that differs from the idle's after the message's own end
        late = t > zero + 21500 + 1500
        hush[on]["said_after_the_message"] = bool(max(float((w["y%d" % i] if bit(i, IDLE) == 0 else 1 - w["y%d" % i])[late].max()) for i in range(4)) > 0.01)
        if on:
            m = [q for q in edges(t, w["mute"])]
            hush[on]["silent_from_ns"], hush[on]["silent_to_ns"] = round((m[0][0] - g[0][0]) / 1000, 2), round((m[1][0] - g[0][0]) / 1000, 2) if len(m) > 1 else None
    res["silence"] = {"off": hush[False], "on": hush[True]}
    say("7  a ghost 4 ns after the message: without quiet.v it is %s; with it %s, silent from %.1f ns after go" % ("answered" if hush[False]["said_after_the_message"] else "not answered",
                                                                                                                 "answered" if hush[True]["said_after_the_message"] else "not answered", hush[True]["silent_from_ns"]))
    # 8: waveforms to look at and to draw: a message whose second threshold comes 0.7 ns after the first, on an output that ought to say the same as at the idle; and one that is answered
    b, j = next((b, j) for b in (0, 2, 3, 4, 5, 6, 7) for j in range(4) if bit(j, IDLE) == bit(j, IDLE ^ IW2 ^ 1 << b) != bit(j, IDLE ^ IW2))
    j2 = next(i for i in range(4) if bit(i, IDLE) != bit(i, IDLE ^ IW2 ^ 1 << b))
    s.play(pulse(IDLE, IDLE ^ IW2, 10, 5), pulse(0, 1 << b, 10, 5))
    s.move("b", int(round((700 - (zb - za)) / STEP)))
    keep = {"net_that_stays": j, "net_that_answers": j2}
    for n in (0, 12):
        s.set(n)
        t, w = s.wave(8, 17)
        keep["t_ps"] = t - zero
        for net, j_ in (("iw2", None), ("go", None), ("stays", j), ("answers", j2)):
            v = w[net if j_ is None else "y%d" % j_]
            keep["%s_%d" % (net, n)] = v if j_ is None or bit(j_, IDLE) == 0 else 1 - v
    np.savez_compressed(os.path.join(OUT, "waves_sim.npz" if s.sim else "waves.npz"), **keep)
    say("8  waveforms saved: comparator IW2, then the other one (bit %d) 0.7 ns later; y%d ought to stay, y%d to answer" % (b, j, j2))
    s.set(0), s.play([IDLE] * 64), s.move("b", 0), s.move("s", 0)
    return res


def vivado():
    """What Vivado says of each net: a function (net, gates), corner -> ps after the comparator's own net, so that the register, the clock and the first gate fall out. 0: slow, 4: fast"""
    v, p = {}, os.path.join(OUT, "delays.txt")
    if not os.path.exists(p):
        return v, None
    for ln in open(p):
        if ln[0] != "#":
            q = ln.split()
            if "none" not in q:                                          # a pin's way is given in two halves, out and in: their sum
                v[(q[0], int(q[1]))] = [float(x) * 1000 for x in q[2:]]
    ref = v[("iw2", 0)]
    # a net's way less the comparator net's, and less the scope clock's own later or earlier arrival there
    return v, lambda key, i: (v[key][i] - ref[i]) - (v[key][i + 1] - ref[i + 1])


def against(res):
    """The measured delays beside Vivado's for the same nets"""
    v, way = vivado()
    if not v:
        return
    res["chain"]["vivado_slow_ps"], res["chain"]["vivado_fast_ps"] = ([round(way(("go", q), i), 1) for q in res["chain"]["gates"]] for i in (0, 4))
    rows = []
    for net, m in res["plain_ps"].items():
        if (net, 0) not in v:
            continue
        rows.append((net + (", the table" if net[0] == "y" else ", out of a pin and in" if net[0] == "a" else ", mostly wire"), float(np.mean(m)), way((net, 0), 0), way((net, 0), 4)))
    n = res["chain"]["gates"]
    for i in (0, len(n) // 2, -1):
        if ("go", n[i]) in v:
            rows.append(("go, %d gates" % n[i], res["chain"]["go_ps"][i], way(("go", n[i]), 0), way(("go", n[i]), 4)))
    ks, kf = fit(n, [way(("go", q), 0) for q in n])[0], fit(n, [way(("go", q), 4) for q in n])[0]
    rows.append(("one gate of the chain", res["chain"]["gate_ps"], ks, kf))
    print("\nmeasured against Vivado, ps      measured  slow corner  fast corner  measured/slow")
    res["against_vivado"] = []
    for name, m, a, b in rows:
        print("  %-28s %9.1f %12.1f %12.1f %12.2f" % (name, m, a, b, m / a))
        res["against_vivado"].append(dict(net=name, measured_ps=round(m, 1), slow_ps=round(a, 1), fast_ps=round(b, 1), ratio=round(m / a, 3)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sim", action="store_true"), ap.add_argument("--memory", action="store_true"), ap.add_argument("--host"), ap.add_argument("what", nargs="?", default="run", choices=("preflight", "load", "run", "back", "keep"))
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    if a.what == "keep":
        last = max((f for f in os.listdir(OUT) if f.startswith("run_")), key=lambda f: os.path.getmtime(os.path.join(OUT, f)))
        res, w = json.load(open(os.path.join(OUT, last))), np.load(os.path.join(OUT, "waves.npz"))
        use = (w["t_ps"] > -1000) & (w["t_ps"] < 5000)
        against(res)
        res["what"] = "measured on a ZCU102 (XCZU9EG-2) at about 30 C by gateware/fastpath/chip/run_chip.py"
        res["waves"] = {k: (np.round(w[k][use], 1 if k == "t_ps" else 4).tolist() if w[k].ndim else int(w[k])) for k in w.files}
        json.dump(res, open(os.path.join(HERE, "measured_memory.json" if a.memory else "measured.json"), "w"), indent=1)
        print("kept:", last, res["when"], int(use.sum()), "points a net")
        return 0
    if a.sim:
        subprocess.run([shutil.which("iverilog"), "-g2012", "-s", "tb", "-Ptb.MEM=%d" % a.memory, "-o", os.path.join(OUT, "tb"), "tb_chip.v", "chip_core.v", "../settle.v", "../quiet.v", "../answers.v", "../../bringup/rtl/axil_regs.v"], cwd=HERE, check=True)
        link = Link([shutil.which("vvp"), "-n", os.path.join(OUT, "tb")])
        res = steps(Scope(link, True), {})
        link.close()
        json.dump(res, open(os.path.join(OUT, "sim.json"), "w"), indent=1)
        ok = abs(res["chain"]["gate_ps"] - 130) < 3 and abs(res["ring"]["gate_ps"] - 130) < 3 and np.ptp([x for x in res["ring"]["less_the_scopes_ps"] if x is not None] or [0]) < 72 and abs(res["plain_ps"]["ruler"][0] - 1200) < 60 and not res["silence"]["on"]["said_after_the_message"] and res["silence"]["off"]["said_after_the_message"]
        print("run_chip --sim: %s (the simulated gate is 130 ps, the ruler 1200)" % ("PASS" if ok else "FAIL"))
        return not ok
    if not a.host:
        ap.error("--host or --sim")
    shutil.copy(os.path.join(ROOT, "build", "zcu102_timing", "timing_io"), OUT)
    if a.what == "preflight":
        RT.preflight(a.host)
        json.dump(RT.look(a.host, RT.KEEPERS), open(RT.FOUND, "w"), indent=1)
        print(open(RT.FOUND).read())
    elif a.what == "load":
        if not os.path.exists(RT.FOUND):
            raise SystemExit("preflight first")
        RT.put(a.host, "chip.bin")
    elif a.what == "back":
        return RT.back(a.host, RT.KEEPERS)
    else:
        link = RT.Board(a.host)
        res = {"when": time.strftime("%Y-%m-%d %H:%M:%S"), "warmth": RT.ssh(a.host, "for f in /sys/bus/iio/devices/iio:device*/in_temp*_input /sys/class/hwmon/hwmon*/temp*_input; do [ -r $f ] && echo $f $(cat $f); done", check=False)}
        try:
            steps(Scope(link, False), res)
        finally:
            link.close()
        p = os.path.join(OUT, "run_%s.json" % time.strftime("%Y-%m-%d_%H%M%S"))
        json.dump(res, open(p, "w"), indent=1)
        against(res)
        json.dump(res, open(p, "w"), indent=1)
        print("wrote", os.path.relpath(p, ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
