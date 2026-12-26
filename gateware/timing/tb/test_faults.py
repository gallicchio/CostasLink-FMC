#!/usr/bin/env python3
"""test_faults.py - do the tests see a fault? One line of the gateware is changed at a time, in a copy under build/, the simulators are built from the copy, and test_timing.py must fail."""
import os
import shutil
import subprocess
import sys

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
    ("bus_cross.v", "if (ack_s == req) begin a_ <= awaddr; d_ <= wdata; we <= 1'b1; req <= ~req; end", "begin a_ <= awaddr; d_ <= wdata; we <= 1'b1; if (ack_s == req) req <= ~req; end", "an access under way is overwritten"),
]


def main():
    only = sys.argv[1:]
    missed = n = 0
    for i, (f, a, b, what) in enumerate(FAULTS):
        if what is None or (only and str(i) not in only):
            continue
        shutil.rmtree(OUT, ignore_errors=True)
        for d in ("gateware/timing", "gateware/bringup/rtl"):
            shutil.copytree(os.path.join(ROOT, d), os.path.join(OUT, d), ignore=shutil.ignore_patterns("__pycache__"))
        p = os.path.join(OUT, "gateware", "timing", "rtl", f)
        s = open(p).read()
        assert s.count(a) == 1, (f, a, s.count(a))
        open(p, "w").write(s.replace(a, b))
        sim = os.path.join(OUT, "build", "timing_sim")
        r = subprocess.run([os.path.join(OUT, "gateware/timing/tb/build.sh")], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
        try:
            r = subprocess.run([sys.executable, os.path.join(HERE, "test_timing.py")], capture_output=True, text=True, env=dict(os.environ, TIMING_SIM=sim), timeout=400)
            seen = [x.split()[1] for x in r.stdout.splitlines() if x.startswith("FAULT")]
        except subprocess.TimeoutExpired:
            seen = ["(no end)"]
        n += 1
        missed += not seen
        print("%2d %-13s %-66s %s" % (i, f, what, "seen by " + " ".join(seen) if seen else "NOT SEEN"), flush=True)
    shutil.rmtree(OUT, ignore_errors=True)
    print("%d of %d seen" % (n - missed, n))
    return missed


if __name__ == "__main__":
    sys.exit(main())
