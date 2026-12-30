#!/usr/bin/env python3
"""night.py - does what the timing core learned hold through a night? run_timing.py once an hour, with the chip's temperature beside it.

    night.py run --host petalinux@BOARD --until 08:40 --old FILE.json      preflight, listen, load, step 12 once, then a whole run every hour; at the end the keeper's bitstream back
    night.py run --host petalinux@BOARD --until 08:40 --swept              step 14 once, then every hour steps 1, 2 and 13 alone: the outputs' tables, learned over all counts (a minute and a half)
    night.py run --sim build/timing_sim --rounds 2                         the same loop against the simulator (a minute)
    night.py table [FOLDER]                                                what the runs of one night say (default: the newest night in build/zcu102_timing)

The claim on the board is taken and released by hand, before and after. One command that does not come back in time, or a changed boot, ends the night: nothing more is sent to the board then,
not even the way back, because a board that does not answer is for its keeper to look at (BOARD_TEST.md)."""
import argparse, glob, json, os, re, subprocess, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_timing as rt

WARM = "cat /sys/bus/iio/devices/iio:device0/in_temp*_input"


def call(a, *args, secs=400):
    """run_timing.py with these words; its text. Too slow or failed in itself: the night ends."""
    cmd = [sys.executable, os.path.join(HERE, "run_timing.py")] + (["--sim", a.sim] if a.sim else ["--host", a.host]) + list(args)
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=secs, stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout


def warm(a):
    return [int(x) / 1000 for x in rt.ssh(a.host, WARM).split()] if a.host else [0.0]


def night(a):
    out = os.path.join(rt.OUT if not a.sim else a.sim, "night_" + time.strftime("%Y-%m-%d"))
    os.makedirs(out, exist_ok=True)
    note = open(os.path.join(out, "night.log"), "a", buffering=1)

    def say(*x):
        print(time.strftime("%H:%M:%S"), *x, flush=True), print(time.strftime("%Y-%m-%d %H:%M:%S"), *x, file=note)
    end = None
    if a.until:
        h, m = map(int, a.until.split(":"))
        now = time.localtime()
        end = time.mktime((now.tm_year, now.tm_mon, now.tm_mday, h, m, 0, 0, 0, -1))
        end += 86400 * (end < time.time())
    boot = rt.ssh(a.host, "cat /proc/sys/kernel/random/boot_id") if a.host else ""
    if a.host:
        for step in ("preflight", "listen", "load"):
            code, text = call(a, step)
            say(step, "ok" if not code else "FAILED\n" + text[-1500:])
            if code:
                return 1                                                           # the runner has said what stopped it; the keeper's file is not loaded blindly
    if not a.swept:
        code, text = call(a, "run", "--fmc", "--only", "1,2,12", secs=900)
        open(os.path.join(out, "neighbours.txt"), "w").write(text)
        say("step 12:\n    " + "\n    ".join(x.strip() for x in text.splitlines() if " past pad " in x or "fine table" in x or "PASSED" in x))
    if a.swept:
        code, text = call(a, "run", *([] if a.sim else ["--fmc"]), "--only", "1,2,14", secs=900)
        open(os.path.join(out, "partner.txt"), "w").write(text)
        say("step 14:\n    " + "\n    ".join(x.strip() for x in text.splitlines() if "partner's edge" in x or "PASSED" in x))
    n, t = 0, time.time()
    while (end is None or t + 300 < end) and (not a.rounds or n < a.rounds):
        time.sleep(max(0, t - time.time()))
        w0 = warm(a)
        before = set(glob.glob(os.path.join(rt.OUT, "run_*.json")))
        code, text = call(a, "run", *([] if a.sim else ["--fmc"]), *(["--old", a.old] if a.old else []), *(["--only", "1,2,13"] if a.swept else ["--only", "1,2,3"] if a.sim else []), secs=900)
        if a.host and rt.ssh(a.host, "cat /proc/sys/kernel/random/boot_id") != boot:
            say("the board has started anew: the night ends, nothing more is sent"); return 1
        name = os.path.join(out, "%02d" % n)
        open(name + ".txt", "w").write(text)
        new = sorted(set(glob.glob(os.path.join(rt.OUT, "run_*.json"))) - before)
        d = json.load(open(new[-1])) if new and a.host else {}
        json.dump(dict(d, when=time.strftime("%Y-%m-%d %H:%M:%S"), warm=[w0, warm(a)], text_ok=not code), open(name + ".json", "w"))
        say("run %d:" % n, text.strip().splitlines()[-1], "chip", " ".join("%.1f" % x for x in w0), "C")
        n, t = n + 1, t + (3600 if a.host else 1)
    if a.host:
        code, text = call(a, "back")
        say("back:", text.strip().splitlines()[-1])
        return code
    return 0


def table(folder):
    d = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(folder, "[0-9][0-9].json")))]
    if any("map0" in x for x in d):
        return swept([x for x in d if "map0" in x])
    d = [x for x in d if "tap0" in x]
    if not d:
        raise SystemExit("no whole run in " + folder)
    a = d[0]
    print("each run against the first one of the night, ps. table: rms change of the 1 ns steps, pads 0 to 3; fine: largest change of the fine delay's; inputs: largest change of the inputs' delays; edges: rms with no table, own, old")
    for x in d:
        ns = [np.std(np.array(x["ns%d" % p]) - a["ns%d" % p]) for p in range(4)]
        tap = max(np.abs(np.array(x["tap%d" % p]) - a["tap%d" % p]).max() for p in range(4))
        off = np.abs(np.array(x["offsets"]) - a["offsets"]).max()
        ed = [np.std(v) for k, v in x.items() if re.match("edges", k)]
        print("%s  %5.1f C  table %s  fine %4.1f  inputs %4.2f  edges %s  %s" % (x["when"][5:16], max(x["warm"][0]), " ".join("%4.1f" % v for v in ns), tap, off, " ".join("%4.1f" % v for v in ed), "ok" if x["text_ok"] else "NOT PASSED: %s" % x.get("faults")))


def swept(d):
    """Each swept table against the first of the night: on their own, and on the same random edges, the last run's."""
    def learned(x, p):
        y = np.array(x["map%d" % p]).reshape(8, -1)
        return y.mean(1) - y.mean(), y.mean(0) - y.mean()
    pads = [p for p in range(4) if "map%d" % p in d[0]]
    print("each run's tables against the first run's, ps, by pad. ns: rms change of the eight ns; fine: rms and largest change of the fine delay's; edges: rms of the last run's random edges with this run's table")
    for x in d:
        ns, fine, big, ed = [], [], [], []
        for p in pads:
            (a, f), (a0, f0) = learned(x, p), learned(d[0], p)
            n, tap, t = np.array(d[-1]["shots%d" % p]).reshape(-1, 3).T
            ns.append((a - a0).std()), fine.append((f - f0).std()), big.append(np.abs(f - f0).max())
            ed.append((t - a[n.astype(int)] - np.interp(tap, np.arange(0, 512, 512 // len(f)), f)).std())
        print("%s  %5.1f C " % (x["when"][5:16], max(x["warm"][0])) + "  ".join(w + " " + " ".join("%4.*f" % (k, v) for v in vs) for w, vs, k in (("ns", ns, 2), ("fine", fine, 2), ("largest", big, 1), ("edges", ed, 1))) + ("  ok" if x["text_ok"] else "  NOT PASSED: %s" % x.get("faults")))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("run", "table")), ap.add_argument("folder", nargs="?")
    ap.add_argument("--host"), ap.add_argument("--sim"), ap.add_argument("--until"), ap.add_argument("--old"), ap.add_argument("--rounds", type=int, default=0), ap.add_argument("--swept", action="store_true")
    a = ap.parse_args()
    if a.what == "table":
        return table(a.folder or sorted(glob.glob(os.path.join(rt.OUT, "night_*")))[-1])
    if bool(a.host) == bool(a.sim) or not (a.until or a.rounds):
        ap.error("--host or --sim, and --until or --rounds")
    return night(a)


if __name__ == "__main__":
    sys.exit(main())
