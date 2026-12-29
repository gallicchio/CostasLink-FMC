#!/usr/bin/env python3
"""The whole way of an answer through the FPGA's logic, simulated: a table that software fills (answers.v), the settling delay (settle.v), the silence after an answer (quiet.v).

    ~/.local/micromamba/envs/em/bin/python gateware/fastpath/link_check.py [runs]      needs iverilog on the PATH; some seconds. Writes link_check.json

Noisy messages of the 5 x 5 grid, as the board's own chains bring them to the comparators (settle_check.py), and four tables one after the other in one run:
  1. nothing loaded: no message may be answered;
  2. a table of random answers, a twelve-bit word for each of the 24 messages (eight transmit pairs and four triggers), loaded while the link idles;
  3. another, loaded entry by entry WHILE messages come in: until its last entry is written each answer may be the old word or the new one, and nothing else;
  4. the second table with one wrong word in it, judged by the right one: the check must find just that message, each time.
Right is the message's own word and nothing else between two idles."""
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import settle_check as SC                                               # noqa: E402

REST, STAGES = 0x0A5, 13                                                # the word of an empty table; 13 gates: settled for 1.5 ns
WORD = 300                                                              # ps between two writes: any time will do in simulation; software takes microseconds


def main():
    runs = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    os.makedirs(SC.OUT, exist_ok=True)
    subprocess.run([SC.shutil.which("iverilog"), "-g2012", "-Ptb.SKEW=%d" % SC.SKEW, "-o", os.path.join(SC.OUT, "tb_link")]
                   + [os.path.join(HERE, f) for f in ("tb_luts.v", "tb_link.v", "answers.v", "settle.v", "quiet.v")], check=True)
    rng = np.random.default_rng(7)
    grid = [int(SC.pattern(i, q)) for i, q in SC.M.messages(2)]
    assert len(set(grid)) == 24 and SC.IDLE not in grid
    idle = 0x3C3                                                        # the idle's word, not the empty table's

    def table():
        words = [int(x) for x in rng.permutation(4096)[:26] if x not in (idle, REST)][:24]
        return dict(zip(grid, words))

    one, two = table(), table()
    bad = dict(two)
    hurt = grid[5]
    bad[hurt] ^= 0x010
    lines, want, at = [], [], 0.0
    # each part: how it is loaded, then `runs` times each message
    for name, tab in (("empty", None), ("first", one), ("second", two), ("one wrong word", bad)):
        entries = [] if tab is None else [(a, idle) for a in range(256) if a not in tab] + list(tab.items())
        ev, said, end = SC.edges(2, 25.0, runs, rng)
        if name == "second":                                            # one entry after each message's beginning, at any moment of it
            for (a, v), (t0, _) in zip(tab.items(), said):
                lines.append((at + t0 + float(rng.uniform(0, 40000)), "w %02x %03x" % (a, v)))
            done = at + said[len(tab)][0]
        else:
            for i, (a, v) in enumerate(entries):
                lines.append((at + 1000 + WORD * i, "w %02x %03x" % (a, v)))
            at += 1000 + WORD * len(entries) + 20000
            done = at
        lines += [(at + t, "e %02x 0" % w) for t, w in ev]
        for t0, m in said:
            words = {REST} if tab is None else {(two if tab is bad else tab)[m]} if at + t0 >= done else {tab[m], one[m]}
            want.append((at + t0, name if at + t0 >= done or tab is None else "second, while it is loaded", words, m))
        at += end + 200000
    lines.sort(key=lambda x: x[0])
    a, b = os.path.join(SC.OUT, "link.in"), os.path.join(SC.OUT, "link.out")
    with open(a, "w") as h:
        h.writelines("%d %s\n" % x for x in lines)
    subprocess.run([SC.shutil.which("vvp"), os.path.join(SC.OUT, "tb_link"), "+in=link.in", "+out=link.out", "+stages=%d" % STAGES], check=True, cwd=SC.OUT, stdout=subprocess.DEVNULL)
    out = [(int(x[0]), int(x[2], 16)) for x in (ln.split() for ln in open(b)) if "x" not in x[2]]
    t = np.array([o[0] for o in out])
    edges = np.array([x[0] for x in lines if x[1][0] == "e"])
    res, lat = {}, []
    for (t0, name, words, m), t1 in zip(want, [w[0] for w in want[1:]] + [at]):
        part = [v for _, v in out[np.searchsorted(t, t0):np.searchsorted(t, t1)]]
        rest = REST if name == "empty" else idle
        seen = [v for v in part if v not in (rest, idle)]
        ok = not seen if name == "empty" else len(set(seen)) == 1 and seen[0] in words and len(seen) == 1
        r = res.setdefault(name, dict(messages=0, right=0, wrong_word_found=0))
        r["messages"] += 1
        r["right"] += ok
        if name == "one wrong word" and m == hurt:
            r["wrong_word_found"] += not ok and seen == [bad[m]]
        if ok and seen:
            lat.append(out[np.searchsorted(t, t0):][[v for v in part].index(seen[0])][0] - edges[np.searchsorted(edges, t0)])
    for k, r in res.items():
        print("%-28s %4d messages, %4d right" % (k + ":", r["messages"], r["right"]) + (", the wrong word seen %d times of %d" % (r["wrong_word_found"], runs) if k == "one wrong word" else ""))
    good = all(r["right"] == r["messages"] - (runs if k == "one wrong word" else 0) for k, r in res.items()) and res["one wrong word"]["wrong_word_found"] == runs
    print("first edge to answer: %.2f to %.2f ns (gates of 0.15 ns, %d of them)" % (min(lat) / 1000, max(lat) / 1000, STAGES))
    json.dump(dict(what="simulated: gateware/fastpath/link_check.py", stages=STAGES, parts=res, first_edge_to_answer_ns=[round(min(lat) / 1000, 2), round(max(lat) / 1000, 2)]),
              open(os.path.join(HERE, "link_check.json"), "w"), indent=1)
    print("link_check:", "PASS" if good else "FAIL")
    return not good


if __name__ == "__main__":
    sys.exit(main())
