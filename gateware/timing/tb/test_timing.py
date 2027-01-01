#!/usr/bin/env python3
"""test_timing.py - the timing core without hardware: sw/timing.py and sw/timing_io.c against nocard_core.v in the simulator (tsim.cpp), which knows when each edge truly came.

    gateware/timing/tb/build.sh; python3 gateware/timing/tb/test_timing.py [NAME ...]

What this shows: the logic. Every stamp is held against the true time of its edge, every output's edge against the time asked for, over the borders of ticks and seconds. What it cannot show: how wide the
taps are and how they stand in a real chip, jitter, the first registers' bad moments (metastability), whether a real serializer and its fine delay do as ser_usp.v expects. The delay line, the serializer
and the pads are models here, by the same author as the gateware.
"""
import os
import signal
import struct
import subprocess
import sys
import tempfile
import time
import traceback

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
SIM = os.environ.get("TIMING_SIM", os.path.join(ROOT, "build", "timing_sim"))
sys.path.insert(0, os.path.join(HERE, "..", "sw"))
from timing import Fault, Link, Stamps, Timing, irig_edge                                   # noqa: E402

NS = 1000.0


def bench(kind="true", **sets):
    m = Timing(Link([os.path.join(SIM, kind)]), 125_000_000 if kind == "true" else 125_000)
    for k, v in sets.items():
        assert m.l.ask("! set %s %g" % (k, v)) == "ok"
    return m


def truth(m, k):
    """The source's edges since the last call, as (seconds since the simulator began, ps in the second)."""
    e = [x.split(":") for x in m.l.ask("! edges %d" % k).split()]
    return np.array([int(a) for a, _ in e], float), np.array([int(b) / 1000 for _, b in e])


def against(s, e, second=1e12):
    """Each stamp minus the nearest true edge, ps."""
    a, b = s.sec * second + s.ps, np.sort(e[0] * second + e[1])
    i = np.clip(np.searchsorted(b, a), 1, len(b) - 1)
    i = np.where(np.abs(a - b[i - 1]) < np.abs(a - b[i]), i - 1, i)
    return a - b[i]


def t_bus():
    m = bench()
    rng = np.random.default_rng(1)
    for _ in range(100):
        a, b = (int(x) for x in rng.integers(0, 2 ** 32, 2))
        m.wr(8, a), m.wr(0x20, b)
        assert (m.rd(8), m.rd(0x20)) == (a, b)
    assert m.rd(0xF00) == 0xDEAD0F00 and m.rd(0x8F0) == 0xDEAD08F0


def t_stopped_clock():
    """The station's clock stops: reads say DEAD, the bus lives, and all is well when it comes back."""
    m = bench()
    m.wr(8, 0x1234)
    m.l.ask("! set stop 1")
    assert [m.l.ask("r 8") for _ in range(3)] == ["dead0008 lost"] * 3
    for x in (5, 6):
        assert m.l.ask("w 8 %x" % x) == "ok lost"
    m.l.ask("! set stop 0")
    m.wait(5)
    assert [m.rd(8) for _ in range(3)] == [0x1234] * 3                            # the writes were lost
    m.wr(8, 77)
    assert m.rd(8) == 77


def t_time():
    m = bench("short")
    m.set(41, 124_000)
    m.wait(20)
    s, t = m.now()
    assert s == 42 and 1000 < t < 5000, (s, t)
    for by, ds in ((5000, 0), (-5000, 0), (124_000, 1), (-124_000, -1)):
        s0, t0 = m.now()
        m.slip(by)
        s1, t1 = m.now()
        d = (s1 - s0) * 125_000 + t1 - t0 - by
        assert 0 < d < 600, (by, d)
    m.set(0xFFFFFFFF, 124_990)
    m.wait(2)
    assert m.now()[0] == 0


def t_stamps():
    """Each of four different lines, after its calibration with jitter on the edges, gives the true time but for a constant, over a whole tick and all four pictures in it."""
    m = bench(jitter=3)
    m.inputs(15), m.wr(0x804, 97), m.calibrate(15, 14, 200)
    assert m.rd(0x54) == 1
    m.l.ask("! set jitter 0")
    m.wait(5)
    truth(m, 0), m.wait(2)
    s = m.stamps(4000, 100)
    e = truth(m, 0)
    assert len(s) == 4000
    for k in range(4):
        a = s.of(k)
        d = against(a, e)
        assert len(a) > 990 and 0 < d.mean() < 40 and d.std() < 5 and np.abs(d - d.mean()).max() < 25, (k, len(a), d.mean(), d.std(), np.abs(d - d.mean()).max())
        assert np.ptp(a.sub) > 0.99 * 2 ** 18
        f = np.histogram(a.sub, 4, (0, 2 ** 18))[0]
        assert f.min() > 200, f
    x, y = s.of(0), s.of(3)
    n = min(len(x), len(y))
    d = x.ps[:n] - y.ps[:n]
    assert d.std() < 7, d.std()


def t_calibration():
    """The histogram has every edge, the table is its running sum, and the taps' widths come out as the model has them."""
    m = bench(jitter=2)
    m.inputs(3), m.wr(0x804, 97), m.calibrate(3, 15, 500)
    h, t = m.histogram(1), m.table(1)
    assert h.sum() == 2 ** 15, h.sum()
    want = (np.cumsum(h) - h / 2) * 2000 / 2 ** 15
    assert np.abs(t - want).max() < 0.04, np.abs(t - want).max()
    assert m.rd(0x54) == 1
    m.wr(0x4C, 2 << 11), m.rd(0x50)
    assert m.rd(0x54) == 0, "input 2 was not asked"
    assert 380 < np.count_nonzero(h) < 448
    # and while one runs, stamps still come, with the old table
    m.wr(0x48, 16), m.wr(0x44, 1)
    s = m.stamps(200, 50)
    assert len(s) == 200 and m.rd(0x10) & 1
    assert np.abs(against(s.of(1), truth(m, 0))).max() < 60


def t_seconds_border():
    """Stamps right before and after a second's start have the right second."""
    m = bench("short")
    m.inputs(1), m.wr(0x804, 100), m.calibrate(1, 13, 200)                       # a third of a microsecond apart; 5 us of a "second" of 1000 us are near its border
    m.set(100)
    m.wait(1500)
    s0 = m.now()[0]
    near = 0
    for _ in range(12):
        m.wait(700), truth(m, 0), m.wait(2)
        s = m.stamps(1500, 50)
        e = truth(m, 0)
        off = np.unique(s.sec)[0] - np.arange(e[0].min(), e[0].max() + 1)             # the simulator counts its own seconds: the shift by whole ones that fits best
        d = min((against(s, (e[0] + o, e[1]), 1e9) for o in off), key=lambda d: np.abs(d).max())
        assert np.abs(d).max() < 60, np.abs(d).max()
        assert s.ps.max() < 1e9 and s.ps.min() >= 0
        near += int((s.ps < 1e6).sum() + (s.ps > 0.999e9).sum())
    assert near > 20 and s.sec.max() > s0, near
    # and one edge a second, walked over the border by 3 ns at a time
    pads(m, 1)
    m.wr(0x800, 2)
    shift = None
    for ns in range(-120, 60, 3):
        m.out(0, "wave", period=1_000_000, high=100, start=ns % 1_000_000), m.wait(1000)
        m.wait((125_000 + 62_500 - m.now()[1]) % 125_000 // 125)                       # the middle of a second
        truth(m, 2), m.flush(), m.wait(1000)
        s, e = Stamps([int(v, 16) for v in m.l.ask("f 10").split()]), truth(m, 2)
        assert len(s) == 1 and len(e[0]) == 1, (ns, len(s), len(e[0]))
        d = (s.sec[0] - e[0][0]) * 1e9 + s.ps[0] - e[1][0]
        shift = round(d / 1e9) if shift is None else shift
        assert abs(d - shift * 1e9) < 60, (ns, s.sec[0], s.ps[0], e)


def t_stepped_clock():
    """The stepped clock moves by 11.905 ps a step: the stamps follow it."""
    m = bench()
    m.inputs(3), m.calibrate(3, 14, 200)
    m.wr(0x810, 25), m.wr(0x800, 0x5)
    p = []
    for k in range(40):
        s = m.stamps(20, 10).of(0)
        p.append(np.median((s.tick * 8000 + s.sub * 8000 / 2 ** 18) % 200000))
        m.wr(0x808, 17), m.wait(20)
        assert m.rd(0x80C) == 0 and m.rd(0x808) == 17 * (k + 1)
    p = np.unwrap(np.array(p), period=200000)
    r = p - np.arange(40) * 17 * 2000 / 168
    assert np.abs(r - r.mean()).max() < 25 and r.std() < 8, (r.std(), np.abs(r - r.mean()).max())


def t_memory():
    """The memory fills and stops; what is in it has no gap; emptied, it goes on. A queue that overflows is counted."""
    m = bench()
    m.inputs(15), m.wr(0x804, 97), m.calibrate(15, 13, 200)
    m.flush(), m.wait(600)
    assert m.rd(0x60) == 4095 and m.rd(0x10) >> 31 == 1 and m.rd(0x64) == 0, (m.rd(0x60), m.rd(0x10), m.rd(0x64))
    s = m.stamps(4094, 100)
    for k in range(4):
        d = np.diff(s.of(k).ps)
        assert np.abs(d - 97 / 0.3 * 1000 * (1 - 7.3e-6)).max() < 60
    m.wr(0x804, 6), m.flush(), m.wait(20)                                        # an edge every 20 ns on four inputs: 5 ticks for a stamp are too many
    assert m.rd(0x64) > 0
    m.wr(0x804, 97), m.wait(5), m.flush()
    assert len(m.stamps(100, 50)) == 100 and m.rd(0x64) == 0


def t_fast():
    """Edges every 4 ns, twice as many as the stamper takes: what it gives is still right (the memory takes one in 56 ns)."""
    m = bench()
    m.inputs(1), m.wr(0x804, 97), m.calibrate(1, 13, 200)
    m.out(0, "same", same=0x33), m.wr(0x818, 1), m.wr(0x800, 2), m.wait(5)
    s = m.stamps(300, 20)
    p = s.ps % 4000
    assert np.ptp((p - p[0] + 2000) % 4000) < 1, np.ptp((p - p[0] + 2000) % 4000)
    m.out(0, "same", same=0x0F), m.wait(5)
    s = m.stamps(300, 20)
    assert np.ptp((s.ps % 8000 - s.ps[0] % 8000 + 4000) % 8000) < 1 and np.diff(s.tick).max() < 9, np.diff(s.tick)[:10]


def pads(m, on=15):
    m.wr(0x818, on)
    m.wait(3)
    for k in range(12):
        truth(m, k)


def t_waves():
    """10 MHz, one pulse a second, 1 kHz with a start and a width; 125 and 250 MHz as standing patterns; the fine delay; turned over."""
    m = bench("short")
    pads(m)
    m.out(0, "wave", period=100), m.out(1, "wave", period=1_000_000, high=10_000), m.out(2, "wave", period=1000, high=3, start=990), m.out(3, "wave", period=1_000_000, high=5, start=3, fine=100)
    m.wait(1100)                                                                  # a wave takes its phase from the next second on
    pads(m)
    m.wait(3500)
    a, af, b, bf, c, cf, d, df = (truth(m, k) for k in (2, 8, 3, 9, 4, 10, 5, 11))
    lat = np.median(b[1])                                                         # the pulse's rise is asked for at 0: this is the way out
    assert 1000 < lat < 12000, lat
    assert len(b[1]) >= 3 and np.ptp(b[1]) == 0 and np.ptp(bf[1]) == 0 and abs(bf[1][-1] - b[1][-1] - 10_000 * NS) < 0.01
    x = a[1][-4000:] - lat
    assert np.abs((x + 500) % (100 * NS) - 500).max() < 0.01 and np.all(np.diff(x)[np.diff(x) > 0] == 100 * NS)
    x = af[1][-4000:] - lat
    assert np.abs((x + 500) % (100 * NS) - 50 * NS - 500).max() < 0.01
    x = c[1][-1500:] - lat
    assert np.abs(x % (1000 * NS) - 990 * NS).max() < 0.01, x[:4]
    x = cf[1][-1500:] - lat
    assert np.abs(x % (1000 * NS) - 993 * NS).max() < 0.01, x[:4]                  # high over the period's end is t_waves_over_the_end
    assert abs(d[1][-1] - lat - 3 * NS - 430) < 0.01 and abs(df[1][-1] - d[1][-1] - 5 * NS) < 0.01
    m.out(0, "same", same=0x0F), m.out(1, "same", same=0x33), m.out(2, "wave", period=1000, high=20, start=990), m.out(3, "wave", inv=1, period=1_000_000, high=10_000)
    m.wait(1100)
    for k in range(12):
        truth(m, k)
    m.wait(1100)
    a, b, c, cf, d, df = (truth(m, k) for k in (2, 3, 4, 10, 5, 11))
    assert np.all(np.diff(a[1])[-1000:] == 8 * NS) and np.all(np.diff(b[1])[-1000:] == 4 * NS)
    assert abs((a[1][-1] - lat) % (8 * NS)) < 0.01 and abs((b[1][-1] - lat) % (4 * NS)) < 0.01
    assert np.abs((c[1] - lat) % (1000 * NS) - 990 * NS).max() < 0.01 and np.abs((cf[1] - lat) % (1000 * NS) - 10 * NS).max() < 0.01
    assert abs(df[1][-1] - lat) < 0.01 and abs(d[1][-1] - lat - 10_000 * NS) < 0.01


def t_slip_over_the_fall():
    """The clock is slipped over the time of a fall that stands armed, by one tick and by more, at every tick around it: the pulse ends all the same."""
    m = bench("short")
    pads(m, 1)
    m.out(0, "edges")

    def go(ahead, by):
        s, t = m.now()
        if t > 110_000:
            m.wait(150)
            s, t = m.now()
        m.edge(0, s, (t + 200) * 8, 1), m.edge(0, s, (t + 200 + ahead) * 8, 0)
        while m.now()[1] < t + 205:
            pass
        m.slip(by)
        took = m.now()[1] - by - t - 200
        m.wait(10)
        return took, m.rd(0x81C) & 1
    d = int(np.mean([go(1000, 1)[0] for _ in range(5)]))                           # so many ticks after the rise the slip is done
    bad, n = 0, 0
    for by in (1, 2, 30):
        for k in range(50):
            _, high = go(max(30, d - 35 + k), by)
            n += 1
            if high:
                bad += 1
                m.out(0, "low"), m.out(0, "edges")
    assert not bad, "high for good after %d of %d" % (bad, n)
    assert m.edges_done(0)["late"] >= 3, "no slip went over a fall: the test looks at nothing"


def t_lost_reads():
    """Without the station's clock a count, a time and a stamp are not numbers, and nothing takes them for some; afterwards all is as before."""
    m = bench()
    m.inputs(15), m.wait(20)
    m.l.ask("! set stop 1")
    for f in (lambda: m.rd(0x60), m.now, lambda: m.stamps(5), lambda: m.table(0), lambda: m.edges_done(0), lambda: m.read("f 2")):
        try:
            x = f()
        except Fault as e:
            assert "clock" in str(e), e
            continue
        raise AssertionError("taken for an answer: %r" % (x,))
    m.l.ask("! set stop 0"), m.wait(5)
    assert len(m.stamps(20)) == 20


def t_let_go():
    """The end of the program on the board: every output low, whatever it was doing, and its pad no longer driven."""
    m = bench("short")
    for mode in ("same", "wave", "edges"):
        pads(m, 1)
        m.out(0, mode, same=255, period=1000, high=990)
        if mode == "edges":
            s, _ = m.now()
            m.edge(0, s + 1, 1000, 1), m.edge(0, s + 2, 0, 0), m.wait(1100)
        m.wait(3)
        assert m.rd(0x81C) & 1 or mode == "wave"
        m.rest(), m.wait(2)
        assert m.rd(0x818) == 0 and not m.rd(0x81C) & 1 and m.edges_done(0)["waiting"] == 0
        pads(m, 1)                                                                   # driven again, it is still low: the output itself was put to rest, not only its pad
        m.wait(3)
        assert not m.rd(0x81C) & 1, mode


def t_flush_race():
    """An output's queue is emptied at the very tick in which an edge leaves, some ticks before and after it: the output is low afterwards, always, and stays so."""
    m = bench("short")
    pads(m, 1)
    m.out(0, "edges")
    def go(ahead):
        """A pulse of 200 ns that begins so many ticks after now, and the queue emptied as soon as it is in. Returns how many ticks that took."""
        s, t = m.now()
        if t > 120_000:
            m.wait(60)
            s, t = m.now()
        m.edge(0, s, (t + ahead) * 8, 1), m.edge(0, s, (t + ahead + 25) * 8, 0), m.wr(0x12C, 0)
        took = m.now()[1] - t
        m.wait(3)
        return took
    d, bad = [go(2000) for _ in range(5)], 0
    for k in range(200):
        go(int(np.mean(d)) - 25 + k % 25)
        if m.rd(0x81C) & 1:
            bad += 1
            m.out(0, "low"), m.out(0, "edges")
    assert not bad, "high for good after %d of 200" % bad


def t_flush_inputs():
    """What the stamper had seen before it was emptied does not come afterwards, out of its inner queues; and every stamp is either there or counted as lost."""
    m = bench()
    m.inputs(15), m.wr(0x804, 97), m.calibrate(15, 13, 200)
    m.inputs(0), m.wait(5), m.flush(), m.wait(5), truth(m, 0)
    assert m.rd(0x60) == 0
    m.wr(0x804, 6), m.inputs(15), m.wait(12), m.inputs(0)
    n = len(truth(m, 0)[1])
    m.wait(20)
    have, lost = m.rd(0x60), m.rd(0x64)
    assert lost > 500 and abs(have + lost - 4 * n) < 0.03 * 4 * n, (have, lost, 4 * n)     # the edges between the two switches are not all seen: some 0.1 us at either end
    m.inputs(15), m.wait(3), m.inputs(0), m.flush(), m.wait(20)
    assert m.rd(0x60) == 0, "%d old stamps after the memory was emptied" % m.rd(0x60)


def t_helper_ends():
    """sw/timing_io.c with its real main(), on a file in place of the board's memory: however it ends, its outputs are at rest afterwards. Ctrl-C is its own only where nobody above it keeps that."""
    d = tempfile.mkdtemp(dir=SIM)
    src = '#include <fcntl.h>\n#include <signal.h>\n#include <stdio.h>\n#include <unistd.h>\n#define open(p, f) open("mem.bin", O_RDWR)\n#include "%s"\n' % os.path.join(os.path.dirname(HERE), "sw", "timing_io.c")
    subprocess.run(["gcc", "-O2", "-Wall", "-x", "c", "-", "-o", os.path.join(d, "io")], input=src, text=True, check=True)
    mem = os.path.join(d, "mem.bin")

    def start(**k):
        m = bytearray(65536)
        for at, v in ((0, 0x54494D45), (0x0C, 2 << 24), (0x87C, 0x43415244)):
            struct.pack_into("<I", m, at, v)
        open(mem, "wb").write(m)
        h = subprocess.Popen([os.path.join(d, "io"), "0"], cwd=d, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, **k)
        assert h.stdout.readline() == "timing_io 1\n"
        for x in ("w 100 1", "w 140 1", "w 804 1"):
            h.stdin.write(x + "\n"), h.stdin.flush()
            assert h.stdout.readline() == "ok\n"
        return h

    def rest():
        m = open(mem, "rb").read()
        return [struct.unpack_from("<I", m, at)[0] for at in (0x100, 0x140, 0x804)]

    bad = []
    for how in ("end", "TERM", "HUP", "INT", "TERM in a wait", "nobody reads"):
        h = start()
        if how == "end":
            h.stdin.close()
        elif how == "nobody reads":
            h.stdout.close(), h.stdin.write("r 0\nr 0\n"), h.stdin.flush()
        else:
            if "wait" in how:
                h.stdin.write("s 20000000\n"), h.stdin.flush(), time.sleep(0.2)
            h.send_signal(getattr(signal, "SIG" + how.split()[0]))
        try:
            h.wait(3)
        except subprocess.TimeoutExpired:
            bad.append("%s: it does not end" % how), h.kill(), h.wait()
        if rest() != [0, 0, 0]:
            bad.append("%s: outputs left at %s" % (how, rest()))
    h = start(preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_IGN))
    h.send_signal(signal.SIGINT), time.sleep(0.2)
    if h.poll() is not None:
        bad.append("an ignored Ctrl-C ends it")
    h.kill(), h.wait()
    assert not bad, "; ".join(bad)


def t_benches():
    """Two small parts that the whole core's simulation does not have: which card is there (tb_rev.v), and the clock generator started again after an outage (tb_relock.v)."""
    path = os.environ["PATH"] + ":" + os.environ.get("OSS_CAD", os.path.expanduser("~/mudd/133electronics/icepi-zero-dac-adc/tools/oss-cad-suite/bin"))
    for tb, parts in (("tb_rev", ["../bringup/rtl/card_rev.v"]), ("tb_relock", ["rtl/relock.v"])):
        out = os.path.join(SIM, tb + ".vvp")
        subprocess.run(["iverilog", "-g2012", "-o", out] + [os.path.join(os.path.dirname(HERE), x) for x in ["tb/%s.v" % tb, "../bringup/rtl/cdc.v"] + parts], check=True, env=dict(os.environ, PATH=path))
        t = subprocess.run(["vvp", out], capture_output=True, text=True, env=dict(os.environ, PATH=path)).stdout
        assert "ok: 0 wrong" in t and "FAULT" not in t, t


def t_lost_writes():
    """A write while the station's clock stands still is answered as lost, and is not done later, when the clock is back: neither the first nor the next."""
    for n in (1, 2, 3):
        m = bench()
        m.wr(8, 0x1234), m.wait(2)
        m.l.ask("! set stop 1")
        for k in range(n):
            try:
                m.wr(8, 5 + k)
            except Fault:
                continue
            raise AssertionError("a write without a clock was called done")
        m.l.ask("! set stop 0"), m.wait(5)
        if n < 3:                                                                  # the third time a write is the first to come after the clock
            assert m.rd(8) == 0x1234, "%x" % m.rd(8)
        m.wr(8, 77)
        assert m.rd(8) == 77


def t_clock_dies():
    """The station's clock stops while an output is high: the pad is let go within a microsecond, and the card's pull-down takes it low. When the clock is back it stays so until it is asked for again."""
    m = bench()
    pads(m, 1)
    m.out(0, "same", same=0xFF), m.wait(2)
    assert m.rd(0x81C) & 1
    truth(m, 8)
    m.l.ask("! set stop 1"), m.wait(1)
    assert len(truth(m, 8)[1]) == 1, "still high without a clock"
    m.l.ask("! set stop 0"), m.wait(20)
    assert not m.rd(0x81C) & 1 and m.rd(0x818) == 0, "it came back by itself"
    m.wr(0x818, 1), m.wait(2)
    assert m.rd(0x81C) & 1


def t_retimed():
    """What the card's 250 MHz flip-flops see: sampled every 4 ns with the worst error that leaves 1 ns to either side, a retimed 10 MHz is the same wave at every phase but one ns in four; plain 10 MHz is not."""
    m = bench("short")
    pads(m, 1)

    def places(ask):
        ask(), m.wait(1100), truth(m, 2), truth(m, 8), m.wait(20)
        r, f = truth(m, 2)[1], truth(m, 8)[1]
        assert len(r) > 100 and len(f) > 100
        return set(np.round(r / NS).astype(int) % 4) | set(np.round(f / NS).astype(int) % 4), np.unique(np.round(np.diff(r[-50:]) / NS))
    got, period = places(lambda: m.retimed(0, 100))
    assert len(got) == 1 and period.tolist() == [100], (got, period)
    got, _ = places(lambda: m.out(0, "wave", period=100))
    assert len(got) == 2, got                                                     # the fault that `retimed` is for
    for bad in ((100, 50), (1_000_000, 10_001), (10, None)):
        try:
            m.retimed(0, *bad)
        except ValueError:
            continue
        raise AssertionError("%s was taken" % (bad,))


def t_edges():
    """Single edges leave at their own times, to the ns and the fine step, over a second's border; late ones are dropped and counted; the queue holds 16."""
    m = bench("short")
    pads(m, 1)
    m.out(1, "wave", period=1_000_000, high=10_000)
    m.out(0, "edges")
    m.wait(2100)
    pads(m, 3)
    m.wait(1100)
    lat = np.median(truth(m, 3)[1])
    s, _ = m.now()
    rng = np.random.default_rng(3)
    t = s * 1_000_000 + 3_990_000
    want = []
    for i in range(16):
        f = int(rng.integers(0, 512))
        m.edge(0, t // 1_000_000, t % 1_000_000, 1 - i % 2, f), want.append((t, f, 1 - i % 2))
        t += int(rng.integers(200, 1500))
    x = m.edges_done(0)
    assert x["waiting"] == 16 and x["late"] == 0, x                                 # fifteen in the queue and the one on its way to the pad
    base = truth(m, 3)
    m.wait(5200)
    x = m.edges_done(0)
    assert x == {"sent": 16, "late": 0, "waiting": 0}, x
    r, f = truth(m, 2), truth(m, 8)
    base = truth(m, 3)
    off = m.now()[0] - base[0].max()                                              # the simulator counts its own seconds
    assert len(r[0]) == 8 and len(f[0]) == 8
    for e, lev in ((r, 1), (f, 0)):
        got = np.sort((e[0] + round(off)) * 1e9 + e[1] - lat)
        w = np.array([a * NS + b * 4.3 for a, b, c in want if c == lev])
        d = got - w
        d -= round(d.mean() / 1e9) * 1e9                                          # whole seconds: see `off`
        assert np.abs(d).max() < 0.2, d
    m.wait((125_000 + 30_000 - m.now()[1]) % 125_000 // 125)                        # well inside a second: a late one of the same second must go at once, not when the second is over
    s, _ = m.now()
    m.edge(0, s - 1, 0, 1), m.edge(0, s, 10, 1), m.wait(3)
    x = m.edges_done(0)
    assert m.now()[0] == s and x == {"sent": 16, "late": 2, "waiting": 0}, x


def t_no_pulse_stays_high():
    """Whatever becomes of its fall, a pulse ends: one shorter than the queue can make, a clock that steps over the fall, a queue too full to take it."""
    m = bench("short")
    pads(m, 1)
    m.out(0, "edges"), m.wait(5)

    def ends():
        r, f = truth(m, 2), truth(m, 8)
        return len(r[0]), len(f[0])
    m.wait((125_000 + 5_000 - m.now()[1]) % 125_000 // 125)
    s, t = m.now()
    t = t * 8 + 300_000
    m.edge(0, s, t, 1), m.edge(0, s, t + 50, 0), m.wait(400)                       # 50 ns: the fall's time is over before it can be armed
    assert ends() == (1, 1) and m.edges_done(0) == {"sent": 1, "late": 1, "waiting": 0}, m.edges_done(0)
    s, t = m.now()
    m.edge(0, s + 1, 1000, 1), m.edge(0, s + 1, 900_000, 0)
    m.wait((125_000 - m.now()[1]) // 125 + 50)
    assert ends() == (1, 0)
    m.slip(-20_000), m.wait(5)                                                     # back by 160 us: nothing to mend, the fall is still to come
    assert ends() == (0, 0)
    m.set(s + 3), m.wait(5)                                                        # forward over the fall
    assert ends() == (0, 1) and m.edges_done(0)["late"] == 2, m.edges_done(0)
    s, _ = m.now()
    for i in range(19):                                                            # the 16th, a fall, fills the queue; what comes then is refused and counted
        m.edge(0, s + 2, 1000 * (i + 1), 1 - i % 2)
    assert m.edges_done(0)["late"] in (4, 5), m.edges_done(0)
    m.wait(3000)
    r, f = ends()
    assert r == f == 8, (r, f, m.edges_done(0))
    m.edge(0, s, 0, 1), m.wait(5)                                                  # a late rise makes nothing
    assert ends() == (0, 0)


def t_place():
    """Edges asked for in ps, from an output whose odd ns leave 20 ps early: without the table they are that far off, with it to half a fine step. Over a second's border too."""
    got = {}
    for known in (0, 1):
        m = bench("short", odd=-20)
        pads(m, 3), m.out(1, "wave", period=1_000_000, high=10_000), m.out(0, "edges"), m.wait(2100)
        lat = np.median(truth(m, 3)[1])
        taps = np.arange(0, 512, 4)
        m.learned(0, [20 * known, 0] * 4, taps, taps * 4.3)
        s, rng = m.now()[0] + 2, np.random.default_rng(6)
        ask = [(s - 1, 1e9 - 1_000_000.0), (s, 0.0), (s, 1_000_000.0 + 1.0)] + [(s, 2_000_000.0 + 1_000_000 * i + float(rng.uniform(0, 8000))) for i in range(5)]
        for a, ps in ask:
            m.edge_ps(0, a, ps, 1)
            t = a * 1_000_000 + int(ps // 1000) + 400
            m.edge(0, t // 1_000_000, t % 1_000_000, 0)
        truth(m, 2), m.wait(3300)
        assert m.edges_done(0) == {"sent": 16, "late": 0, "waiting": 0}
        r = truth(m, 2)
        d = np.sort(r[0] * 1e9 + r[1]) - lat - np.sort([a * 1e9 + b for a, b in ask])
        d -= round(d.mean() / 1e9) * 1e9
        got[known] = np.ptp(d)                                                     # the table's own zero is any: here an edge right at the second needs the ns before it
    assert got[0] > 17 and got[1] < 4.6, got


def t_offsets():
    """Four inputs with delays of their own, taken off: the stamps of one edge agree in the mean, over a second's border too."""
    m = bench(jitter=3)
    m.inputs(15), m.wr(0x804, 97), m.calibrate(15, 14, 200)
    m.wait(5)
    off = np.array([0, 280.0, 335, 402])
    s = m.stamps(4000, 100)
    late = s.less(-off)                                                            # as if the ways to the inputs were so much longer
    d = [late.less(off).of(k).ps[:900] - s.of(k).ps[:900] for k in range(4)]
    assert np.abs(d).max() < 1e-3 and abs((late.of(3).ps - s.of(3).ps).mean() - 402) < 1e-3
    e = object.__new__(Stamps)
    e.__dict__.update(sec=np.array([5, 5]), tick=np.zeros(2, int), sub=np.zeros(2, int), ch=np.array([0, 3]), code=np.zeros(2, int), ps=np.array([100.0, 100.0]))
    e = e.less(off)
    assert e.sec.tolist() == [5, 4] and abs(e.ps[1] - (1e12 - 302)) < 1e-3, (e.sec, e.ps)


FRAME = 100


def frame_bits(yy, ddd, hh, mm, ss, cf):
    """The frame's ones by place, written from the format's table and not from the gateware."""
    b = [0] * FRAME
    for v, places in ((ss % 10, (1, 2, 3, 4)), (ss // 10, (6, 7, 8)), (mm % 10, (10, 11, 12, 13)), (mm // 10, (15, 16, 17)), (hh % 10, (20, 21, 22, 23)), (hh // 10, (25, 26)),
                      (ddd % 10, (30, 31, 32, 33)), (ddd // 10 % 10, (35, 36, 37, 38)), (ddd // 100, (40, 41)), (yy % 10, (50, 51, 52, 53)), (yy // 10, (55, 56, 57, 58)),
                      (cf & 511, tuple(range(60, 69))), (cf >> 9, tuple(range(70, 79))), (3600 * hh + 60 * mm + ss, tuple(range(80, 89)) + tuple(range(90, 98)))):
        for i, p in enumerate(places):
            b[p] = v >> i & 1
    return b


def t_irig_out():
    """The code on the pad, pulse by pulse: widths and places, over the ends of a minute, a day, a plain year and a leap year; it stops and says so when the station's time jumps."""
    for y, last, nxt in ((2026, 365, 27), (2028, 366, 29), (1900 + 100, 366, 1), (2027, 59, 27)):
        m = bench("short")
        m.wr(0x818, 1), m.out(0, "irig"), m.out(1, "wave", period=1_000_000, high=10_000), m.wr(0x818, 3)
        m.wait(2000)
        s = m.now()[0] + 3
        m.irig_send(s, y, last, 23, 59, 57, 0x2A5C3)
        m.wait(500)
        assert m.irig_status()["waiting"] == 1
        for k in range(12):
            truth(m, k)
        m.wait(9000)
        assert m.irig_status() == {"running": 1, "waiting": 0, "lost": 0}
        r, f, pps = truth(m, 2), truth(m, 8), truth(m, 3)
        assert np.ptp(pps[1]) == 0
        r, f = np.sort(r[0] * 1e9 + r[1] - pps[1][0]), np.sort(f[0] * 1e9 + f[1] - pps[1][0])
        r = r[:500]
        w = np.round((f[:500] - r) / 1e7 * 10).astype(int)                         # in "milliseconds" of a microsecond
        assert np.abs(r - r[0] - np.arange(500) * 1e7).max() < 0.01 and r[0] % 1e9 == 0
        for n in range(5):
            ss = 57 + n
            d, hh, mm, yy = (last, 23, 59, y % 100) if ss < 60 else ((1, 0, 0, nxt) if last > 300 else (last + 1, 0, 0, y % 100))
            b = frame_bits(yy, d, hh, mm, ss % 60, 0x2A5C3)
            want = [8 if p == 0 or p % 10 == 9 else 5 if b[p] else 2 for p in range(100)]
            assert list(w[100 * n:100 * n + 100]) == want, (y, n, [(p, a, c) for p, (a, c) in enumerate(zip(w[100 * n:], want)) if a != c][:6])
        m.slip(-1000 if y == 2026 else 125_000 - 7)                                 # the station's time jumps by a second: the code must not go on with a wrong date
        m.wait(2500)
        if y != 2026:
            assert m.irig_status()["lost"] == 1 and m.irig_status()["running"] == 0


def t_irig_loop():
    """Out on a pad, back in through the stamper's input: the frames read right, and the stamp of the second's edge is found by the tick that the reader gives."""
    m = bench("short", jitter=3)
    m.inputs(1), m.wr(0x804, 97), m.calibrate(1, 14, 200)
    m.wr(0x818, 3), m.out(0, "irig"), m.out(1, "wave", period=1_000_000, high=10_000)
    m.wr(0x800, 2)                                                                 # input 0 looks at pad 0
    s = m.now()[0] + 2
    m.irig_send(s, 2027, 45, 7, 8, 9, 5)
    m.wait(5000)
    m.flush()
    m.wait(4000)
    x = m.irig_read()
    n = m.now()[0]
    assert x["locked"] and x["errors"] == 0 and x["frames"] >= 5, x
    assert (x["yy"], x["ddd"], x["hh"], x["mm"], x["cf"]) == (27, 45, 7, 8, 5) and x["ss"] == 9 + x["sec"] - s and x["sod"] == 7 * 3600 + 8 * 60 + x["ss"], (x, s)
    assert x["sec"] in (n - 1, n - 2)
    st = Stamps([int(v, 16) for v in m.l.ask("f 4000").split()])
    i = irig_edge(st, x, m.ticks)
    assert i is not None, (x, st.sec[:3], st.tick[:3])
    pps = truth(m, 3)
    assert abs(st.ps[i] - np.median(pps[1])) < 60, (st.ps[i], np.median(pps[1]))
    # turned over, it does not read; then right again
    e0 = x["frames"]
    m.wr(0x340, 0x100), m.wait(3000)
    y = m.irig_read()
    assert not y["locked"] and y["frames"] <= e0 + 1 and y["errors"] > 0, y
    m.wr(0x340, 0), m.wait(3500)
    x = m.irig_read()
    assert x["locked"] and x["frames"] > e0
    # nothing but marks: no frame is taken from that
    m.wr(0x300, 0), m.out(0, "wave", period=10_000, high=8_000), m.wait(2500)
    n, e = m.irig_read()["frames"], m.irig_read()["errors"]
    m.wait(4000)
    y = m.irig_read()
    assert y["frames"] == n and not y["locked"] and y["errors"] > e + 100, (n, e, y)
    m.out(0, "irig"), m.irig_send(m.now()[0] + 2, 2027, 45, 7, 8, 9, 5), m.wait(5500)
    x = m.irig_read()
    assert x["locked"] and x["frames"] > n and (x["yy"], x["ddd"], x["hh"], x["mm"]) == (27, 45, 7, 8), x
    # the code stops: no lock, and the count of errors says so
    m.wr(0x300, 0), m.wait(300)
    y = m.irig_read()
    assert not y["locked"] and y["errors"] == x["errors"] + 1, (x, y)


def main():
    first = "--first" in sys.argv[1:]                                              # stop at the first test that fails, the long ones last: enough to know that a fault is seen
    names = [k for k in sys.argv[1:] if k != "--first"] or [k for k in globals() if k.startswith("t_")]
    if first:
        names.sort(key=lambda k: k in ("t_irig_loop", "t_seconds_border"))
    bad = 0
    for k in names:
        try:
            globals()[k]()
            print("ok     %s" % k, flush=True)
        except (AssertionError, Fault, IndexError, ValueError):
            bad += 1
            print("FAULT  %s\n%s" % (k, traceback.format_exc(limit=3)), flush=True)
            if first:
                return 1
    print("%d of %d passed" % (len(names) - bad, len(names)))
    return bad


if __name__ == "__main__":
    sys.exit(main())
