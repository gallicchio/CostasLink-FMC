#!/usr/bin/env python3
"""run_bare.py - the card's own bitstream (build/out/clfmc_zcu102) on a ZCU102 whose FMC connectors are EMPTY: do its registers answer before a card is there?

    run_bare.py --sim build/sim                       the steps against the simulated board (which has a card: what the empty connector shows is only printed)
    run_bare.py --host petalinux@BOARD load           clfmc_io and the bitstream to /tmp/clfmc_bare, checked, loaded over Linux
    run_bare.py --host petalinux@BOARD run            the steps, some seconds
    run_bare.py --host petalinux@BOARD clean          removes /tmp/clfmc_bare. The keeper's own bitstream goes back by ../../timing/nocard/run_timing.py back

It drives J5: the eight transmit pairs as LVDS, and at 1.8 V OUT0 to OUT5, the serial bus, TX_ON and TX_ENABLE. Never with anything plugged in but a CostasLink-FMC rev C.
The I2C is asked on the gateware's own lines ("pins"), which end nowhere on a ZCU102: the kernel's bus, on which the carrier has chips of its own, is not touched.
sudo's password comes from the environment, ZCU_SUDO, and goes on standard input (../nocard/run_nocard.py)."""
import argparse, json, os, random, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path[:0] = [os.path.join(HERE, "..", "sw"), os.path.join(HERE, "..", "nocard"), os.path.join(ROOT, "gateware", "timing", "nocard")]
import run_nocard as nc
import run_timing as rt
from clfmc import Fault, Link, Module

DIR, OUT = "/tmp/clfmc_bare", os.path.join(ROOT, "build", "zcu102_bare")
BIN = os.path.join(ROOT, "build", "out", "clfmc_zcu102.bin")
READABLE = list(range(0, 0x60, 4)) + [0x60, 0x70, 0x74, 0x80, 0x84, 0x88, 0x90, 0x9C, 0xA0, 0xA4, 0xA8, 0xAC, 0xB0, 0xB4, 0xB8, 0xBC, 0xC0, 0xC4, 0x100, 0x104, 0x108, 0x10C, 0x110]
NAMES = ["IW1", "IW2", "IW3", "IW4", "QW1", "QW2", "QW3", "QW4", "SGN_I", "IN0", "IN1", "IN2", "IN3", "IN4", "IN5", "IN6"]


def load(host):
    files = [BIN, os.path.join(OUT, "clfmc_io")]
    rt.ssh(host, "mkdir -p " + DIR)
    subprocess.run(["scp", "-q", "-o", "BatchMode=yes"] + rt.KEY + files + [host + ":" + DIR + "/"], check=True)
    want = [subprocess.run(["md5sum", f], capture_output=True, text=True).stdout.split()[0] for f in files]
    if want != [x.split()[0] for x in rt.ssh(host, "md5sum %s/%s %s/clfmc_io" % (DIR, os.path.basename(BIN), DIR)).splitlines()]:
        raise SystemExit("STOP: the copies on the board differ")
    rt.load(host, DIR + "/" + os.path.basename(BIN))


def steps(l, sim):
    bad, got = [], {}

    def say(name, val, ok=None):
        print("  %-62s %-58s %s" % (name, val, "" if ok is None else "ok" if ok else "NOT PASSED"), flush=True)
        if ok is False:
            bad.append(name)

    def many(lines, piece=200):
        a = []
        for k in range(0, len(lines), piece):
            a += l.asks(lines[k:k + piece])
        return a

    def rd(a):
        return int(l.ask("r %x" % a), 16)

    def wr(a, v):
        if l.ask("w %x %x" % (a, v)) != "ok":
            raise Fault("a write was not taken")
    print("1. the registers")
    say("name, version", "%08x %08x" % (rd(0), rd(4)), rd(0) == 0x434C464D and rd(4) == 0x20261231)
    r = random.Random(1)
    v = [r.getrandbits(32) for _ in range(500 if sim else 6000)]
    a = many([x for y in v for x in ("w 8 %x" % y, "r 8")])
    say("random words to the scratch register and back", "%d words, %d wrong" % (len(v), sum(int(x, 16) != y for x, y in zip(a[1::2], v))), all(int(x, 16) == y for x, y in zip(a[1::2], v)))
    n, t = 2 if sim else 100, time.time()
    a = many(["r %x" % x for _ in range(n) for x in READABLE])
    say("every register read, over and over", "%d registers, %d reads, all answered, %.2f s" % (len(READABLE), len(a), time.time() - t), len(a) == n * len(READABLE))
    print("2. silent after the load")
    s = rd(0x0C)
    say("TX_ENABLE low, no watchdog, no pulses, loop off; control", "status %02x, control %02x" % (s, rd(0x14)), s & 0xCA == 0 and rd(0x14) == 0)
    print("3. the serial engine, with nobody at the other end")
    f = rd(0x30)
    wr(0x2C, 24 | 1 << 9 | 10 << 24), wr(0x20, 0x5A5A5A)
    a = [l.ask("p") for _ in range(20)]
    say("20 frames end; the counter", "%d busy; counted %d" % (a.count("busy"), rd(0x30) - f), a.count("busy") == 0 and rd(0x30) - f == 20)
    print("4. the watchdog")
    wr(0x10, 40), wr(0x14, 1)
    a = [rd(0x0C) >> 1 & 1, None]
    l.ask("s 60000")
    a[1] = rd(0x0C)
    say("TX_ENABLE up at the word, down again after 40 ms; the flag", "%d, then %d, flag %d" % (a[0], a[1] >> 1 & 1, a[1] >> 2 & 1), a[0] == 1 and a[1] & 6 == 4)
    wr(0x14, 4), wr(0x14, 0)
    say("the flag clears", "status %02x" % rd(0x0C), rd(0x0C) & 6 == 0)
    print("5. what the empty connector shows (no limits: nobody drives these pins)")
    l.ask("s 50000")
    g, khz = 1 << (rd(0x48) & 255), rd(0x48) >> 8
    ref, dco = rd(0x40) * khz / g / 1000, rd(0x44) * khz / g / 1000
    say("reference clock, ADC's clock, MHz", "%.4f, %.4f; gates passed %d" % (ref, dco, rd(0xC4)))
    a = [int(x, 16) for x in many(["r 60"] * (100 if sim else 2000))]
    say("lines always 1", " ".join(NAMES[k] for k in range(16) if all(x >> k & 1 for x in a)) or "none")
    say("lines that move", " ".join(NAMES[k] for k in range(16) if len({x >> k & 1 for x in a}) == 2) or "none")
    got["ref"], got["dco"], got["lines"] = ref, dco, sorted(set(a))
    wr(0x90, 0), wr(0x94, 1), l.ask("s 100000")
    say("a capture without the ADC's clock: does the register bus live on?", "done %d; name %08x" % (rd(0x0C) >> 4 & 1, rd(0)), rd(0) == 0x434C464D)
    print("6. the clockless table, in place")
    if rd(0x100) >> 16 == 0xDEAD:
        say("this build has none", "left out")
    else:
        wrong, seen = 0, set()
        for k in range(8 if sim else 64):
            mul, add = 2 * r.randrange(128) + 1, r.randrange(256)                 # every filling an own one-to-one table
            tab = [(x * mul + add) & 255 for x in range(256)]
            many(["w 104 %x" % (tab[x] << 8 | x) for x in range(256)])
            a = l.asks(["w 10 64", "w 14 1", "w 100 80000003", "s 100", "r 104", "r 104", "r 60", "w 100 2", "w 14 0"])
            x = int(a[4], 16)
            seen.add(x & 255)
            wrong += a[4] == a[5] and x >> 8 & 255 != tab[x & 255]
        say("%d fillings: the answer to the lines as they stand" % (k + 1), "%d wrong; the lines read %s" % (wrong, " ".join("%02x" % x for x in sorted(seen)[:12])), wrong == 0)
    print("7. the bring-up program, as somebody would start it whose card is not seated")
    m = Module(l, say=lambda *x: print("     |", *x), vadj=1.8)
    try:
        m.start()
        say("it went through", "a card is there", True if sim else False)
    except Fault as e:
        say("it stops, and says where to look", str(e)[:150], False if sim else "EEPROM" in str(e) or "lines at rest" in str(e))
    wr(0x14, 0), wr(0x18, 0)
    return bad, got


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", nargs="?", default="run", choices=("load", "run", "clean")), ap.add_argument("--host"), ap.add_argument("--sim")
    a = ap.parse_args()
    if bool(a.host) == bool(a.sim):
        ap.error("--host or --sim")
    if a.what == "load":
        return load(a.host)
    if a.what == "clean":
        return print(rt.ssh(a.host, "rm -r %s; ls /tmp" % DIR))
    if a.host and rt.ssh(a.host, "cat /sys/class/fpga_manager/fpga0/state") != "operating":
        raise SystemExit("STOP: the logic is not loaded")
    nc.DIR = DIR
    t, l = time.time(), Link([os.path.join(a.sim, "bsim"), a.sim]) if a.sim else nc.SudoLink(a.host, "120 15")
    try:
        bad, got = steps(l, bool(a.sim))
    finally:
        l.close()
    if a.host:
        json.dump(dict(got, when=time.strftime("%Y-%m-%d %H:%M:%S"), bad=bad), open(os.path.join(OUT, "bare.json"), "w"))
    print("%s in %.0f s" % ("ALL PASSED" if not bad else "NOT PASSED: " + "; ".join(bad), time.time() - t))
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
