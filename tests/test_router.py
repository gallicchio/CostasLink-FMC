#!/usr/bin/env python3
"""tools/multi_route.cpp on boards small enough to know the answer.

    python3 tests/test_router.py [SOURCE.cpp]

  1. A ground pad with no room for a via on it: the path must leave the pad and end at the nearest place a via may stand.
  2. A ground pad of one cell with another net already laid under it, so that the via on it is contested and dear. The
     router of 2026-12-26 raised the cost of the pad's own cell to the via's price. A step away and back cost less, so the
     pad was "reached" from its neighbour and the neighbour from the pad: the path had no end and filled the computer's
     memory (82 GB) before the kernel stopped it.
  2b. A ground pad of many cells with room for a via on each: the via goes on the pad, without a track.
  2c. A via that stands already, with no ring on the inner layers (the board leaves out rings that join nothing): an inner
     track goes round its hole, 0.2 mm off. Until 2026-12-26 the input named only the hole, for other vias, and tracks ran
     through it: 90 shorts on a board the router called done.
  2d. One net with three pads in a row: its own vias stand 0.25 mm hole to hole, or are one via.
  3. Two nets that must cross: both are joined, with a via, and share no room.

The router runs under a limit of 2 GB of address space, so that a path without an end stops this test and nothing else.
"""
import math
import os
import resource
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = 0.05


def cap():
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))


def route(exe, d, text, iters):
    src, out = os.path.join(d, "in.txt"), os.path.join(d, "out.txt")
    open(src, "w").write(text)
    if os.path.exists(out):
        os.remove(out)
    r = subprocess.run([exe, src, out, str(iters)], preexec_fn=cap, capture_output=True, text=True, timeout=120)
    if not os.path.exists(out):
        return r, None
    nets, name = {}, None
    for ln in open(out):
        w = ln.split()
        if w[0] == "net":
            name = w[1]
            nets[name] = {"fails": int(w[2]), "shares": int(w[3]), "paths": []}
        else:
            q = list(map(int, w[4:]))
            nets[name]["paths"].append([tuple(q[i:i + 3]) for i in range(0, len(q), 3)])
    return r, nets


BOX = "size 6.00 6.00\noutline 8 0 0 6 0 6 6 0 6\n"


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "tools", "multi_route.cpp")
    bad = []

    def ok(what, good, seen):
        print("  %-4s %s: %s" % ("ok" if good else "FAIL", what, seen))
        if not good:
            bad.append(what)
    with tempfile.TemporaryDirectory() as d:
        exe = os.path.join(d, "multi_route")
        subprocess.run(["g++", "-O2", "-std=c++17", "-o", exe, src], check=True)
        # a hole at the pad keeps vias 0.25 mm from its wall: r 0.3 + 0.25 + 0.125 + 0.012 = 0.687 mm from its centre
        r, n = route(exe, d, BOX + "own 3.0 3.0 0.3\nnet 1 2 0 1 25 GND@0 1 1 0 3.00 3.00\n", 1)
        ok("ground pad: the router ends by itself", r.returncode == 0 and n is not None, "exit %d %s" % (r.returncode, r.stderr.strip()[-90:]))
        if n:
            p = n["GND@0"]["paths"][0]
            ends = [(c[1] * S, c[2] * S) for c in (p[0], p[-1])]
            far = math.dist(ends[1], (3, 3))
            ok("ground pad: the path starts on the pad", ends[0] == (3.0, 3.0), ends[0])
            ok("ground pad: the via stands where it may, and no farther than it must", 0.687 <= far < 0.80, "%.3f mm" % far)
            ok("ground pad: no cell twice", len(set(p)) == len(p) <= 17, "%d cells" % len(p))
        # net A goes straight under the pad on In5
        r, n = route(exe, d, BOX + "net 2 0 0 0 8 A 2 1 3 1.00 3.00 1 3 5.00 3.00\nnet 1 2 0 1 1 GND@0 1 1 0 3.00 3.00\n", 30)
        ok("contested via: the router ends by itself", r.returncode == 0 and n is not None, "exit %d %s" % (r.returncode, r.stderr.strip()[-90:]))
        if n:
            p = n["GND@0"]["paths"][0]
            ok("contested via: nothing shared, no cell twice", len(set(p)) == len(p) and all(not q["fails"] and not q["shares"] for q in n.values()), "%d cells" % len(p))
        pad = " ".join("0 %.2f %.2f" % (2.75 + S * a, 2.75 + S * b) for a in range(11) for b in range(11))
        r, n = route(exe, d, BOX + "net 1 2 0 1 1 GND@0 1 121 %s\n" % pad, 1)
        ok("wide pad: the via goes straight on it", n is not None and len(n["GND@0"]["paths"][0]) == 1, "%s cells" % (n and len(n["GND@0"]["paths"][0])))
        r, n = route(exe, d, BOX + "item 0 1 5 7 3 3.0 3.0 0.125\nown 3.0 3.0 0.125\nnet 2 0 0 0 2 A 2 1 1 1.00 3.00 1 1 5.00 3.00\n", 1)
        near = min(math.dist((c[1] * S, c[2] * S), (3, 3)) for c in n["A"]["paths"][0]) if n else 0
        ok("a standing via's hole: the inner track goes round", 0.375 <= near < 0.5, "%.3f mm" % near)
        r, n = route(exe, d, BOX + "item 0 0 0 1 5 0.6 3 5.4 3 0.1\nnet 2 0 0 0 27 A 4 1 0 2.60 2.70 1 0 3.40 2.70 1 0 2.70 3.30 1 0 3.30 3.30\n", 10)
        vs = {q[i][1:] for q in n["A"]["paths"] for i in range(1, len(q)) if q[i][0] != q[i - 1][0]}
        gap = min([math.dist(a, b) * S for a in vs for b in vs if a != b] or [9])
        ok("one net's vias keep their distance", not n["A"]["fails"] and gap >= 0.5, "%d vias, %.2f mm" % (len(vs), gap))
        # net A left to right on the top, net B top to bottom, its pads on the top too
        r, n = route(exe, d, BOX + "item 0 0 0 1 5 0.6 3 5.4 3 0.1\nnet 2 0 0 0 27 B 2 1 0 3.00 1.00 1 0 3.00 5.00\n"
                     "net 3 0 0 0 27 C 2 1 0 1.00 2.00 1 0 5.00 2.00\n", 30)
        ok("crossing: the router ends by itself", r.returncode == 0 and n is not None, "exit %d" % r.returncode)
        if n:
            ok("crossing: joined, nothing shared", all(not q["fails"] and not q["shares"] for q in n.values()), {k: (q["fails"], q["shares"]) for k, q in n.items()})
            p = n["B"]["paths"][0]
            ok("crossing: B changes layer to pass the fixed track", len({c[0] for c in p}) > 1, sorted({c[0] for c in p}))
    print("router: %s" % ("%d FAILED" % len(bad) if bad else "all as expected"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
