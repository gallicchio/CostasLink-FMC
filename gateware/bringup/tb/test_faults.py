#!/usr/bin/env python3
"""test_faults.py - does the bring-up program notice when the board is wrong? One fault at a time goes into the netlist, and sw/clfmc.py's acceptance run
(the self-test and every connector, on 12 V from the DC jack) goes against it, and then its check on the carrier's 12 V.

    python3 gateware/bringup/tb/test_faults.py [-j 5] [--only TEXT]        writes build/bsim/faults.txt

The faults: every pin the board's model asks for, open; every two neighbouring ones of a chip exchanged; every line of the connector held low and held high; every
resistor that sets a voltage or a level, twice its value, and missing. Caught means that the program stopped with a named fault or that the simulated board saw a rule
broken. What is not caught is listed with the reason, if one is written in KNOWN; a fault without one fails this test.
"""
import argparse
import collections
import concurrent.futures
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
UP = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(UP))
OUT = os.path.join(ROOT, "build", "bsim")
sys.path.insert(0, os.path.join(UP, "sim"))
sys.path.insert(0, os.path.join(UP, "sw"))
import prepare                                                                    # noqa: E402

# Not caught, and why no program can: "pattern  ->  reason". Anything else that is not caught is work to do.
KNOWN = [ln.split("  ->  ") for ln in r"""
^open U(1160|2[1-5]0)\.(IN|OUT)/  ->  the supply's neighbouring pin of the same name carries the current
^open U(9\d\d|10\d0|650)\.(VCC|DRVDD|AVDD)/  ->  another supply pin of the same name carries the current
^open U\d+\.PG/  ->  the "good" output of one supply: it shows only when that supply fails
^open U400\.A[345]/  ->  an unused input, grounded; open it floats, and nothing reads it
^exchanged .*\(unconnected.*, unconnected  ->  two pins that nothing uses
^exchanged U1220\.Ch1[45] and Ch1[34]  ->  three thermistors at one temperature; they part when the PA warms
^exchanged U1220\.Ch[76] and Ch[65]  ->  the same volts at both channels
(U1210\.|SIG_BAR|LED\d?_|R121[1-7] )  ->  LEDs: the acceptance run lights them in turn, and an eye has to see it
^(R1208|R869|R879|R1200|R1204|R1205|R1206|R1209|R1210|R205|R355|R209|R501|R502|R521|R522|R795|R407|R403|R104|R1207|R660|R780|R781|R630|R404|R402|R401|R400|R1400) of twice  ->  a pull-up or pull-down of twice the value holds its line as well
""".strip().splitlines()]


def ask(folder, lines):
    p = subprocess.run([os.path.join(OUT, "bsim"), folder], input="\n".join(lines) + "\n", capture_output=True, text=True, timeout=60)
    return p.stdout.splitlines()[1:]


def faults(rows):
    used = [tuple(x.split(" ", 1)) for x in ask(OUT, ["! used"])[0].split(";")]
    by = collections.defaultdict(dict)
    for i, (r, v, p, f, n) in enumerate(rows):
        by[r].setdefault(f, []).append(i)
        by[r].setdefault(p, []).append(i)
    pins = collections.defaultdict(set)
    for r, p in used:
        for i in by[r].get(p, []):
            pins[r].add(i)
    out = []
    for r in sorted(pins):
        ix = sorted(pins[r], key=lambda i: (len(rows[i][2]), rows[i][2]))
        for i in ix:
            if not rows[i][4].startswith("unconnected"):
                out.append(("open %s.%s/%s (%s)" % (r, rows[i][3], rows[i][2], rows[i][4]), {i: "open_%s_%s" % (r, rows[i][2])}, {}, None))
        num = {int(rows[i][2]): i for i in ix if rows[i][2].isdigit()}
        for k in sorted(num):
            a, b = num[k], num.get(k + 1)
            if b is not None and rows[a][4] != rows[b][4] and r[0] == "U":
                out.append(("exchanged %s.%s and %s (%s, %s)" % (r, rows[a][3], rows[b][3], rows[a][4], rows[b][4]), {a: rows[b][4], b: rows[a][4]}, {}, None))
    for s, p, n in prepare.connector():
        for q in (p, n):
            if q != "-":
                net = next(x[4] for x in rows if x[0] == "J101" and x[2] == q)
                out += [("%s held at %s V" % (net, v), {}, {}, (v, net)) for v in ("0", "2.5")]
    # resistors on the nets the model works with
    nets = {rows[i][4] for r in pins for i in pins[r]}
    seen = set()
    for r, v, p, f, n in rows:
        if re.match(r"R\d+$", r) and n in nets and n not in ("GND",) and r not in seen:
            seen.add(r)
            if not rows[by[r]["1"][0]][4] == rows[by[r]["2"][0]][4]:
                out.append(("%s of twice %s (%s, %s)" % (r, v, rows[by[r]["1"][0]][4], rows[by[r]["2"][0]][4]), {}, {r: "%g" % (2 * prepare.ohms(v))}, None))
                out.append(("%s missing (%s, %s)" % (r, rows[by[r]["1"][0]][4], rows[by[r]["2"][0]][4]), {}, {r: None}, None))
    return out


def run(job):
    k, (name, move, val, stuck), rows = job
    d = os.path.join(OUT, "f", str(k))
    new = [(r, val.get(r, v), p, f, move.get(i, n)) for i, (r, v, p, f, n) in enumerate(rows) if val.get(r, v) is not None]
    try:
        prepare.write(new, d)
        if stuck:
            open(os.path.join(d, "nets.txt"), "a").write("STUCK %s - - %s\n" % stuck)
        for b in ("bsim",):
            if not os.path.exists(os.path.join(d, b)):
                os.symlink(os.path.join(OUT, b), os.path.join(d, b))
        for how in (["--jack", "--load", "acceptance"], ["check"]):                  # once from the DC jack with everything, then the short run on the carrier's 12 V
            p = subprocess.run([sys.executable, os.path.join(UP, "sw", "clfmc.py"), "--sim", d] + how, capture_output=True, text=True, timeout=100)
            t = p.stdout
            if p.returncode or "own complaints: none" not in t:
                break
    except subprocess.TimeoutExpired:
        return name, "TIME", ""
    except Exception as e:                                                        # a netlist that cannot be solved is not a result
        return name, "BROKE", repr(e)[:150]
    s = re.search(r"STOPPED: (.*)", t)
    c = re.search(r"own complaints: (.*)", t)
    if s:
        return name, "stopped", s.group(1)
    if p.returncode:
        return name, "CRASH", (p.stderr.strip().splitlines() or ["?"])[-1][:150]
    if c and c.group(1) != "none":
        return name, "seen by the model only", c.group(1)[:150]
    return name, "NOT CAUGHT", ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-j", type=int, default=5), ap.add_argument("--only", default="")
    ap.add_argument("--again", metavar="FILE", help="only the faults that this earlier faults.txt has as not caught; the others keep their line")
    a = ap.parse_args()
    rows = prepare.pins(os.path.join(ROOT, "hardware", "checks", "netlist.net"))
    fs = [f for f in faults(rows) if a.only in f[0]]
    kept = []
    if a.again:
        old = {ln[25:95].strip() if len(ln[25:]) > 70 and ln[95] == " " else ln[25:].split("  ")[0].strip(): ln.rstrip("\n") for ln in open(a.again)}
        kept = [old[f[0]] for f in fs if f[0] in old and not old[f[0]].lower().startswith("not caught")]
        fs = [f for f in fs if f[0] not in old or old[f[0]].lower().startswith("not caught")]
        print("%d faults again, %d kept from %s" % (len(fs), len(kept), a.again))
    base = run((0, ("no fault", {}, {}, None), rows))
    print("without a fault: %s" % (base[1] if base[1] != "NOT CAUGHT" else "passes"))
    if base[1] != "NOT CAUGHT":
        print(base)
        return 1
    with concurrent.futures.ThreadPoolExecutor(a.j) as ex:
        res = list(ex.map(run, [(k + 1, f, rows) for k, f in enumerate(fs)]))
    n = collections.Counter(ln[:24].strip() for ln in kept)
    bad, lines = [], list(kept)
    for name, how, what in res:
        why = next((w for t, w in KNOWN if re.search(t, name)), None) if how in ("NOT CAUGHT", "seen by the model only") else None
        if how == "NOT CAUGHT" and why:
            how = "not caught, known"
            what = why
        n[how] += 1
        lines.append("%-24s %-70s %s" % (how, name, what))
        if how.isupper():
            bad.append(lines[-1])
    with open(os.path.join(OUT, "faults.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(bad))
    print("test_faults: %d faults: %s" % (len(res) + len(kept), ", ".join("%d %s" % (v, k) for k, v in n.most_common())))
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
