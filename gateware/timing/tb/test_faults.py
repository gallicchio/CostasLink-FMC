#!/usr/bin/env python3
"""test_faults.py - do the tests see a fault? One line of the gateware is changed at a time, in a copy under build/, the simulators are built from the copy, and test_timing.py must fail.
    python3 gateware/timing/tb/test_faults.py [numbers of faults]          JOBS=5: so many at a time, each in its own copy"""
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
UP = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(UP))
OUT = os.path.join(ROOT, "build", "timing_faults")
FAULTS = [
    ("tdc_chan.v", "ph <= (tg1 != tg2) ? 2'd2", "ph <= (tg1 != tg2) ? 2'd1", "the picture's number is one off"),
    ("tdc_chan.v", "b0 <= 2'd0 - e;", "b0 <= e;", "the pictures in a tick are in the wrong order"),
    ("tdc_chan.v", "find ? 2'd3 : rest", "find ? 2'd0 : rest", "the held picture may be overwritten"),
    ("tdc_cal.v", "mid <= {cum, 1'b0} + {1'b0, hq2};", "mid <= {cum, 1'b0};", "the lower edge of a count, not its middle"),
    ("tdc_cal.v", "lwa <= {~bank, a}", "lwa <= {bank, a}", "the new table is written into the one in use"),
    ("tdc_cal.v", "if (n[lg])", "if (n[lg-1])", "half the edges"),
    ("stamps.v", "LATE = 27'd6", "LATE = 27'd7", "a tick late"),
    ("stamps.v", "s0 <= sec - 32'd1", "s0 <= sec", "the second's border, first place"),
    ("stamps.v", "s2 <= s1 - 32'd1", "s2 <= s1", "the second's border, second place"),
    ("stamps.v", "+ {2'b00, off[17:0] != 18'd0}", "", "the borrow from the tick"),
    ("stamps.v", "full <= 1'b1; end", "full <= 1'b0; end", "the memory does not stop when it is full"),
    ("timebase.v", "under = n < 29'sd0", "under = 1'b0", "a slip back over a second's start"),
    ("out_chan.v", "(i - ne < hs)", "1'b0", "a wave high over its period's end"),
    ("out_chan.v", "i >= nb", "i > nb", "an edge one ns late"),
    ("out_chan.v", "GUARD: if (g == 4'd0)", "GUARD: if (1'b1)", "the fine delay moves before the edge has gone"),
    ("out_chan.v", "eqs && after_t", "1'b0 && after_t", "a late edge in the same second waits for ever"),
    ("out_chan.v", "x = {8{ir[1]}}", "x = {8{ir[0]}}", "IRIG-B a tick early"),
    ("irig_tx.v", "leap ? 10'h366 : 10'h365", "10'h365", "a leap year"),
    ("irig_tx.v", "h == 6'h23 && m == 7'h59 && s == 7'h59", "1'b0", "the second of the day goes on over midnight"),
    ("irig_tx.v", "running <= 1'b0; lost <= 1'b1;", "lost <= 1'b1;", "the code goes on after the time has jumped"),
    ("irig_rx.v", "long_ != (idx == 7'd100 || ten == 4'd9)", "1'b0", "marks in wrong places are taken"),
    ("bus_cross.v", "if (t[TO] || (ack_s", "if ((ack_s", "the bus waits for ever for a clock that stands"),
    ("bus_cross.v", "a_ <= awaddr; d_ <= wdata; we <= 1'b1; req <= ~req; cancel <= 1'b0; end", "a_ <= awaddr; d_ <= wdata; we <= 1'b1; req <= ~req; end", "the withdrawal of a lost write withdraws the next ones too"),
    ("out_chan.v", "if (lev && !o_lev) begin", "if (1'b0) begin", "a late fall is dropped, and the output stays high"),
    ("out_chan.v", "waiting < 5'd15 || (waiting == 5'd15 && !ev[71])", "waiting != 5'd16", "a rise takes the queue's last place, and its fall is refused"),
    ("out_chan.v", "now_ <= 1'b0; gone <= 1'b0; eb <= 8'd0; eb1 <= 8'd0; end", "end", "an edge leaves at the tick in which the queue is emptied"),
    ("stamps.v", "if (flush || hush) begin wp", "if (flush) begin wp", "stamps on their way come after the memory was emptied"),
    ("stamps.v", "sum = sum + {4'd0, miss_q[i]}", "sum = sum | {4'd0, miss_q[i]}", "stamps lost in one tick count as one"),
    ("bus_cross.v", "wr_en <= we & ~cancel_s", "wr_en <= we", "a write that was called lost is done when the clock is back"),
    ("bus_cross.v", "gone <= gone + 16'd1;", "gone <= gone;", "a lost write is called done"),
    ("bus_cross.v", "blind <= blind + 16'd1;", "blind <= blind;", "a read without an answer is taken for a number"),
    ("out_chan.v", "armed = st == SETTLE || st == ARMED;", "armed = 1'b0;", "an edge on its way to the pad is not told"),
    ("clock_alive.v", "wire bad = quiet[5] || !lk;", "wire bad = !lk;", "the pads stay driven when the station's clock stops"),
]


def one(i):
    """Plant fault i in a copy of its own, build it, run the tests: the names of the tests that fail."""
    f, a, b, what = FAULTS[i]
    out = os.path.join(OUT, str(i))
    shutil.rmtree(out, ignore_errors=True)
    for d in ("gateware/timing", "gateware/bringup/rtl"):
        shutil.copytree(os.path.join(ROOT, d), os.path.join(out, d), ignore=shutil.ignore_patterns("__pycache__"))
    p = os.path.join(out, "gateware", "timing", "rtl", f)
    s = open(p).read()
    assert s.count(a) == 1, (f, a, s.count(a))
    open(p, "w").write(s.replace(a, b))
    sim = os.path.join(out, "build", "timing_sim")
    r = subprocess.run([os.path.join(out, "gateware/timing/tb/build.sh")], capture_output=True, text=True, env={k: v for k, v in os.environ.items() if k not in ("SIM_OUT", "RTL", "PER")})
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    try:
        r = subprocess.run([sys.executable, os.path.join(HERE, "test_timing.py"), "--first"], capture_output=True, text=True, env=dict(os.environ, TIMING_SIM=sim), timeout=900)
        seen = [x.split()[1] for x in r.stdout.splitlines() if x.startswith("FAULT")]
        assert seen or " passed" in r.stdout, r.stdout[-2000:] + r.stderr[-2000:]
    except subprocess.TimeoutExpired:
        seen = ["(no end)"]
    shutil.rmtree(out, ignore_errors=True)
    print("%2d %-13s %-66s %s" % (i, f, what, "seen by " + " ".join(seen) if seen else "NOT SEEN"), flush=True)
    return bool(seen)


def main():
    todo = [i for i in range(len(FAULTS)) if not sys.argv[1:] or str(i) in sys.argv[1:]]
    with ThreadPoolExecutor(int(os.environ.get("JOBS", 5))) as pool:
        seen = list(pool.map(one, todo))
    print("%d of %d seen" % (sum(seen), len(seen)))
    return len(seen) - sum(seen)


if __name__ == "__main__":
    sys.exit(main())
