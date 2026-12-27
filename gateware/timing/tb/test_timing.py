#!/usr/bin/env python3
"""test_timing.py - the timing core without hardware: sw/timing.py and sw/timing_io.c against nocard_core.v in the simulator (tsim.cpp), which knows when each edge truly came.

    gateware/timing/tb/build.sh; python3 gateware/timing/tb/test_timing.py [NAME ...]

What this shows: the logic. Every stamp is held against the true time of its edge, every output's edge against the time asked for, over the borders of ticks and seconds. What it cannot show: how wide the
taps are and how they stand in a real chip, jitter, the first registers' bad moments (metastability), whether a real serializer and its fine delay do as ser_usp.v expects. The delay line, the serializer
and the pads are models here, by the same author as the gateware.
"""
import os
import sys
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
    assert [m.rd(8) for _ in range(3)] == [0xDEAD0008] * 3
    m.wr(8, 5), m.wr(8, 6)
    m.l.ask("! set stop 0")
    m.wait(5)
    got = [m.rd(8) for _ in range(3)]
    assert got[1:] == [0x1234] * 2, got                                           # the first may still belong to the time without a clock; the writes were lost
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
    assert x["waiting"] >= 15 and x["late"] == 0, x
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
    names = sys.argv[1:] or [k for k in globals() if k.startswith("t_")]
    bad = 0
    for k in names:
        try:
            globals()[k]()
            print("ok     %s" % k, flush=True)
        except (AssertionError, Fault, IndexError, ValueError):
            bad += 1
            print("FAULT  %s\n%s" % (k, traceback.format_exc(limit=3)), flush=True)
    print("%d of %d passed" % (len(names) - bad, len(names)))
    return bad


if __name__ == "__main__":
    sys.exit(main())
