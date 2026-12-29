#!/usr/bin/env python3
"""The settling delay as Vivado placed and routed it (run_settle.tcl), simulated with Vivado's delays on every gate and wire, against the concept
model's noisy messages of the 5 x 5 grid. Slow and fast corner side by side.

    ~/.local/micromamba/envs/em/bin/python gateware/fastpath/settle_routed.py [build directory] [runs]      about a minute

Twelve outputs do not switch at the same picosecond, so a wrong pattern counts only if it stands longer than SKEW. Writes settle_routed.json.
"""
import json
import os
import re
import shutil
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import settle_check as S                                                # noqa: E402

BIN = os.path.expanduser("~/Downloads/Xilinx/Vivado/2022.1/bin/")
IDLE = 0x33


def tables():
    src = open(os.path.join(HERE, "fastpath_settle.v")).read()
    t = [int(x, 16) for x in re.findall(r"256'h([0-9A-F]{64})", src)][::-1]
    assert len(t) == 12
    return lambda w: sum(((t[k] >> w) & 1) << k for k in range(12))


def fold(src, dst):
    """Vivado 2022.1's simulator applies the wires' delays and the pads', and leaves out those of the logic cells (seen on a single LUT3 with an SDF of one
    line). So each logic cell's delay from a pin to its output is added to the wire that ends at that pin, which times it the same."""
    s = open(src).read()
    own, n = {}, 0
    for cell in s.split("(CELL \n")[1:]:
        kind, inst = re.search(r'\(CELLTYPE "(\w+)"\)', cell), re.search(r"\(INSTANCE (\S+)\)", cell)
        if kind and inst and re.match(r"LUT\d|MUXF\d|CARRY", kind.group(1)):
            for pin, d in re.findall(r"\(IOPATH (\S+) O \( *([\d.:]+)\)", cell):
                own[inst.group(1) + "/" + pin] = [float(x) for x in d.split(":")]

    def wire(m):
        nonlocal n
        if m.group(2) not in own:
            return m.group(0)
        n += 1
        t = "(%s)" % ":".join("%.1f" % (float(a) + b) for a, b in zip(m.group(3).split(":"), own[m.group(2)]))
        return "(INTERCONNECT %s %s %s %s)" % (m.group(1), m.group(2), t, t)
    s = re.sub(r"\(INTERCONNECT (\S+) (\S+) \( *([\d.:]+)\) \( *[\d.:]+\)\)", wire, s)
    open(dst, "w").write(s)
    assert n > 0.9 * len(own) > 400, "the delay file does not read as expected: %d of %d" % (n, len(own))
    return n, len(own)


def sh(cmd, cwd):
    r = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if r.returncode or "ERROR" in r.stdout:
        sys.exit("%s\n%s" % (" ".join(cmd), r.stdout[-3000:]))


def judge(ev, said, end, out, T, skew):
    yt, yv = np.array([int(o[0]) for o in out]), [o[2] for o in out]
    et = np.array([e[0] for e in ev])
    idle = "%03x" % T(IDLE)
    good = wrong = none = 0
    lat, longest = [], 0
    for (t0, want), t1 in zip(said, [s[0] for s in said[1:]] + [end + S.GAP]):
        a, b = np.searchsorted(yt, t0), np.searchsorted(yt, t1)
        w = "%03x" % T(want)
        seg = [(yt[i], yv[i], (yt[i + 1] if i + 1 < len(yt) else t1) - yt[i]) for i in range(a, b)]
        hit = [s for s in seg if s[1] == w and s[2] > 3000]
        bad = max([s[2] for s in seg if s[1] not in (w, idle)] or [0])
        longest = max(longest, int(bad))
        if bad > skew:
            wrong += 1
        elif hit:
            good += 1
            lat.append(hit[0][0] - et[np.searchsorted(et, t0)])
        else:
            none += 1
    return dict(messages=len(said), right=good, another_pattern=wrong, nothing=none, longest_other_pattern_ps=longest,
                first_edge_to_answer_ns=[round(float(v) / 1000, 2) for v in np.percentile(lat, (1, 50, 99))] if lat else None)


def main():
    d = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "build", "fastpath", "settle_j5"))
    runs = int(sys.argv[2]) if len(sys.argv) > 2 else 8
    T = tables()
    rng = np.random.default_rng(2)
    ev, said, end = S.edges(2, 25.0, runs, rng)
    said = [m for m in said]
    res = dict(what="simulated: Vivado's routed netlist with its delays, 5 x 5 grid, idle 25 dB", corners={})
    jobs = []
    for c in ("slow", "fast"):
        w = os.path.join(d, "sim_" + c)
        os.makedirs(w, exist_ok=True)
        print("%s corner: %d wires carry their gate's delay too, of %d gate inputs" % ((c,) + fold(os.path.join(d, c + ".sdf"), os.path.join(w, "folded.sdf"))))
        sh([BIN + "xvlog", "-sv", os.path.join(d, "timesim.v"), os.path.join(HERE, "tb_settle_routed.v"), os.path.join(BIN, "..", "data", "verilog", "src", "glbl.v")], w)
        sh([BIN + "xelab", "-L", "simprims_ver", "-L", "secureip", "-transport_int_delays", "-pulse_r", "0", "-pulse_int_r", "0", "-maxdelay" if c == "slow" else "-mindelay",
            "-sdfroot", "/tb/dut", "-sdfmax" if c == "slow" else "-sdfmin", "/tb/dut=" + os.path.join(w, "folded.sdf"), "tb", "glbl", "-s", "sim"], w)
        for n in (0, 4, 6, 8, 10, 12, 16):
            v = os.path.join(w, "n%d" % n)                              # a folder each: xsim keeps a script of its own beside the snapshot
            shutil.rmtree(v, ignore_errors=True)
            shutil.copytree(os.path.join(w, "xsim.dir"), os.path.join(v, "xsim.dir"))
            with open(os.path.join(v, "ev.in"), "w") as h:
                h.writelines("%d %02x\n" % e for e in ev)
            jobs.append((c, n, v, subprocess.Popen([BIN + "xsim", "sim", "-R", "-testplusarg", "in=ev.in", "-testplusarg", "out=o%d.txt" % n, "-testplusarg", "stages=%d" % n, "-log", "x%d.log" % n],
                                                   cwd=v, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)))
            if len(jobs) % 4 == 0:
                [j[3].wait() for j in jobs]
    [j[3].wait() for j in jobs]
    for c, n, w, _ in jobs:
        out = [ln.split() for ln in open(os.path.join(w, "o%d.txt" % n))]
        r = judge(ev, said, end, out, T, 450 if c == "slow" else 250)
        res["corners"].setdefault(c, {})[str(n)] = r
        print("%s corner, %-15s: %3d messages, right %3d, another pattern %3d (longest %4d ps), nothing %d; first edge to answer %s ns" % (
            c, "%d stages" % n if n else "the plain table", r["messages"], r["right"], r["another_pattern"], r["longest_other_pattern_ps"], r["nothing"], r["first_edge_to_answer_ns"]))
    json.dump(res, open(os.path.join(HERE, "settle_routed.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
