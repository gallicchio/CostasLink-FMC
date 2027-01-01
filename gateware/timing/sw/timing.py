#!/usr/bin/env python3
"""timing.py - the timing core's registers as a program uses them: calibration, stamps, timed outputs, IRIG-B. Python's standard library and numpy. See rtl/timing_core.v for the registers.

A time is a pair: a second, and picoseconds after it as a float good to 0.03 ps (numpy: two arrays). A difference of two times is taken with diff_ps(), which does not lose digits.
"""
import signal
import subprocess

import numpy as np

TICK, SUB = 8000.0, 8000.0 / (1 << 18)                             # ps


class Fault(Exception):
    pass


class Link:
    """timing_io, or the simulator: a command a line, an answer a line."""
    def __init__(self, cmd, first=None):
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1,
                                  preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_IGN))     # Ctrl-C is this program's: ssh would die of it at once, and nothing could be put back
        if first is not None:
            self.p.stdin.write(first + "\n")
            self.p.stdin.flush()
        hello = self.p.stdout.readline()
        if not hello.startswith("timing_io 1"):
            raise Fault("the board's program did not start: %r" % hello)

    def ask(self, line):
        self.p.stdin.write(line + "\n")
        self.p.stdin.flush()
        a = self.p.stdout.readline()
        if not a:
            raise Fault("the board's program is gone")
        return a.strip()

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(10)
        except (OSError, subprocess.TimeoutExpired):
            self.p.terminate()


def diff_ps(a, b):
    """a - b in ps, for times as (second, ps)."""
    return (np.asarray(a[0], float) - np.asarray(b[0], float)) * 1e12 + (np.asarray(a[1]) - np.asarray(b[1]))


class Stamps:
    """ch, sec, tick, sub (integers), code; and ps: the time within the second."""
    def __init__(self, w):
        w = np.asarray(w, dtype=np.uint64).reshape(-1, 3)
        a, b, c = w[:, 0], w[:, 1], w[:, 2]
        self.sub = (a & 0x3FFFF).astype(np.int64)
        self.tick = ((a >> 18) | ((b & 0x1FFF) << 14)).astype(np.int64)
        self.sec = ((b >> 13) | ((c & 0x1FFF) << 19)).astype(np.int64)
        self.ch = ((c >> 16) & 0x3F).astype(int)
        self.code = (c >> 22).astype(int)
        self.ps = self.tick * TICK + self.sub * SUB

    def of(self, ch):
        s = object.__new__(Stamps)
        for k, v in self.__dict__.items():
            setattr(s, k, v[self.ch == ch])
        return s

    def less(self, off):
        """The same stamps with each input's own delay taken off (ps, by input). tick and sub stay as the gateware gave them."""
        s = object.__new__(Stamps)
        s.__dict__.update(self.__dict__)
        ps = self.ps - np.asarray(off, float)[self.ch]
        s.sec, s.ps = self.sec + np.floor(ps / 1e12).astype(np.int64), ps % 1e12
        return s

    def __len__(self):
        return len(self.ch)


class Timing:
    MODES = {"low": 0, "wave": 1, "irig": 2, "same": 3, "edges": 4}

    def __init__(self, link, ticks=125_000_000):
        self.l, self.ticks, self.en, self.places = link, ticks, 0, {}
        if self.rd(0) != 0x54494D45:
            raise Fault("register 0 is %08x" % self.rd(0))
        i = self.rd(0x0C)
        self.nch, self.nout, self.taps, self.lag = i >> 28, i >> 24 & 15, i >> 8 & 0xFFF, i & 255

    def read(self, line):
        """The words of an answer. The bus answers DEAD and the address for the station's clock when that stands still, which looks like a number: the program on the board says so in the last word."""
        a = self.l.ask(line).split()
        if a[-1:] == ["lost"]:
            raise Fault("the station's clock stands still: nothing was read (%s)" % line)
        return [int(x, 16) for x in a]

    def rd(self, off):
        return self.read("r %x" % off)[0]

    def rds(self, off, n):
        return self.read("r %x %d" % (off, n))

    def wr(self, off, val):
        a = self.l.ask("w %x %x" % (off, val & 0xFFFFFFFF))
        if a != "ok":
            raise Fault("the station's clock stands still: register %x may not have taken %x. Write it again when the clock is back" % (off, val) if a.split()[-1:] == ["lost"] else "a write was answered with %r" % a)

    def wait(self, us):
        self.l.ask("s %d" % us)

    # ---- time
    def now(self):
        self.wr(0x28, 4)
        return tuple(self.rds(0x30, 2))

    def set(self, sec, tick=0):
        self.wr(0x20, sec), self.wr(0x24, tick), self.wr(0x28, 1)

    def slip(self, ticks):
        self.wr(0x2C, ticks), self.wr(0x28, 2)

    # ---- the stamper
    def inputs(self, mask):
        self.en = mask
        self.wr(0x40, mask)

    def calibrate(self, mask, log2n=20, step_us=20000, limit=600):
        """New tables for these inputs from 2^log2n edges, which must come at random against the station's clock."""
        self.wr(0x48, log2n), self.wr(0x44, mask)
        for _ in range(limit):
            self.wait(step_us)
            if not self.rd(0x10) & mask:
                return
        raise Fault("the calibration does not end: %x. Do edges come?" % self.rd(0x10))

    def histogram(self, ch):
        return np.array(self.read("h %x 1024" % (ch << 1)))

    def table(self, ch):
        """What a stamp takes off the time of its picture, in ps, for each count."""
        return np.array(self.read("h %x 1024" % (ch << 1 | 1))) * 2000.0 / 65536

    def flush(self):
        self.wr(0x74, 0)

    def stamps(self, n=4000, step_us=1000, limit=1000):
        """Empties the memory, waits until n stamps are in it, and reads them. More than 4094 need several calls, with gaps between."""
        self.flush()
        for _ in range(limit):
            if self.rd(0x60) >= n:
                break
            self.wait(step_us)
        s = Stamps(self.read("f %d" % n))
        if len(s) != n or (s.ch >= self.nch).any() or (s.tick >= self.ticks).any():
            raise Fault("%d stamps were asked for, and %d came, or some that cannot be: an input over %d, a tick over the second's end" % (n, len(s), self.nch - 1))
        return s

    # ---- the outputs
    def rest(self):
        """Every output low, its queue empty, and the pads given back."""
        self.l.ask("z")

    def out(self, k, mode, inv=0, period=None, high=None, start=0, fine=0, same=0):
        o = 0x100 + 0x40 * k
        if period:
            self.wr(o + 4, period), self.wr(o + 8, period // 2 if high is None else high), self.wr(o + 0xC, (period - start) % period)
        self.wr(o + 0x10, fine), self.wr(o + 0x14, same), self.wr(o, self.MODES[mode] | inv << 8)

    def retimed(self, k, period, high=None, start=0, fine=0):
        """A wave for a jack behind a 250 MHz flip-flop: CLK OUT (output 4) and PPS OUT (output 5) of the card. The flip-flop looks at its data once in 4 ns, so the rise and the fall must stand
        at the same place in those 4 ns. 10 MHz of 50 and 50 ns has one of them in the middle and the other 2 ns away, on the clock's own edge, whatever `start` and `fine` are: that edge
        would leave now 4 ns early, now not. So 10 MHz is 48 ns high and 52 low; the rise, which carries the time, is untouched. `start` and `fine` then move both edges to the middle."""
        high = period // 8 * 4 if high is None else high
        if period % 4 or high % 4 or not 0 < high < period:
            raise ValueError("behind a 250 MHz flip-flop a period and its high part are multiples of 4 ns, not %s and %s" % (period, high))
        self.out(k, "wave", period=period, high=high, start=start, fine=fine)

    def fine(self, k, tap):
        self.wr(0x110 + 0x40 * k, tap)

    def edge(self, k, sec, ns, level, fine=0):
        """An edge at a whole ns of a second, and `fine` steps later."""
        o = 0x100 + 0x40 * k
        self.wr(o + 0x20, sec), self.wr(o + 0x24, ns >> 3), self.wr(o + 0x28, level << 16 | fine << 4 | ns & 7)

    def learned(self, k, ns8, taps, fine_ps):
        """What was measured of output k: how late each of the eight ns of a tick leaves (ps), and what the fine delay adds at these taps (ps, from 0 up)."""
        x = np.arange(512)
        x = x[x <= taps[-1]]
        self.places[k] = np.asarray(ns8, float), np.interp(x, taps, fine_ps)

    def learn(self, k, ch, second, taps=range(0, 512, 8), n=1000, step_us=1000):
        """Measures output k by input ch, which must see it, after a calibration, and keeps the result. Every ns of a tick is scanned with the whole fine delay and the readings are averaged:
        one place alone is read with the error of the one or two counts it falls on, up to 30 ps (BOARD_TEST.md, 2026-12-30). `second()` waits until a new second has begun: a wave takes its
        phase then. The other output of the same pair must be at rest. Returns ns8, fine and the readings (8 rows), in ps. It leaves the output on `wave`, the inputs on ch alone."""
        taps, y = np.asarray(list(taps)), []
        self.inputs(1 << ch)
        for j in range(8):
            self.fine(k, 0), self.out(k, "wave", period=1000, start=j), second()
            row = []
            for t in taps:
                self.fine(k, int(t)), self.wait(20)
                s = self.stamps(n, step_us).of(ch)
                x = s.tick % 125 * float(TICK) + s.sub * SUB
                row.append(((x - x[0] + 5e5) % 1e6 - 5e5 + x[0]).mean())
            y.append(np.unwrap(row, period=1e6) - 1000 * j)
        self.fine(k, 0)
        y = np.array(y)
        y = y - np.round((y[:, :1] - y[0, 0]) / 1e6) * 1e6
        ns8, fine = y.mean(1) - y.mean(), y.mean(0) - y.mean()
        self.learned(k, ns8, taps, fine - fine[0])
        return ns8, fine - fine[0], y

    def place(self, k, ps):
        """The whole ns and the tap that bring output k nearest to `ps` after a second; ns may be -1: the second before."""
        ns8, fine = self.places[k]
        best = None
        for n in range(int(ps // 1000) - 1, int(ps // 1000) + 1):                  # the fine delay reaches over more than a ns, so a ns that leaves late has one before it
            e = n * 1000.0 + ns8[n & 7] + fine - ps
            f = int(np.abs(e).argmin())
            if best is None or abs(e[f]) < abs(best[2]):
                best = n, f, float(e[f])
        return best

    def edge_ps(self, k, sec, ps, level):
        """An edge at any time, with what was learned of output k. Returns what is left between it and the time asked for, ps."""
        n, f, e = self.place(k, ps)
        self.edge(k, sec - (n < 0), n % (self.ticks * 8), level, f)
        return e

    def edges_done(self, k):
        """What became of the single edges of output k. waiting: those in the queue and the one that is already on its way to the pad."""
        x, q = self.rd(0x130 + 0x40 * k), self.rd(0x12C + 0x40 * k)
        return {"sent": x & 0xFFFF, "late": x >> 16, "waiting": (q & 31) + (q >> 5 & 1)}

    # ---- IRIG-B
    def irig_send(self, sec, y, ddd, hh, mm, ss, cf=0):
        """The station's second `sec` (half a second ahead or more) is this time."""
        def bcd(x):
            return int(str(x), 16)
        leap = y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)
        self.wr(0x304, bcd(hh) << 16 | bcd(mm) << 8 | bcd(ss)), self.wr(0x308, int(leap) << 31 | bcd(y % 100) << 16 | bcd(ddd)), self.wr(0x30C, hh * 3600 + mm * 60 + ss)
        self.wr(0x310, sec), self.wr(0x314, cf), self.wr(0x300, 1), self.wr(0x318, 1)

    def irig_status(self):
        x = self.rd(0x31C)
        return {"running": x & 1, "waiting": x >> 1 & 1, "lost": x >> 2 & 1}

    def irig_read(self):
        """The last whole frame: its time, and the tick of its first rise by the station's clock."""
        a = self.rds(0x344, 7)
        b = self.rds(0x344, 7)
        if a != b:
            a = self.rds(0x344, 7)
        f = a[0] | a[1] << 32 | a[2] << 64 | (a[3] & 15) << 96
        s = self.rd(0x35C)
        return dict(irig_decode(f), sec=a[4], tick=a[5], frames=s & 0xFFFF, errors=s >> 16 & 0xFFF, locked=s >> 31)


def irig_edge(stamps, frame, ticks=125_000_000, near=6):
    """Which stamp of the reader's input is the first rise of this frame: its number in `stamps`, or None."""
    d = (stamps.sec - frame["sec"]) * ticks + stamps.tick - frame["tick"]          # the reader sees the edge some ticks later
    i = np.nonzero(np.abs(d) <= near)[0]
    return int(i[0]) if len(i) == 1 else None


def irig_decode(f):
    """The hundred places of a frame, place k in bit k, as RCC 200-04 has format B."""
    def n(*at):                                                    # (place, weight) of the lowest of a run of bits, and how many
        return sum(((f >> p) & ((1 << c) - 1)) * w for p, c, w in at)
    return {"ss": n((1, 4, 1), (6, 3, 10)), "mm": n((10, 4, 1), (15, 3, 10)), "hh": n((20, 4, 1), (25, 2, 10)), "ddd": n((30, 4, 1), (35, 4, 10), (40, 2, 100)),
            "yy": n((50, 4, 1), (55, 4, 10)), "cf": n((60, 9, 1), (70, 9, 512)), "sod": n((80, 9, 1), (90, 8, 512))}
