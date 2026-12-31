#!/usr/bin/env python3
"""run_timing.py - the timing core on a ZCU102 with NO card: what each step reads, its limit where one can be given beforehand, and the numbers.

    run_timing.py --sim build/timing_sim                        the same steps against the simulator
    run_timing.py --host petalinux@BOARD preflight              looks only: nothing is loaded, no address of the programmable logic is read. Writes down how the board was found
    run_timing.py --host petalinux@BOARD listen                 loads the two listening designs, one after the other, and says whether the four FMC pins follow both weak pulls
    run_timing.py --host petalinux@BOARD load [FILE.bin]        copies and loads the timing design (default clfmc_zcu102_timing.bin of build/zcu102_timing)
    run_timing.py --host petalinux@BOARD run [--only 1,2,...] [--fmc]     the steps; --fmc: also with pads 2 and 3, the two FMC pins: refused unless `listen` found them free since the board's start
                                                                --secs N: step 10 too, N seconds at rest and N with the board's processor at full load; without it the processor is left alone
                                                                --old FILE: the numbers of an earlier run (run_<time>.json): its table is used too, and the inputs' delays are compared
    run_timing.py --host petalinux@BOARD back [FILE on the board]         loads the keeper's own bitstream again (default /tmp/rabbit.bit), if it is the file that preflight saw
    run_timing.py --host petalinux@BOARD clean                  removes /tmp/clfmc_timing and nothing else

The whole test in order, with every pin it touches: BOARD_TEST.md. The password for sudo on the board comes from the environment, ZCU_SUDO; it goes on standard input and stands in no command line. ZCU_KEY: the file of the key for the login, if ssh does not know it. Every number is also written to build/zcu102_timing/run_<time>.json.
"""
import argparse
import json
import os
import shlex
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
OUT = os.path.join(ROOT, "build", "zcu102_timing")
sys.path[:0] = [os.path.join(HERE, "..", "sw"), os.path.join(ROOT, "gateware", "bringup", "nocard"), os.path.join(ROOT, "gateware", "bringup", "sw")]
from run_nocard import LIMIT, SSH, preflight, ssh                                 # noqa: E402
from timing import Fault, Link, Stamps, Timing, irig_edge                         # noqa: E402

KEY = ["-i", os.environ["ZCU_KEY"], "-o", "IdentitiesOnly=yes"] if os.environ.get("ZCU_KEY") else []
SSH += KEY                                                                         # the same list that run_nocard's ssh() uses
BASE, DIR = "80000000", "/tmp/clfmc_timing"
PER = 2000.0 / 168                                                                # ps, one step of the stepped clock: 1/56 of a period of 1500 MHz


class Board(Link):
    def __init__(self, host):
        Link.__init__(self, SSH + [host, "exec sudo -k -S -p '' python3 -c %s 3000 15 %s/timing_io %s" % (shlex.quote(LIMIT), DIR, BASE)], os.environ.get("ZCU_SUDO", ""))


def put(host, name):
    """One bitstream and the helper onto the board, checked, and loaded over Linux."""
    files = [os.path.join(OUT, name), os.path.join(OUT, "timing_io")]
    ssh(host, "mkdir -p " + DIR)
    subprocess.run(["scp", "-q", "-o", "BatchMode=yes"] + KEY + files + [host + ":" + DIR + "/"], check=True)
    want = [subprocess.run(["md5sum", f], capture_output=True, text=True).stdout.split()[0] for f in files]
    got = [x.split()[0] for x in ssh(host, "md5sum %s/%s %s/timing_io" % (DIR, name, DIR)).splitlines()]
    if want != got:
        raise SystemExit("STOP: the copies on the board differ")
    load(host, "%s/%s" % (DIR, name))


def load(host, path):
    """A bitstream that lies on the board, into the logic. Nothing of the logic is read here; a caller may go on only when this returns."""
    held = ssh(host, "for p in /proc/[0-9]*; do ls -l $p/fd 2>/dev/null | grep -q /dev/mem && echo $p; done; echo end", True, check=False)
    if held.split() != ["end"]:
        raise SystemExit("STOP: a program holds /dev/mem: %s. It may be reading the design that is to go" % held)
    said = ssh(host, "fpgautil -b %s -f Full" % path, True, check=False)
    print(said)
    state = ssh(host, "cat /sys/class/fpga_manager/fpga0/state")
    print("FPGA manager: " + state)
    if state != "operating" or "loaded through FPGA manager successfully" not in said:    # the state alone may still be the last design's
        raise SystemExit("STOP: do not run anything; no address of the logic may be read")


FOUND, HEARD = os.path.join(OUT, "board_found.json"), os.path.join(OUT, "listen.json")
KEEPERS = "/tmp/rabbit.bit"


def look(host, path):
    """What must be the same when the board is given back."""
    return {"boot": ssh(host, "cat /proc/sys/kernel/random/boot_id"), "state": ssh(host, "cat /sys/class/fpga_manager/fpga0/state"), "firmware": ssh(host, "ls -l /lib/firmware 2>&1 | grep -v ^total", check=False),
            "disk": ssh(host, "df /lib/firmware | tail -1 | cut -d' ' -f1"), "file": path, "sum": ssh(host, "md5sum %s 2>/dev/null | cut -d' ' -f1" % path, check=False)}


def back(host, path):
    if not os.path.exists(FOUND):
        raise SystemExit("STOP: preflight wrote nothing down")
    was = json.load(open(FOUND))
    now = look(host, path)
    if not now["sum"] or (now["file"], now["sum"]) != (was["file"], was["sum"]):
        raise SystemExit("STOP: %s is not the file that preflight saw. Its keeper must load the board" % path)
    load(host, path)
    ssh(host, "rm -rf " + DIR)
    now = look(host, path)
    bad = [k for k in was if was[k] != now[k]]
    print("the board is as it was found" if not bad else "STOP: not as it was found: " + "; ".join("%s was %r, is %r" % (k, was[k], now[k]) for k in bad))
    return bool(bad)


def listen(host):
    got = {}
    if os.path.exists(HEARD):
        os.remove(HEARD)
    for pull in ("pullup", "pulldown"):
        put(host, "listen_%s.bin" % pull)
        l = Board(host)
        l.ask("w 820 0"), l.ask("s 500000")
        name, now, hi, lo = (int(l.ask("r " + a), 16) for a in ("4", "81c", "820", "824"))
        l.close()
        got[pull] = (now, hi, lo)
        print("%-9s name %x, the four pins now %x; in half a second seen high %x, seen low %x" % (pull, name, now, hi, lo))
    ok = got["pulldown"] == (0, 0, 15) and got["pullup"] == (15, 15, 0)
    json.dump({"ok": ok, "boot": ssh(host, "cat /proc/sys/kernel/random/boot_id"), "got": got}, open(HEARD, "w"))
    print("every pin follows both pulls: nothing holds them" if ok else "STOP: a pin does not follow. Leave this connector alone")
    return not ok


def unwrap(x, period):
    return np.unwrap(np.asarray(x, float), period=period)


class Run:
    def __init__(self, m, sim, fmc, host=None, secs=0, old=None):
        self.old = old
        self.m, self.sim, self.fmc, self.bad, self.data, self.host, self.secs = m, sim, fmc, [], {}, host, secs

    def say(self, name, got, ok=None, want=""):
        print("  %-62s %-44s %s" % (name, got, "" if ok is None else "ok" if ok else "FAULT: should be " + want), flush=True)
        if ok is not None and not ok:                                              # not `is False`: numpy has a False of its own
            self.bad.append(name)

    def keep(self, key, v):
        self.data[key] = v.tolist() if hasattr(v, "tolist") else v

    def source(self, *s):
        """Which source each input looks at: 0 the free oscillator, 1 the stepped clock, 2 its first pad, 3 its second pad."""
        self.m.wr(0x800, sum(v << 2 * k for k, v in enumerate(s)))
        self.m.wait(10)

    def second(self):
        """Until a second has begun: a wave takes its phase then. The simulator's seconds are too long for that: there the time is set to just before one."""
        if self.sim:
            self.m.set(self.m.now()[0] + 1, 125_000_000 - 400), self.m.wait(20)
        else:
            self.m.wait(1_050_000)

    def pairs(self, s, a, b):
        """The same edges on two inputs: the differences of their stamps, ps."""
        x, y = s.of(a), s.of(b)
        i = np.searchsorted(y.sec * 1e12 + y.ps, x.sec * 1e12 + x.ps - 20000)
        i = np.clip(i, 0, len(y) - 1)
        d = (x.sec - y.sec[i]) * 1e12 + (x.ps - y.ps[i])
        return d[np.abs(d) < 20000], x, y

    # ---- the steps
    def s1(self):
        """names and registers"""
        m, rng = self.m, np.random.default_rng(1)
        self.say("name, date, inputs, outputs, taps, lead", "%x %x %d %d %d %d" % (m.rd(0), m.rd(4), m.nch, m.nout, m.taps, m.lag), m.rd(0) == 0x54494D45)
        wrong = 0
        for _ in range(100 if self.sim else 1000):
            a, b = (int(x) for x in rng.integers(0, 2 ** 32, 2))
            m.wr(8, a), m.wr(0x20, b)
            wrong += m.rd(8) != a or m.rd(0x20) != b
        self.say("random words written and read back", "%d wrong" % wrong, wrong == 0, "0")
        self.say("the clocks are locked", "%x" % m.rd(0x814), m.rd(0x814) & 3 == 3, "3 or 7")
        a, t = m.now(), time.time()
        m.wait(1000 if self.sim else 1_000_000)
        b = m.now()
        n = (b[0] - a[0]) * 125_000_000 + b[1] - a[1]
        self.say("the station's time runs", "%d ticks in a wait of %s (%.2f s by this computer)" % (n, "1 ms" if self.sim else "1 s", time.time() - t))

    def s2(self):
        """the calibration: the code density of a free oscillator"""
        m = self.m
        lg = 15 if self.sim else 22
        self.source(0, 0, 0, 0), m.wr(0x804, 97), m.inputs(15)
        m.calibrate(15, lg, 500 if self.sim else 100_000)
        for k in range(m.nch):
            h = m.histogram(k)
            w = h * 2000.0 / h.sum()                                              # ps
            on = np.nonzero(h)[0]
            q = np.sqrt((w ** 3).sum() / 12 / 2000)                               # rms of an edge's place within its count
            self.keep("hist%d" % k, h)
            self.say("input %d: counts used, average, widest, rms within a count" % k, "%d to %d, %.1f, %.1f, %.2f ps" % (on[0], on[-1], 2000 / len(on), w.max(), q), h.sum() == 1 << lg and on[-1] < m.taps - 8,
                     "every edge counted, and the line longer than a period")
            e = w / (2000.0 / len(on))
            self.say("   widths over the average: under 0.1, 0.1-0.5, 0.5-2, over 2", "%d %d %d %d" % tuple(int(((e[on] >= a) & (e[on] < b)).sum()) for a, b in ((0, .1), (.1, .5), (.5, 2), (2, 1e9)))
                     + ", under every tap alike the error would be up to %.0f ps" % np.abs(np.cumsum(w)[on] - w[on] / 2 - (on - on[0]) * 2000 / (on[-1] - on[0])).max())
        t = [m.table(k) for k in range(m.nch)]
        n = 2 if self.sim else 8
        r = [[] for _ in range(m.nch)]
        for _ in range(n):
            m.calibrate(15, lg - 2, 500 if self.sim else 50_000)
            for k in range(m.nch):
                use = np.diff(np.r_[-1, t[k]]) > 0
                r[k].append((m.table(k) - t[k])[use])
        self.say("the table made again %d times: rms change, largest" % n, "%.2f ps, %.2f ps" % (np.sqrt(np.mean([np.mean(x ** 2) for y in r for x in y])), max(np.abs(x).max() for y in r for x in y)))

    def s3(self):
        """one edge on two inputs"""
        m = self.m
        self.source(0, 0, 0, 0)
        d = {}
        for _ in range(1 if self.sim else 25):
            s = m.stamps(4000, 200 if self.sim else 1000)
            for a in range(m.nch):
                for b in range(a + 1, m.nch):
                    x, p, _ = self.pairs(s, a, b)
                    d.setdefault((a, b), []).append(np.c_[x, p.ps[:len(x)] % 2000] if len(x) == len(p) else np.c_[x, np.full(len(x), np.nan)])
        single = {}
        for (a, b), v in d.items():
            v = np.concatenate(v)
            x = v[:, 0]
            single[a, b] = x.std()
            self.keep("pair%d%d" % (a, b), [len(x), x.mean(), x.std(), np.abs(x - x.mean()).max()])
            self.say("inputs %d and %d, %d edges: apart, rms, largest" % (a, b, len(x)), "%.1f ps, %.2f ps, %.0f ps" % (x.mean(), x.std(), np.abs(x - x.mean()).max()), x.std() < 25 and np.abs(x - x.mean()).max() < 200, "rms under 25, none over 200")
        # three inputs in pairs give each one's own share
        v = {k: x ** 2 for k, x in single.items()}
        own = [np.mean([(v[tuple(sorted((k, i)))] + v[tuple(sorted((k, j)))] - v[tuple(sorted((i, j)))]) / 2 for i in range(4) for j in range(i + 1, 4) if k not in (i, j)]) for k in range(4)]
        self.say("each input's own share of one stamp, rms", " ".join("%.2f" % np.sqrt(max(x, 0)) for x in own) + " ps")
        self.keep("own", [float(np.sqrt(max(x, 0))) for x in own])

    def s4(self):
        """the free oscillator against the station's clock: the spread of single stamps about a straight line"""
        m = self.m
        self.source(0, 0, 0, 0), m.inputs(1)
        out = []
        for _ in range(1 if self.sim else 10):
            s = m.stamps(4000, 200 if self.sim else 1000)
            t = (s.sec - s.sec[0]) * 1e12 + s.ps
            n = np.round((t - t[0]) / np.median(np.diff(t)))
            for a in range(0, 4000, 500):
                p = np.polyfit(n[a:a + 500], t[a:a + 500], 1)
                out.append((np.std(t[a:a + 500] - np.polyval(p, n[a:a + 500]), ddof=2), p[0]))
        out = np.array(out)
        self.say("500 edges in a row, 0.16 ms: rms about a line, both clocks in it", "%.2f ps" % np.sqrt((out[:, 0] ** 2).mean()))
        self.say("the free oscillator, 300 MHz", "%+.2f ppm of the station's clock" % ((97 / 0.3 * 1000 / out[:, 1].mean() - 1) * 1e6))
        self.keep("line_rms", out[:, 0])
        m.inputs(15)

    def s5(self):
        """the stepped clock: linearity by a second ruler"""
        m = self.m
        self.source(1, 1, 1, 1), m.wr(0x810, 125 if not self.sim else 25)
        n, by = (84, 4) if self.sim else (336, 2)
        got = [[] for _ in range(4)]
        for _ in range(n):
            s = m.stamps(400 if self.sim else 4000, 50 if self.sim else 1000)
            for k in range(4):
                x = s.of(k)
                p = (x.tick % 25 * 8000 + x.sub * 8000 / 2 ** 18)
                p = (p - p[0] + 100_000) % 200_000 - 100_000 + p[0]
                got[k].append((p.mean(), p.std(), len(p)))
            m.wr(0x808, by), m.wait(20 if self.sim else 200)
        m.wr(0x808, -n * by), m.wait(3000 if self.sim else 20_000)
        for k in range(4):
            g = np.array(got[k])
            p = unwrap(g[:, 0], 200_000)
            r = p - np.arange(n) * by * PER
            r -= r.mean()
            fold = np.array([r[i::168 // by].mean() for i in range(168 // by)])   # the clock's steps come round after 2000 ps, as the line does: what repeats is the line's or the steps' own
            self.keep("step%d" % k, r), self.keep("step_rms%d" % k, g[:, 1]), self.keep("step_at%d" % k, p)
            self.say("input %d, %d places %.1f ps apart, over %.0f ps: error, largest" % (k, n, by * PER, n * by * PER), "%.2f ps rms, %.1f ps; one stamp %.2f rms" % (r.std(), np.abs(r).max(), np.sqrt((g[:, 1] ** 2).mean())),
                     r.std() < 15, "under 15 ps rms")
            self.say("   the part that repeats every 2000 ps", "%.2f ps rms" % fold.std())
        c = np.corrcoef([self.data["step%d" % k] for k in range(4)])
        w = np.mean([self.data["step%d" % k] for k in range(4)], 0)
        h = 2 * np.abs(np.fft.rfft(w) / n) ** 2
        self.say("   of what they share, the part at the ruler's own 666.7 ps (one in three by chance)", "%.0f %%" % (100 * h[3 * n * by // 168::3 * n * by // 168].sum() / h[1:].sum()))
        self.say("   the four inputs' errors go together: correlation", "%.2f to %.2f" % (c[np.triu_indices(4, 1)].min(), c[np.triu_indices(4, 1)].max()))

    def pads(self):
        return ((0, 0), (1, 1)) + (((2, 2), (3, 3)) if self.fmc else ())          # (pad, an input that can see it)

    def look(self, pad, n, step_us=1000):
        """n stamps of the input beside this pad, which looks at it."""
        return self.m.stamps(n, step_us).of(pad)

    def s6(self):
        """timed edges at pads: jitter, the ns, the fine delay's step"""
        m = self.m
        on = sum(1 << p for p, _ in self.pads())
        self.source(2, 3, 2, 3), m.inputs(15)                                      # input k looks at pad k
        for p, _ in self.pads():
            m.out(p, "wave", period=1000)
        m.wr(0x818, on)
        for p, k in self.pads():
            m.inputs(1 << k), self.second()
            far, tap = [], list(range(0, 512, 32 if self.sim else 4))

            def place(n):
                s = m.stamps(n, 200 if self.sim else 1000).of(k)
                x = (s.tick % 125 * 8000 + s.sub * 8000 / 2 ** 18)
                x = (x - x[0] + 5e5) % 1e6 - 5e5 + x[0]
                return x.mean(), x.std()
            for t in tap:
                m.fine(p, t), m.wait(20)
                far.append(place(200 if self.sim else 2000))
            far = np.array(far)
            y = unwrap(far[:, 0], 1e6)
            fit = np.polyfit(tap, y, 1)
            r = y - np.polyval(fit, tap)
            self.keep("tap%d" % p, y - y[0]), self.keep("tap_rms%d" % p, far[:, 1])
            self.say("pad %d: the fine delay, a step; from 0 to 508" % p, "%.3f ps, %.0f ps" % (fit[0], y[-1] - y[0]), (y[-1] - y[0]) > 1000 or None)
            self.say("   its steps about a line: rms, largest; all go up", "%.1f ps, %.1f ps; %s" % (r.std(), np.abs(r).max(), "yes" if (np.diff(y) > 0).all() else "no"))
            self.say("   an edge at the pad and back, one stamp: rms, from fine 0 to 508", "%.2f to %.2f ps" % (far[:, 1].min(), far[:, 1].max()))
            m.fine(p, 0)
            x0 = place(500)[0]

            def nanos():
                e = []
                for j in list(range(1, 17)) + [0]:                                 # 0 again at the end: what moved meanwhile
                    m.out(p, "wave", period=1000, start=j), self.second()
                    e.append((place(200 if self.sim else 2000)[0] - x0 - 1000 * j + 5e5) % 1e6 - 5e5)
                return np.array(e)
            *e, end = nanos()
            self.keep("ns%d" % p, e), self.keep("ns_end%d" % p, end)
            self.say("   sixteen steps of 1 ns: rms error, largest", "%.1f ps, %.1f ps" % (np.std(e), np.abs(e).max()), np.abs(e).max() < 100, "under 100")
            if len(self.pads()) > 1:                                               # the other pads let go: does a neighbour's edge at the same time move this one?
                m.wr(0x818, 1 << p), self.second()
                x0 = place(500)[0]
                *a, end = nanos()
                m.wr(0x818, on), self.keep("ns_alone%d" % p, a)
                self.say("   the same with the other pads at rest: largest; most that a place differs", "%.1f ps, %.1f ps" % (np.abs(a).max(), np.abs(np.array(a) - e).max()))
        m.inputs(15)

    def s7(self):
        """10 MHz, 1 pps: the way out; 125 MHz"""
        m = self.m
        self.source(2, 3, 2, 3)
        m.out(0, "wave", period=100), m.out(1, "wave", period=1_000_000_000, high=10_000)
        m.wr(0x818, m.rd(0x818) | 3)
        m.inputs(2), self.second()
        s = self.one_second() if self.sim else m.stamps(5, 200_000).of(1)
        x = s.ps - (s.ps > 5e11) * 1e12
        self.say("1 pps against the stamps' second: %d pulses" % len(x), "%.0f ps, rms %.1f" % (x.mean(), x.std()), abs(x.mean()) < 60_000, "within some ticks")
        self.keep("pps", x)
        m.inputs(1), m.wait(100)
        s = m.stamps(4000, 1000).of(0)
        t = (s.sec - s.sec[0]) * 1e12 + s.ps
        p = (s.ps + 50_000 - x.mean()) % 100_000 - 50_000
        self.say("10 MHz against the 1 pps; rms of one edge", "%.0f ps, %.2f ps" % (p.mean(), p.std()), abs(p.mean()) < 2500 or None)
        self.say("   its cycles", "all %.0f ns" % (np.diff(t).mean() / 1000), np.abs(np.diff(t) - 100_000).max() < 200, "100 ns within 200 ps")
        m.out(0, "same", same=0x0F), m.wait(100)
        s = m.stamps(2000, 1000).of(0)
        p = (s.sub * 8000 / 2 ** 18 - s.sub[0] * 8000 / 2 ** 18 + 4000) % 8000
        self.say("125 MHz: %d edges, the place in the tick, rms" % len(s), "%.2f ps" % p.std(), p.std() < 25, "under 25 ps")
        m.inputs(15)

    def one_second(self):
        self.m.flush(), self.second()
        return Stamps([int(v, 16) for v in self.m.l.ask("f 100").split()]).of(1)

    def s8(self):
        """single edges at any time, with the fine delay's table from step 6"""
        m = self.m
        if "tap0" not in self.data:
            return self.say("needs step 6", "left out")
        self.source(2, 3, 2, 3), m.inputs(0)
        self.edges("", None)
        ns = np.array(self.data["ns0"])
        self.edges(", this run's table", (ns[7:15] + np.r_[ns[15], ns[:7]]) / 2)
        if self.old:
            ns = np.array(self.old["ns0"])
            self.edges(", the table of " + self.old["name"], (ns[7:15] + np.r_[ns[15], ns[:7]]) / 2, self.old["tap0"])

    def edges(self, name, ns8, fine=None):
        """ns8: how late each ns of a tick leaves; None: as if all left in time."""
        m = self.m
        table = np.array(fine or self.data["tap0"])
        taps = np.arange(0, 512, 512 // len(table))
        m.out(0, "low"), m.out(0, "edges"), m.wr(0x818, m.rd(0x818) | 1), m.wait(100)
        rng, err, late = np.random.default_rng(4), [], 0
        if ns8 is not None:
            m.learned(0, ns8, taps, table)
        for _ in range(2 if self.sim else 40):
            m.inputs(1), m.flush()
            sec, tick = m.now()
            t0 = tick * 8.0 + (60_000 if self.sim else 50_000_000)                 # ns
            want = []
            for i in range(8):
                ps = float(rng.uniform(0, 1000))
                f = int(np.interp(ps, table, taps)) if table[-1] > 1000 else int(ps / 1000 * 511)
                ns = int(t0) + i * 2000 + int(rng.integers(0, 900))
                s, n = sec + ns // 1_000_000_000, ns % 1_000_000_000
                if ns8 is not None:
                    left = m.edge_ps(0, s, n * 1000.0 + ps, 1)
                    m.edge(0, s, n + 500 if n + 500 < 1e9 else n, 0, 0), want.append((s, n * 1000.0 + ps + left))
                    continue
                m.edge(0, s, n, 1, f), m.edge(0, s, n + 500 if n + 500 < 1e9 else n, 0, f)
                want.append((s, n * 1000.0 + float(np.interp(f, taps, table))))
            m.wait(100 if self.sim else 120_000)
            late += m.edges_done(0)["late"]
            g = Stamps([int(x, 16) for x in m.l.ask("f 100").split()])
            if len(g) == 8:
                err += [(a - b[0]) * 1e12 + c - b[1] for a, c, b in zip(g.sec, g.ps, want)]
            m.wr(0x12C, 0)
        err = np.array(err)
        self.keep("edges" + name, err)
        self.say("%d edges at random times" % len(err) + name + ": late; the way out; rms about it, largest", "%d; %.0f ps; %.1f ps, %.0f ps" % (late, err.mean(), err.std(), np.abs(err - err.mean()).max()) if len(err) else "none", len(err) > 0 and err.std() < 30, "under 30 ps rms")
        m.out(0, "low"), m.inputs(15)

    def s11(self):
        """the inputs' own delays: one edge on all of them, against input 0; then taken off"""
        m = self.m
        m.inputs(15)

        def apart(src, off):
            self.source(src, src, src, src)
            d = [[] for _ in range(m.nch)]
            for _ in range(1 if self.sim else 5):
                s = m.stamps(4000, 200 if self.sim else 1000).less(off)
                for k in range(m.nch):
                    d[k].append(self.pairs(s, k, 0)[0])
            return np.array([np.concatenate(x).mean() for x in d])
        m.wr(0x804, 97), m.wr(0x810, 125 if not self.sim else 25)
        off = apart(0, np.zeros(m.nch))
        self.keep("offsets", off)
        self.say("against input 0, by the free oscillator's edge", " ".join("%.1f" % x for x in off) + " ps")
        left = apart(0, off)
        self.say("   taken off, measured anew", " ".join("%.2f" % x for x in left) + " ps", np.abs(left).max() < 2, "under 2")
        step = apart(1, np.zeros(m.nch))
        self.keep("offsets_step", step)
        self.say("   by the stepped clock's edge, which has other ways inside the chip", " ".join("%.1f" % x for x in step) + " ps")
        if self.old and "offsets" in self.old:
            self.say("   change since " + self.old["name"], " ".join("%.2f" % x for x in off - np.array(self.old["offsets"])) + " ps")
        elif self.old:
            self.say("   change since %s, from its step 3" % self.old["name"], " ".join("%.2f" % (off[k] + self.old["pair0%d" % k][1]) for k in range(1, m.nch)) + " ps")

    def s9(self):
        """IRIG-B out at a pad and in again"""
        m = self.m
        if self.sim:
            return self.say("the simulator of long seconds cannot", "see test_timing.py")
        self.source(2, 3, 2, 3), m.out(0, "irig"), m.out(1, "wave", period=1_000_000_000, high=10_000_000), m.wr(0x818, m.rd(0x818) | 3), m.inputs(1), m.wr(0x340, 0)
        old = m.irig_read()                                                        # the reader counts from the load on, and the end of an earlier run's code is one error
        s = m.now()[0] + 3
        m.irig_send(s, 2026, 365, 23, 59, 55, 3)
        time.sleep(6)
        m.flush()
        time.sleep(6)
        x = m.irig_read()
        x["frames"], x["errors"] = (x["frames"] - old["frames"]) & 0xFFFF, (x["errors"] - old["errors"]) & 0xFFF
        st = Stamps([int(v, 16) for v in m.l.ask("f 4000").split()])
        i = irig_edge(st, x)
        k = 55 + x["sec"] - s
        want = (26, 365, 23, 59, k) if k < 60 else (27, 1, 0, 0, k - 60)
        self.say("read back %d s later: %02d, day %d, %02d:%02d:%02d, %d frames, %d errors" % (k - 55, x["yy"], x["ddd"], x["hh"], x["mm"], x["ss"], x["frames"], x["errors"]), "locked %d" % x["locked"],
                 x["locked"] == 1 and x["errors"] == 0 and (x["yy"], x["ddd"], x["hh"], x["mm"], x["ss"]) == want and x["frames"] >= 5, str(want))
        if i is not None:
            self.say("the second's edge, stamped", "%.0f ps after the second" % ((st.ps[i] + 5e11) % 1e12 - 5e11))
        m.wr(0x300, 0), m.out(0, "low")

    def heat(self):
        """The chip's own thermometers, degC, by name; none if this Linux does not show them."""
        t = {}
        cmd = "for f in /sys/bus/iio/devices/iio:device*/in_temp*_raw; do b=${f%raw}; echo $(basename $f) $(cat $f) $(cat ${b}offset) $(cat ${b}scale); done"
        for x in ssh(self.host, cmd, check=False).splitlines():
            x = x.split()
            if len(x) == 4:
                t[x[0]] = (float(x[1]) + float(x[2])) * float(x[3]) / 1000
        return t

    def s12(self):
        """which neighbour moves an edge? One pad's edge walks past another's, one other pad at a time (only with --only 12; 3 minutes)"""
        m = self.m
        if len(self.pads()) < 4 and not self.sim:
            return self.say("needs --fmc", "left out")
        self.source(2, 3, 2, 3)
        walk = list(range(-20, 21, 2))                                             # ns after the other's edge, which stands at 40 ns
        for p, k in self.pads():
            if p == 1:                                                             # as pad 0, its neighbour in the same bank
                continue
            m.inputs(1 << k), m.fine(p, 0)

            def line(other):
                m.wr(0x818, 1 << p | (1 << other if other is not None else 0))
                x = []
                for j in walk:
                    m.out(p, "wave", period=1000, start=40 + j), self.second()
                    s = m.stamps(200 if self.sim else 2000, 200 if self.sim else 1000).of(k)
                    y = s.tick % 125 * 8000 + s.sub * 8000 / 2 ** 18
                    x.append(((y - y[0] + 5e5) % 1e6 - 5e5 + y[0]).mean() - 1000 * j)
                return np.unwrap(np.array(x), period=1e6)
            rest = line(None)
            for q, _ in self.pads():
                if q == p:
                    continue
                m.out(q, "wave", period=1000, start=40)
                d = line(q) - rest
                d = (d + 5e5) % 1e6 - 5e5
                self.keep("past%d_%d" % (p, q), d)
                self.say("pad %d past pad %d: most early, most late, against pad %d alone" % (p, q, p), "%.1f ps at %d ns, %.1f ps at %d ns" % (d.min(), walk[int(d.argmin())], d.max(), walk[int(d.argmax())]))
        for p, k in self.pads():                                                   # the fine delay's table, with the partner's edge at rest, on top of it, and 16 ns away
            m.inputs(1 << k), m.out(p, "wave", period=1000)

            def fine(start):
                m.wr(0x818, 1 << p | (0 if start is None else 1 << (p ^ 1)))
                if start is not None:
                    m.out(p ^ 1, "wave", period=1000, start=start)
                self.second()
                y = []
                for t in range(0, 512, 128 if self.sim else 8):
                    m.fine(p, t), m.wait(20)
                    s = m.stamps(200 if self.sim else 2000, 200 if self.sim else 1000).of(k)
                    x = s.tick % 125 * 8000 + s.sub * 8000 / 2 ** 18
                    y.append(((x - x[0] + 5e5) % 1e6 - 5e5 + x[0]).mean())
                m.fine(p, 0)
                return unwrap(np.array(y), 1e6)
            rest = fine(None)
            for start in (0, 16):
                d = (fine(start) - rest + 5e5) % 1e6 - 5e5
                self.keep("fine%d_partner%d" % (p, start), d)
                self.say("pad %d's fine table, its partner's edge at %d ns, against the partner at rest" % (p, start), "%.1f to %.1f ps" % (d.min(), d.max()))
        m.wr(0x818, sum(1 << p for p, _ in self.pads())), m.inputs(15)

    LEAD = 80_000_000                                                              # ns from reading the clock to a group's first edge: 48 commands over the network must fit in

    def s13(self):
        """each output's table learned over all of the stamper's 2 ns, and in one place of it; then edges at random times that judge both (only with --only 1,2,13; a minute and a half)"""
        m = self.m
        self.source(2, 3, 2, 3)
        taps, rng = np.arange(0, 512, 128 if self.sim else 8), np.random.default_rng(13)
        for p, k in self.pads():
            m.out(p, "low"), m.wr(0x818, 1 << p)                                   # everything else at rest
            *swept, y = m.learn(p, k, self.second, taps, 200 if self.sim else 1000, 200 if self.sim else 1000)
            spot = y[:, 0] - y[:, 0].mean(), y[0] - y[0].mean()                    # as steps 6 and 8 learn it: the ns at fine 0, the fine delay at one ns
            self.keep("map%d" % p, y.ravel())
            m.fine(p, 0), m.out(p, "low"), m.out(p, "edges"), m.wait(100)
            got, count = [], []
            for _ in range(3 if self.sim else 60):
                m.inputs(1 << k), m.flush()
                sec, tick = m.now()
                t0, want = tick * 8 + (60_000 if self.sim else self.LEAD), []
                for i in range(8):
                    n, f = t0 + i * 2000 + int(rng.integers(0, 900)), int(rng.integers(0, taps[-1] + 1))
                    n, sec1 = n % 1_000_000_000, sec + n // 1_000_000_000
                    if n + 500 >= 1_000_000_000:
                        n -= 1000
                    m.edge(p, sec1, n, 1, f), m.edge(p, sec1, n + 500, 0, f), want.append((sec1, n, f))
                m.wait(100 if self.sim else 100_000)
                g, e = Stamps([int(x, 16) for x in m.l.ask("f 100").split()]), m.edges_done(p)
                count.append((e["sent"], e["late"], len(g)))                       # before the queue is emptied: that clears the counts
                if len(g) == 8:
                    got += [(n % 8, f, (a - b) * 1e12 + c - 1000.0 * n) for a, c, (b, n, f) in zip(g.sec, g.ps, want)]
                m.wr(0x12C + 0x40 * p, 0)
            got, count = np.array(got), np.array(count)
            lost = ((count[:, 1] == 0) & ((count[:, 0] != 16) | (count[:, 2] != 8))).sum()
            self.keep("shots%d" % p, got.ravel()), self.keep("count%d" % p, count.ravel())
            self.say("pad %d: groups of eight edges sent, used, spoiled by commands that came late, spoiled without that" % p, "%d, %d, %d, %d" % (len(count), len(got) // 8, (count[:, 1] > 0).sum(), lost), lost == 0, "none of the last")
            if not len(got):
                self.say("pad %d: no edges came" % p, "", False)
                continue
            n, f, x = got[:, 0].astype(int), got[:, 1], got[:, 2]

            def left(ns8, fine):
                r = x - ns8[n] - np.interp(f, taps, fine)
                return r.std()
            flat = np.polyval(np.polyfit(taps, swept[1], 1), taps)
            r = left(np.zeros(8), flat), left(*spot), left(*swept), left(swept[0], flat)
            self.keep("left%d" % p, r)
            self.say("pad %d: the eight ns, swept" % p, " ".join("%.1f" % v for v in swept[0]) + " ps")
            self.say("   the eight ns, in one place", " ".join("%.1f" % v for v in spot[0]) + " ps")
            self.say("   %d random edges, rms: no table; learned in one place; swept; the ns swept, the fine delay a line" % len(x), "%.1f; %.1f; %.1f; %.1f ps" % tuple(r), r[2] < 30, "under 30")
            m.out(p, "low"), m.wr(0x818, 0)
        m.wr(0x818, sum(1 << p for p, _ in self.pads())), m.inputs(15)

    def s14(self):
        """how far a pair partner moves an edge, read over all counts: both edges walk together, a fixed time apart (only with --only 1,2,14; 3 minutes)"""
        m = self.m
        self.source(2, 3, 2, 3)
        taps = range(0, 512, 128 if self.sim else 8)
        apart = (2, 16) if self.sim else (-4, -1, 0, 1, 2, 3, 5, 8, 12, 20)          # ns from the partner's edge to this one
        for p, k in self.pads():
            q = p ^ 1
            m.inputs(1 << k)

            def mean(d):
                """The edge's place, averaged over 2 ns of the stamper's line; the partner's edge d ns before it, or at rest."""
                m.wr(0x818, 1 << p | (0 if d is None else 1 << q))
                y = []
                for j in (40, 41):
                    m.fine(p, 0), m.fine(q, 0), m.out(p, "wave", period=1000, start=j)
                    if d is not None:
                        m.out(q, "wave", period=1000, start=j - d)
                    self.second()
                    for t in taps:
                        m.fine(p, t), m.fine(q, t), m.wait(20)
                        s = m.stamps(200 if self.sim else 1000, 200 if self.sim else 1000).of(k)
                        x = s.tick % 125 * 8000 + s.sub * 8000 / 2 ** 18
                        y.append(((x - x[0] + 5e5) % 1e6 - 5e5 + x[0]).mean())
                m.fine(p, 0), m.fine(q, 0)
                return np.array(y)
            rest = mean(None)
            d = np.array([(mean(a) - rest + 5e5) % 1e6 - 5e5 for a in apart])
            again = ((mean(None) - rest + 5e5) % 1e6 - 5e5).mean()
            self.keep("partner%d" % p, d.mean(1)), self.keep("partner_apart", list(apart)), self.keep("partner_again%d" % p, again)
            self.say("pad %d, its partner's edge %s ns before its own" % (p, " ".join("%d" % a for a in apart)), " ".join("%.1f" % v for v in d.mean(1)) + " ps; at rest again %.1f" % again, abs(again) < 3, "under 3")
        m.wr(0x818, sum(1 << p for p, _ in self.pads())), m.inputs(15)

    def s10(self):
        """what drifts, over minutes, first at rest, then with the processor's four cores at work, which warms the chip. The table is made anew before each look"""
        m = self.m
        if self.sim or not self.secs:
            return self.say("not in the simulator, not with --secs 0", "left out")
        if not self.heat():
            return self.say("the chip's thermometers", "not shown by this Linux: left out")
        what = ("pad 0 and back", "the second MMCM's clock", "pad 2 and back" if self.fmc else "the second MMCM's clock", "the second MMCM's clock")
        m.wr(0x810, 125), m.out(0, "wave", period=1000), m.out(2, "wave", period=1000), m.wr(0x818, 5 if self.fmc else 1), m.inputs(15), self.second()
        load, t0, rows, first = None, time.time(), [], [m.table(k) for k in range(4)]
        while time.time() - t0 < 2 * self.secs:
            if load is None and time.time() - t0 > self.secs:
                load = subprocess.Popen(SSH + [self.host, "for i in 1 2 3 4; do timeout %d sh -c 'while :; do :; done' & done; wait" % self.secs], stdin=subprocess.DEVNULL)
            self.source(0, 0, 0, 0), m.calibrate(15, 18, 50_000), self.source(2, 1, 2 if self.fmc else 1, 1)
            s = m.stamps(4000, 1000)
            row = [time.time() - t0, next(v for k, v in sorted(self.heat().items(), key=lambda q: "pl" not in q[0]))]
            for k in range(4):
                a = s.of(k)
                x = a.tick % 125 * 8000 + a.sub * 8000 / 2 ** 18
                row.append(((x - x[0] + 5e5) % 1e6 - 5e5 + x[0]).mean())
            rows.append(row)
        if load:
            load.wait()
        r = np.array(rows)
        self.keep("drift", r)
        rest = r[:, 0] < self.secs
        self.say("looks; the chip at rest, and at most", "%d; %.1f, %.1f degC" % (len(r), r[rest, 1].mean(), r[:, 1].max()))
        for k in range(4):
            y = r[:, 2 + k] - r[:, 2 + k].mean()
            p, cov = np.polyfit(r[:, 1], y, 1, cov=True)
            self.say("   input %d, %s: at rest rms; with the warmth" % (k, what[k]), "%.2f ps; %+.2f +- %.2f ps/degC" % (y[rest].std(), p[0], cov[0, 0] ** 0.5))
        self.say("   the table of the start, used at the end: error at the most", " ".join("%.1f" % np.abs(m.table(k) - first[k]).max() for k in range(4)) + " ps")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host"), ap.add_argument("--sim"), ap.add_argument("--only", default=""), ap.add_argument("--fmc", action="store_true"), ap.add_argument("--secs", type=int, default=0), ap.add_argument("--old")
    ap.add_argument("what", nargs="?", default="run", choices=("preflight", "listen", "load", "run", "back", "clean")), ap.add_argument("file", nargs="?")
    a = ap.parse_args()
    if a.what == "preflight":
        preflight(a.host)
        was = look(a.host, a.file or KEEPERS)
        json.dump(was, open(FOUND, "w"))
        return print("found: " + json.dumps(was, indent=4))
    if a.what == "back":
        return back(a.host, a.file or KEEPERS)
    if a.what == "listen":
        return listen(a.host)
    if a.what == "load":
        return put(a.host, a.file or "clfmc_zcu102_timing.bin")
    if a.what == "clean":
        return print(ssh(a.host, "rm -r %s; ls -la /tmp" % DIR))
    if not a.sim and ssh(a.host, "cat /sys/class/fpga_manager/fpga0/state") != "operating":
        raise SystemExit("STOP: the logic is not loaded")
    if a.fmc and not a.sim:
        heard = json.load(open(HEARD)) if os.path.exists(HEARD) else {}
        if not heard.get("ok") or heard["boot"] != ssh(a.host, "cat /proc/sys/kernel/random/boot_id"):
            raise SystemExit("STOP: `listen` has not found the FMC pins free since this board started")
    t0, link = time.time(), Link([os.path.join(a.sim, "true")]) if a.sim else Board(a.host)
    r = None
    try:
        r = Run(Timing(link), bool(a.sim), a.fmc, a.host, a.secs, dict(json.load(open(a.old)), name=os.path.basename(a.old)) if a.old else None)
        if a.sim:
            link.ask("! set jitter 4"), link.ask("! set odd -20")                  # the odd ns leave 20 ps early, about as pads 0 and 1 did on 2026-12-26
        else:
            r.m.wr(0x818, 0), r.m.wait(1000)
            rest = r.m.rd(0x81C) >> 2
            r.say("the two FMC pins at rest, on their weak pull-downs", "%x" % rest, rest == 0, "0")
            if a.fmc and rest:
                raise SystemExit("STOP: an FMC pin is held high from outside. Nothing was driven")
        for n in ([int(x) for x in a.only.split(",")] if a.only else range(1, 12)):
            f = getattr(r, "s%d" % n)
            print("%d. %s" % (n, f.__doc__))
            f()
    finally:
        if r:
            for k in range(4):
                r.m.out(k, "low")
            r.m.wr(0x818, 0)
        link.close()
    if not a.sim:
        name = os.path.join(OUT, "run_%s.json" % time.strftime("%Y-%m-%d_%H%M%S"))
        json.dump(dict(r.data, faults=r.bad), open(name, "w"))
        print("numbers in " + os.path.relpath(name, ROOT))
    print("%s in %.0f s" % ("ALL PASSED" if not r.bad else "%d NOT PASSED: %s" % (len(r.bad), "; ".join(r.bad)), time.time() - t0))
    return bool(r.bad)


if __name__ == "__main__":
    sys.exit(main())
