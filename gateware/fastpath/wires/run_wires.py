#!/usr/bin/env python3
"""run_wires.py - how long the wires of a bare ZCU102 are, from the chip to the empty FMC connector J5: each pin hears its own echo from the open end.

    run_wires.py --sim [PIN ...]                         the same steps against tb_wires.v, where each length is known (needs iverilog on the PATH; a minute a pin)
    run_wires.py --host petalinux@BOARD preflight        looks only, and writes down how the board was found
    run_wires.py --host petalinux@BOARD listen           before anything drives: every pin has to follow the weak pull-ups, then the weak pull-downs
    run_wires.py --host petalinux@BOARD run [PIN ...]    measures; the numbers go to build/wires/run_<time>.json
    run_wires.py --host petalinux@BOARD back             loads the keeper's own bitstream again, if it is the file that preflight saw
    run_wires.py fit [FILE]                              the lengths, from a run's numbers (no board needed); keep: writes measured.json beside this file

The rules for that board: gateware/timing/nocard/BOARD_TEST.md. One pin at a time drives, 1.8 V and 2 mA, into a wire that ends at a connector with nothing in it.

How it works. The driver has 112 ohm (AMD's IBIS file, HP_LVCMOS18_S_2) and the wire 50, so an edge first moves the pin by 0.55 V of 1.8: the input, which decides near 0.9, sees nothing. The wave runs to the
open end, doubles, comes back and carries the pin over. After a short low the pin has not come to rest, and the next edge carries it over at once. The difference is one way out and back; what the chip
adds on the way (buffers, wires, clocks) is the same in both and falls out."""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
OUT = os.path.join(ROOT, "build", "wires")
for d in (os.path.join(ROOT, "gateware", "timing", "nocard"), os.path.join(ROOT, "gateware", "fastpath", "chip")):
    sys.path.insert(0, d)
import run_chip as RC                                                   # noqa: E402
import run_timing as RT                                                 # noqa: E402
from timing import Fault, Link                                          # noqa: E402

RT.OUT, RT.FOUND = OUT, os.path.join(OUT, "board_found.json")
STEP, TICK, TURN = RC.STEP, RC.TICK, RC.TURN
LONG = 64.0
LOWS = (1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 5.5, 6.0, 7.0, 10.0, LONG)     # ns
FINE = tuple(np.round(np.arange(1.0, 10.1, 0.25), 2))                   # for one pin, to draw
DRIVE = dict(up=112.0, down=121.0, pin_pf=2.7, edge_ns=0.17 / 0.6)


def names():
    p = os.path.join(HERE, "pins.txt")
    if not os.path.exists(p):
        return {k: ("pin%d" % k, "", 0.0) for k in range(34)}
    return {int(q[0]): (q[1], q[2], (float(q[3]) + float(q[4])) / 2e6) for q in (ln.split() for ln in open(p))}     # name, ball, ns inside the package


class Scope(RC.Scope):
    def __init__(self, link, sim):
        RC.Scope.__init__(self, link, sim)
        self.k, self.every = (0, 6) if sim else (4, 2)

    def drive(self, pin):
        on = 0 if pin is None else 1 << pin
        self.asks(["w 8 %x" % (on & 0xFFFFFFFF), "w c %x" % (on >> 32), "w 20 %x" % (pin or 0)])

    def wave(self, lo, hi):
        ph = np.arange(0, TURN, self.every)
        if self.at["s"] > TURN / 2:
            ph = ph[::-1]
        cmds = []
        for p in ph:
            cmds += self.moves("s", int(p)) + ["w 1c %x" % self.k] + ["s 1"] + (["s 20"] if not self.sim else []) + ["r 10", "r %x %d" % (0x400 + 4 * lo, hi - lo + 1)]
        rows = []
        for c, g in zip(cmds, self.asks(cmds)):
            if c == "r 10" and int(g, 16) & 3:
                raise Fault("the scope was read before it was ready")
            if c.startswith("r 4"):
                rows.append([int(x, 16) for x in g.split()])
        w = np.array(rows, dtype=np.int64)
        t = (np.arange(lo, hi + 1)[None, :] * TICK + ph[:, None] * STEP).ravel()
        o = np.argsort(t)
        return t[o], (w & 0xFFFF).ravel()[o] / float(1 << self.k), (w >> 16).ravel()[o] / float(1 << self.k)

    def low(self, ns):
        """The signal is high, and low for so long twice a round. Returns when the signal rose (ps), and the pin's edges after the fall: [(ps after the signal's rise, +1 or -1)]"""
        A = 10
        m = int(ns // 4)
        if ns >= LONG:
            a, b = [0 if A <= i < A + 16 or 42 <= i < 58 else 1 for i in range(64)], [0] * 64
            self.play(a, b)
            lo, hi, near = A + 15, A + 20, 0
        else:
            a, b = [0 if A <= i < 42 else 1 for i in range(64)], [1 if A + m <= i < 42 + m else 0 for i in range(64)]
            self.play(a, b)
            self.move("b", int(round((ns * 1000 - m * 4000 - self.skew) / STEP)))
            lo, hi, near = A - 1, A + m + 4, None
        t, s, p = self.wave(lo, hi)
        es, ep = RC.edges(t, s), RC.edges(t, p)
        up = [e[0] for e in es if e[1] > 0]
        if not up:
            raise Fault("the signal itself does not rise")
        z = up[0]
        return z, [(round(e[0] - z, 1), e[1]) for e in ep], (t - z, s, p)

    def meet(self):
        """where the second sequencer's edge stands against the first's"""
        self.drive(None)
        self.move("b", 0)
        z = []
        for a, b in (([1 if i >= 10 else 0 for i in range(64)], [0] * 64), ([0] * 64, [1 if i >= 10 else 0 for i in range(64)])):
            self.play(a, b)
            t, s, _ = self.wave(8, 12)
            z.append([e[0] for e in RC.edges(t, s) if e[1] > 0][0])
        self.skew = z[1] - z[0]
        return self.skew


def measure(s, pins, sim):
    res = dict(lows_ns=list(LOWS), pins={})
    if s.rd(0, 2) != [0x54494D45, 0x57495245] or s.rd(0x10)[0] >> 2 != 7:
        raise Fault("not this design, or a clock is not locked")
    s.at = {w: (lambda v: v - (1 << 32) if v >> 31 else v)(s.rd(a)[0]) for w, a in (("s", 0x14), ("b", 0x18))}
    s.drive(None), s.move("s", 0)
    s.asks(["w 24 1"]), s.asks(["s 1000"] * (1 if sim else 100))
    high = s.rd(0x28)[0] | (s.rd(0x2C)[0] & 3) << 32
    if high & (1 << 34) - 1:
        raise Fault("a pin is held high from outside: %x. Nothing was driven" % high)
    print("every pin low at rest; the second sequencer %.0f ps after the first" % s.meet(), flush=True)
    N = names()
    for p in pins:
        s.drive(p)
        row, look = {}, (LOWS if not sim else (2.5, 3.5, 4.5, 5.5, LONG)) + ((FINE if N.get(p, ("",))[0] == "out_p" else ()) if not sim else ())
        keep = {}
        for w in look:
            z, e, tr = s.low(w)
            row[str(w)] = e
            if w == LONG or N.get(p, ("",))[0] == "out_p":
                keep[str(w)] = [np.round(tr[0][::2], 0).tolist(), np.round(tr[2][::2], 3).tolist()]
        s.drive(None)
        res["pins"][str(p)] = dict(name=N.get(p, ("a%d" % (p - 34), "", 0))[0], edges=row, **({"traces": keep} if N.get(p, ("",))[0] == "out_p" else {}))
        say = lambda v: "/".join("%.2f" % (x[0] / 1000) for x in v if x[1] > 0) or "none"      # noqa: E731
        print("pin %2d %-7s sees the rise, ns after it, following a low of ... ns  " % (p, res["pins"][str(p)]["name"]) + "  ".join("%g: %s" % (w, say(row[str(w)])) for w in look if w in LOWS), flush=True)
    s.play([0] * 64, [0] * 64), s.move("b", 0), s.move("s", 0)
    return res


# ---- the wire that fits
def waves(T, z, ce, low, dt=0.01, end=9.0):
    """The pin's voltage as a part of the swing, 0.01 ns a step, for a low of so many ns; and the step at which the driver begins to rise. ohm, pF, ns"""
    n0, nl, nT = int(round(30 / dt)), int(round(low / dt)), int(round(T / dt))
    n = n0 + nl + int(end / dt)
    k = np.arange(n)
    ramp = lambda q: np.clip(q * dt / DRIVE["edge_ns"] + 0.5, 0, 1)      # noqa: E731
    e = 1 - ramp(k - n0) + ramp(k - n0 - nl)
    back, vp, v, ve = np.full(n + 2 * nT + 2, 0.5), np.empty(n), 1.0, 1.0
    g, h = 1000 * dt / DRIVE["pin_pf"], 1000 * dt / ce
    for i in range(n):
        r = DRIVE["down"] if n0 <= i < n0 + nl else DRIVE["up"]
        inc = back[i]
        v = (v + g * (e[i] / r + 2 * inc / z)) / (1 + g * (1 / r + 1 / z))
        vp[i] = v
        w = v - inc
        ve = (ve + h * 2 * w / z) / (1 + h / z)
        back[i + 2 * nT] = ve - w
    return vp, n0 + nl


def ups(vp, i0, th, dt=0.01):
    u = np.flatnonzero((vp[1:] >= th) & (vp[:-1] < th)) + 1
    return [float(((i - (vp[i] - th) / (vp[i] - vp[i - 1])) - i0) * dt) for i in u if i > i0 - 0.6 / dt]


def one(a):
    T, z, ce, lows = a
    w = {x: waves(T, z, ce, min(x, 40.0)) for x in lows}
    out = []
    for th in np.arange(0.42, 0.601, 0.01):
        c = {x: ups(*w[x], th) for x in lows}
        if c[LONG]:
            out.append((T, z, ce, round(float(th), 2), c))
    return out


def fit(res):
    from concurrent.futures import ProcessPoolExecutor
    N, got = names(), {}
    lows = sorted({w for v in res["pins"].values() for w in map(float, v["edges"]) if w in LOWS})
    grid = [(round(float(T), 2), z, ce, lows) for T in np.arange(0.4, 2.2, 0.02) for z in (42.0, 47.0, 52.0, 58.0) for ce in (0.3, 1.5)]
    with ProcessPoolExecutor(8) as P:
        table = [x for y in P.map(one, grid, chunksize=8) for x in y]
    for p, v in res["pins"].items():
        if int(p) >= 34:
            continue
        m = {float(w): [x[0] / 1000 for x in e if x[1] > 0 and x[0] > -600] for w, e in v["edges"].items() if float(w) in lows}
        if not m[LONG]:
            continue
        best = []
        for T, z, ce, th, c in table:
            off = 0.0
            for w in lows[:-1]:
                a, b = [x - m[LONG][0] for x in m[w]], [x - c[w and LONG][0] for x in c[w]]
                off += 0.25 * abs(len(a) - len(b)) + (min(abs(a[0] - y) for y in b) if a and b else 0.0)
            best.append((off, T, z, ce, th, c[LONG][0]))
        best.sort()
        near = [b for b in best if b[0] < best[0][0] + 0.05]
        name, ball, pack = N.get(int(p), ("pin" + p, "", 0.0))
        got[name] = dict(ball=ball, one_way_ns=round(float(np.mean([b[1] for b in near])), 3), least=min(b[1] for b in near), most=max(b[1] for b in near), package_ns=round(pack, 3),
                         board_ns=round(float(np.mean([b[1] for b in near])) - pack, 3), off_ns=round(best[0][0], 3), ohm=best[0][2], threshold=best[0][4])
        print("%-7s %-5s one way %.2f ns (%.2f to %.2f), %.2f of it inside the package: %.2f on the board; off by %.2f ns in all, %d ohm, threshold %.2f of the swing" % (
            name, ball, got[name]["one_way_ns"], got[name]["least"], got[name]["most"], pack, got[name]["board_ns"], best[0][0], best[0][2], best[0][4]), flush=True)
    return got


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sim", action="store_true"), ap.add_argument("--host"), ap.add_argument("what", nargs="?", default="run"), ap.add_argument("more", nargs="*")
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    if a.what in ("fit", "keep"):
        last = a.more[0] if a.more else max((os.path.join(OUT, f) for f in os.listdir(OUT) if f.startswith("run_")), key=os.path.getmtime)
        res = json.load(open(last))
        res["wires"] = fit(res)
        if a.what == "keep":
            res["what"] = "measured on a bare ZCU102 by gateware/fastpath/wires/run_wires.py; the lengths are the best fit of a wire without loss to it"
            json.dump(res, open(os.path.join(HERE, "measured.json"), "w"), indent=1)
        return 0
    if a.sim:
        pins, tb = [int(x) for x in [a.what] + a.more if x.isdigit()] or [3, 18, 34], os.path.join(OUT, "tb%d" % os.getpid())
        subprocess.run([shutil.which("iverilog"), "-g2012", "-s", "tb", "-o", tb, "tb_wires.v", "wires_core.v", "../../bringup/rtl/axil_regs.v"], cwd=HERE, check=True)
        link = Link([shutil.which("vvp"), "-n", tb])
        res = measure(Scope(link, True), pins, True)
        link.close(), os.remove(tb)
        got, bad = fit(res), 0
        for p in pins:
            if p < 34:
                want, g = 0.70 + 0.05 * (p % 20), got[res["pins"][str(p)]["name"]]["one_way_ns"]
                bad += abs(g - want) > 0.06                 # the simulated scope looks every 71 ps
                print("pin %d: %.2f ns in the simulated board, %.2f measured" % (p, want, g))
        print("run_wires --sim: " + ("FAIL" if bad else "PASS"))
        return bad
    if not a.host:
        ap.error("--host or --sim")
    shutil.copy(os.path.join(ROOT, "build", "zcu102_timing", "timing_io"), OUT)
    heard = os.path.join(OUT, "listen.json")
    if a.what == "preflight":
        RT.preflight(a.host)
        json.dump(RT.look(a.host, RT.KEEPERS), open(RT.FOUND, "w"), indent=1)
        print(open(RT.FOUND).read())
    elif a.what == "listen":
        if os.path.exists(heard):
            os.remove(heard)
        ok = True
        for pull, want in (("pullup", (1 << 34) - 1), ("pulldown", 0)):
            RT.put(a.host, "wires_%s.bin" % pull)
            link = RT.Board(a.host)
            s = Scope(link, False)
            if s.rd(0, 2) != [0x54494D45, 0x57495245] or s.rd(8, 2) != [0, 0]:
                raise SystemExit("STOP: not this design, or a pin drives already")
            s.asks(["s 10000", "w 24 1"] + ["s 50000"] * 10)
            hi, lo = ((s.rd(x)[0] | (s.rd(x + 4)[0] & 3) << 32) for x in (0x28, 0x30))
            link.close()
            print("%-9s seen high %09x, seen low %09x" % (pull, hi, lo))
            ok &= hi == want and lo == ((1 << 34) - 1) ^ want
        json.dump({"ok": ok, "boot": RT.ssh(a.host, "cat /proc/sys/kernel/random/boot_id")}, open(heard, "w"))
        print("every pin follows both pulls: nothing holds them" if ok else "STOP: a pin does not follow. Leave this connector alone")
        return not ok
    elif a.what == "back":
        return RT.back(a.host, RT.KEEPERS)
    elif a.what == "run":
        h = json.load(open(heard)) if os.path.exists(heard) else {}
        if not h.get("ok") or h["boot"] != RT.ssh(a.host, "cat /proc/sys/kernel/random/boot_id"):
            raise SystemExit("STOP: `listen` has not found the pins free since this board started")
        link = RT.Board(a.host)
        res = {"when": time.strftime("%Y-%m-%d %H:%M:%S")}
        try:
            s = Scope(link, False)
            res.update(measure(s, [int(x) for x in a.more] or list(range(36)), False))
        finally:
            try:
                link.ask("w 8 0"), link.ask("w c 0")
            finally:
                link.close()
        p = os.path.join(OUT, "run_%s.json" % time.strftime("%Y-%m-%d_%H%M%S"))
        json.dump(res, open(p, "w"))
        print("wrote", os.path.relpath(p, ROOT))
    else:
        ap.error("what?")
    return 0


if __name__ == "__main__":
    sys.exit(main())
