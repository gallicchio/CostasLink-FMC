#!/usr/bin/env python3
"""run_nocard.py - the bring-up gateware on a ZCU102 with NO card: what each step reads, its limit, and a verdict. The FPGA holds a stand-in for the card (card_emu.v).

    run_nocard.py --sim build/zcu102_nocard/sim                 the same steps against the simulator
    run_nocard.py --host petalinux@BOARD preflight              looks only: no bitstream is loaded, no address of the programmable logic is read
    run_nocard.py --host petalinux@BOARD load                   copies the bitstream and clfmc_io to /tmp/clfmc_nocard, loads it over Linux (fpgautil)
    run_nocard.py --host petalinux@BOARD run                    the steps
    run_nocard.py --host petalinux@BOARD dies                   the board's program is killed while TX_ENABLE is high: the watchdog must take it low
    run_nocard.py --host petalinux@BOARD clean                  removes /tmp/clfmc_nocard and nothing else

The password for sudo on the board comes from the environment, ZCU_SUDO; it is sent on standard input and stands in no command line. The lock, the capture, the counters and the serial
words are those of sw/clfmc.py, unchanged: only the select (an I2C expander on the card, a register here) is another.
"""
import argparse, math, os, random, shlex, subprocess, sys, time       # noqa: E401

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "sw"))
import clfmc                                                           # noqa: E402
from clfmc import Fault, Link, Module, SEL                             # noqa: E402

BASE, DIR, LOADED = "80000000", "/tmp/clfmc_nocard", "clfmc_zcu102_nocard.bin"
OUT = os.path.join(HERE, "..", "..", "..", "build", "zcu102_nocard")
FS = 80e6
SSH = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "-o", "LogLevel=ERROR", "-o", "ForwardX11=no"]


def ssh(host, cmd, root=False, check=True):
    """One command on the board; its output. As root: the password goes in on standard input."""
    if root:
        cmd = "sudo -k -S -p '' sh -c %s" % shlex.quote(cmd)
    r = subprocess.run(SSH + [host, cmd], input=os.environ.get("ZCU_SUDO", "") + "\n" if root else "", capture_output=True, text=True, timeout=120)
    if check and r.returncode:
        raise SystemExit("STOP: %r ended with %d: %s" % (cmd, r.returncode, (r.stdout + r.stderr).strip()[-600:]))
    return (r.stdout + ("" if check else r.stderr)).strip()


class NoCard(Module):
    """The module as clfmc.py knows it, with the select in a register and nothing on I2C."""
    ctl = 0

    def emu(self, **k):
        for n, off in (("beat", 0x1008), ("slope", 0x100C), ("ampl", 0x1010), ("noise", 0x1014), ("pn", 0x1018), ("step_", 0x101C)):
            if n in k:
                self.wr(off, k[n])

    def control(self, on=0, off=0):
        self.ctl = self.ctl & ~off | on
        self.wr(0x1004, self.ctl)

    def select(self, name):
        rise = 0 if name in ("thresholds", "vcxo") else 16             # these take the clock's fall
        if self.ctl & 0x17 != SEL[name] | rise:
            self.control(SEL[name] | rise, 0x17)

    def hz(self, f):
        return round(f / FS * 2 ** 32)


def walking(s, wc=2 * math.pi * 3000, wz=2 * math.pi * 750, late=5.2e-6):
    """The rms phase that carrier_loop.v leaves of a walk of s rad a sample, computed from the loop as it is: an angle from every 64 samples, the DAC written after every
    eighth, and `late` after the last sample of these: 0.3 us for the angle, 4.9 us for the frame of 24 bits. The loop is linear here, so it is enough to follow one step
    of the phase, begun at each place in the DAC's period of 6.4 us, and to add up the squares.
    Without the DAC's period, the delay and the integrator it would be sqrt(s^2 FS / (2 wc)): 4.38 deg instead of 5.0. That was the limit at first, and it was wrong:
    the simulated gateware gave 5.06 deg and the board 5.09 (2026-12-25)."""
    import numpy as np
    tick, per = 8 / FS, 64                                             # eight samples; 6.4 us
    start, lag = np.arange(per), round(late / tick)
    vco, f, acc, block, eight, total = (np.zeros(per) for _ in range(6))
    due = {}
    for t in range(per * 400):                                         # 2.6 ms: twelve time constants of the integrator
        f = due.pop(t, f)
        vco = vco + f * tick
        block = block + (t >= start) - vco
        if t % 8 == 7:
            e, block = block / 8, np.zeros(per)
            total, eight, acc = total + e * e, eight + e, acc + wc * wz * 8 * tick * e
            if t % per == per - 1:
                due[t + lag], eight = acc + wc * eight / 8, np.zeros(per)
    return s * math.sqrt(total.sum())                                  # eight samples walk in each tick, and eight angles share the 64 places: 8 / 8


def steps(m, sim, secs):
    import numpy as np
    bad = []

    def step(name, got, want, ok):
        m.say("  %-58s %-34s %s" % (name, got, "ok" if ok else "FAULT: should be %s" % want))
        if not ok:
            bad.append(name)
    m.step = lambda name, got, want, ok, look: step(name, got, want, ok)

    m.say("1. the register bus")
    a = m.rd(0, 2) + [m.rd(0x1000)]
    step("the three names", " ".join("%x" % x for x in a), "434c464d 20261231 454d554c", a == [0x434C464D, 0x20261231, 0x454D554C])
    rng, n, wrong, t = random.Random(1), 200 if sim else 2000, 0, time.time()
    regs = (0x08, 0x20, 0x24, 0x84, 0x1008, 0x100C)                    # neighbours on every one of the four places of a 128 bit port, had the width been wrong
    for _ in range(n):
        w = {r: rng.getrandbits(32) for r in regs}
        for r in regs:
            m.wr(r, w[r])
        wrong += sum(m.rd(r) != w[r] for r in regs)
    step("%d random words written and read back" % (n * len(regs)), "%d wrong, %.0f a second" % (wrong, 2 * n * len(regs) / (time.time() - t)), "0 wrong", wrong == 0)
    step("an address nobody answers for", "%x" % m.rd(0x0F0), "dead00f0", m.rd(0x0F0) == 0xDEAD00F0)
    m.emu(beat=0, slope=0), m.wr(0x84, 1000)
    g = m.rd(0x48)
    m.gate, m.khz = 1 << (g & 255), g >> 8

    m.say("2. the clocks (two oscillators of the carrier)")
    r, d = m.count(0x40), m.count(0x44)
    step("the reference", "%.5f MHz" % r, "25 MHz within 200 ppm", abs(r / 25 - 1) < 2e-4)
    step("the converter's clock", "%.5f MHz, %+.1f ppm" % (d, (d / 80 - 1) * 1e6), "80 MHz within 200 ppm", abs(d / 80 - 1) < 2e-4)
    step("the two agree, being from one oscillator", "%.1f ppm apart" % abs((d / 80 - r / 25) * 1e6), "under 5 ppm", abs(d / 80 - r / 25) < 5e-6)
    m.control(512)
    z = m.count(0x44)
    alive = m.rd(0)
    m.control(0, 512)
    step("the converter's clock stopped: count, and the bus lives", "%.3f MHz, %x" % (z, alive), "0, 434c464d", z == 0 and alive == 0x434C464D)
    step("and again", "%.4f MHz" % m.count(0x44), "80 MHz", abs(m.count(0x44) / 80 - 1) < 2e-4)

    m.say("3. the serial bus")
    n, wrong, old = 20 if sim else 300, 0, None
    for _ in range(n):
        w = [rng.getrandbits(24) for _ in range(3)]
        b = m.thresholds_raw(w)
        wrong += old is not None and b != old
        old = w
    step("%d frames of 72 bits through the chain" % n, "%d wrong" % wrong, "0", wrong == 0)
    got = [m.adc_r(1) for _ in range(5 if sim else 100)]
    step("the shared data line turned round: the ADC's chip number", "%s" % sorted(set("%02x" % x for x in got)), "23", set(got) == {0x23})
    codes = [0, 65535, 0x5555, 0xAAAA] + [rng.getrandbits(16) for _ in range(20 if sim else 200)]
    wrong = 0
    for c in codes:
        m.vcxo(c)
        wrong += m.rd(0x1020) != c
    step("%d codes to the VCXO's converter" % len(codes), "%d wrong, %d frames of a wrong length" % (wrong, m.rd(0x1028)), "0, 0", wrong == 0 and m.rd(0x1028) == 0)

    m.say("4. TX_ENABLE and its watchdog (100 000 cycles are one millisecond)")
    m.wr(0x14, 1)
    step("asked for without a fed watchdog", "%d" % (m.rd(0x0C) >> 1 & 1), "0", not m.rd(0x0C) & 2)
    m.wr(0x1030, 0), m.wr(0x10, 40), m.wr(0x14, 1)
    on = m.rd(0x0C) >> 1 & 1
    m.l.ask("s 80000")
    ms, s = m.rd(0x1030) / m.khz, m.rd(0x0C)
    step("fed for 40 ms, it was on for", "%d, %.2f ms, flag %d" % (on, ms, s >> 2 & 1), "1, 37 to 40.1 ms, 1", on == 1 and 37 <= ms <= 40.1 and s & 4 and not s & 2)
    m.wr(0x14, 6)

    m.say("5. the jacks, OUT0..5 back into IN0..5")
    m.ok("a 1000"), m.wr(0x14, 3)
    for k in range(6):
        m.wr(0x60, 0), m.wr(0x80, 50), m.wr(0x84, 1000), m.wr(0x88, 1000), m.wr(0x50, 1100000), m.wr(0x8C, 1 << k)
        m.wait(15)
        got = []
        for j in range(6):
            m.wr(0x54, 9 + j)
            got.append((m.rd(0x5C), m.rd(0x58)))
        want = [(1000, 50000) if j == k else (0, 0) for j in range(6)]
        step("OUT%d: 1000 pulses of 500 ns" % k, "%d rises, %d cycles high" % got[k], "1000, 50000 +-300, the others 0", all(a[0] == b[0] and abs(a[1] - b[1]) <= 300 for a, b in zip(got, want)))
    m.wr(0x54, 15)
    m.wr(0x60, 0), m.wr(0x50, 1000000), m.wait(12)
    step("IN6, the converter's clock over 80", "%d rises in 12 ms or so, %.1f %% high" % (m.rd(0x5C), m.rd(0x58) / 1e4), "over 11 900, 50 %", m.rd(0x5C) > 11900 and abs(m.rd(0x58) / 1e4 - 50) < 0.2)

    m.say("6. the converter's side: beat, amplitude, noise")
    m.emu(slope=m.hz(-23.0), ampl=200, noise=0, pn=0, beat=m.hz(150e3))
    m.vcxo(32768)
    for f in (150e3, -400e3, 2.0e6):
        m.emu(beat=m.hz(f))
        n = 3 if abs(f) < 1e6 else 1
        g, a, _ = m.beat(n)
        tol = 0.1 * FS / 2 ** n / 4096                                 # a tenth of a bin; between two bins the window shows up to 1.5 dB less
        step("a beat of %.0f kHz" % (f / 1e3), "%.2f kHz, %.3f of full scale" % (g / 1e3, a), "within %.2f kHz, 0.65 to 0.81" % (tol / 1e3), abs(g - f) < tol and 0.65 < a < 0.81)
    m.emu(beat=m.hz(100e3))
    # load=True: there is no TX OUT here, only the stand-in, and the guard is for what hangs on that jack
    m.attenuator("tx", 0, load=True)
    a0, lv = m.beat()[1], []
    for db in (0.25, 1.0, 4.0, 10.0):
        m.attenuator("tx", db, load=True)
        lv.append(20 * math.log10(a0 / m.beat()[1]))
    m.attenuator("tx", 0, load=True)
    step("the attenuator: 0.25, 1, 4, 10 dB", " ".join("%.2f" % x for x in lv), "those within 0.15 + 0.08 of the step", all(abs(x - y) < 0.15 + 0.08 * y for x, y in zip(lv, (0.25, 1, 4, 10))))
    m.emu(ampl=0)
    for q in (28, 110):
        m.emu(noise=q)
        z = m.capture(0) * 128
        want = math.hypot(148 * q / 2048, math.sqrt(1 / 12.0))
        step("noise %d: rms on I and Q" % q, "%.2f, %.2f steps, r %.3f" % (z.real.std(), z.imag.std(), np.corrcoef(z.real, z.imag)[0, 1]), "%.2f within 8 %%, r under 0.06" % want,
             abs(z.real.std() / want - 1) < 0.08 and abs(z.imag.std() / want - 1) < 0.08 and abs(np.corrcoef(z.real, z.imag)[0, 1]) < 0.06)

    m.say("7. the carrier loop, closed over the serial bus (clfmc.py's own lock())")
    m.control(256)
    for f, q, pn in ((150e3, 28, 0), (-380e3, 28, 0), (90e3, 110, 20)):
        m.wr(0xA0, 0)
        m.emu(beat=m.hz(f), ampl=200, noise=q, pn=pn), m.wr(0x70, 0x3F), m.vcxo(32768)
        m.offset = 0
        m.say("  from %.0f kHz, noise %.1f steps rms%s" % (f / 1e3, 148 * q / 2048, ", the phase walking" if pn else ""))
        r = m.lock(m.beat()[0])
        ideal = 32768 + f / 23.0
        step("the code it holds", "%.0f" % r["code"], "%.0f within 60" % ideal, abs(r["code"] - ideal) < 60)
    # What a loop leaves of a phase that walks shows its real bandwidth, 3 kHz by design. walking() has the limit
    m.emu(noise=28, pn=60)
    m.wait(5)
    var = [np.var(np.angle(m.capture(6, 4096))) for _ in range(5 if sim else 40)]
    got, want = math.sqrt(np.mean(var)), walking(60 * 65536 / math.sqrt(12) / 2 ** 32 * 2 * math.pi)
    step("a walking phase: what the loop leaves of it", "%.2f deg rms" % math.degrees(got), "%.2f within 15 %%" % math.degrees(want), abs(got / want - 1) < (0.3 if sim else 0.15))
    m.emu(pn=0)
    m.wait(5)
    m.emu(step_=round(2 ** 32 * 40 / 360))
    m.wait(3)
    e = m.rd(0xB8)
    e = (e ^ 0x80000000) - 0x80000000
    step("a phase step of 40 deg is gone after 3 ms", "%.1f deg left" % (e / 32768 * 180), "under 6 deg", abs(e / 32768 * 180) < 6)
    for n in ("quiet_bus",):                                           # the thresholds of points() are the card's; the loop keeps the bus here
        setattr(m, n, lambda work: None)
    m.points()

    m.say("8. it holds: %d s, looked at every %s" % (secs, "0.1 s" if sim else "second"))
    m.ok("a 2000")
    w0, t0, worst, wc, lost, n = m.rd(0xC0), time.time(), 0.0, 0, 0, 0
    c0 = m.rd(0x1020)
    span = secs if not sim else secs * 10
    for _ in range(span):
        m.wait(100 if sim else 1000)
        z = m.capture(6, 256)
        ph = np.degrees(np.angle(z))
        worst, wc, n = max(worst, float(abs(ph).max())), max(wc, abs(m.rd(0x1020) - c0)), n + 1
        lost += (abs(ph) > 90).any()
    wn = (m.rd(0xC0) - w0) & 0xFFFFFFFF
    step("the largest phase in %d looks" % n, "%.1f deg, %d slips seen, code moved %d" % (worst, lost, wc), "under 12 deg, 0, under 60", worst < 12 and not lost and wc < 60)
    if not sim:
        rate = wn / (time.time() - t0)
        step("the loop wrote the converter", "%.0f a second" % rate, "156 250 within 1 %", abs(rate / 156250 - 1) < 0.01)
    step("frames of a wrong length for it", "%d" % m.rd(0x1028), "0", m.rd(0x1028) == 0)
    m.wr(0xA0, 0), m.wr(0x14, 0), m.ok("a 0")
    return bad


def preflight(host):
    """Reads files and the processor's own registers through Linux: never an address of the programmable logic."""
    for what, cmd, root in (
            ("which board", "hostname; uname -r; cat /proc/uptime", False),
            ("what the FPGA manager says", "cat /sys/class/fpga_manager/fpga0/state", False),
            ("clocks Linux gives the logic", "grep -E 'pl[0-3]_ref' /sys/kernel/debug/clk/clk_summary", True),
            ("drivers bound to addresses in the logic (must be none)", "grep -iE '^ *(8|9|a|b)[0-9a-f]{7}-' /proc/iomem || echo none", True),
            ("programs that hold /dev/mem (must be none)", "for p in /proc/[0-9]*; do ls -l $p/fd 2>/dev/null | grep -q /dev/mem && echo $p $(tr '\\0' ' ' < $p/cmdline); done; echo end", True),
            ("tools", "command -v fpgautil; df -h /tmp | tail -1; ls -la /tmp", False)):
        print("%s:\n    %s" % (what, ssh(host, cmd, root, check=False).replace("\n", "\n    ")))


def load(host):
    files = [os.path.join(OUT, LOADED), os.path.join(OUT, "clfmc_io")]
    ssh(host, "mkdir -p " + DIR)
    subprocess.run(["scp", "-q", "-o", "BatchMode=yes"] + files + [host + ":" + DIR + "/"], check=True)
    want = [subprocess.run(["md5sum", f], capture_output=True, text=True).stdout.split()[0] for f in files]
    got = [x.split()[0] for x in ssh(host, "md5sum %s/%s %s/clfmc_io" % (DIR, LOADED, DIR)).splitlines()]
    if want != got:
        raise SystemExit("STOP: the copies on the board differ")
    print(ssh(host, "fpgautil -b %s/%s -f Full" % (DIR, LOADED), True, check=False))
    state = ssh(host, "cat /sys/class/fpga_manager/fpga0/state")
    print("FPGA manager: " + state)
    if state != "operating":
        raise SystemExit("STOP: do not run anything; no address of the logic may be read")


# PetaLinux's small image has no timeout(1): run a program and send it a signal when its time is up. Arguments: seconds, signal, program ...
LIMIT = ("import subprocess as s, sys; p = s.Popen(sys.argv[3:])\n"
         "try: sys.exit(p.wait(float(sys.argv[1])))\n"
         "except s.TimeoutExpired: p.send_signal(int(sys.argv[2])); sys.exit(124)")


class SudoLink(Link):
    """clfmc_io as root on the board. The password is the first line on standard input, which sudo takes; the program gets the rest."""
    def __init__(self, host, limit="1500 15"):
        self.p = subprocess.Popen(SSH + [host, "exec sudo -k -S -p '' python3 -c %s %s %s/clfmc_io %s pins" % (shlex.quote(LIMIT), limit, DIR, BASE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        self.p.stdin.write(os.environ.get("ZCU_SUDO", "") + "\n")
        self.p.stdin.flush()
        hello = self.p.stdout.readline()
        if not hello.startswith("clfmc_io 2"):
            raise Fault("the board's program did not start: %r" % hello)


def dies(host):
    """clfmc_io is killed outright 2 s after its start (LIMIT sends KILL to its own child), with TX_ENABLE high and 1000 ms on the watchdog. Alive it would have kept it for 4 s."""
    link = SudoLink(host, "2 9")
    for x in ("a 1000", "w 1030 0", "w 14 1"):
        if link.ask(x) != "ok":
            raise SystemExit("STOP: %r was not answered" % x)
    on = int(link.ask("r c 1"), 16) >> 1 & 1
    link.p.wait(20)
    time.sleep(2)
    link = SudoLink(host)
    t, s = int(link.ask("r 1030 1"), 16) / 1e8, int(link.ask("r c 1"), 16)
    link.close()
    good = on == 1 and 0.9 < t < 3.1 and s & 6 == 4
    print("TX_ENABLE was high (%d) for %.2f s after a kill within 2 s; now %d, the watchdog's flag %d: %s (0.9 to 3.1 s, 0, 1)" % (on, t, s >> 1 & 1, s >> 2 & 1, "ok" if good else "FAULT"))
    return not good


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host"), ap.add_argument("--sim"), ap.add_argument("--secs", type=int, default=0, help="how long step 8 looks (120 on the board, 1 in the simulator)")
    ap.add_argument("what", nargs="?", default="run", choices=("preflight", "load", "run", "dies", "clean"))
    a = ap.parse_args()
    if a.what == "preflight":
        return preflight(a.host)
    if a.what == "load":
        return load(a.host)
    if a.what == "clean":
        return print(ssh(a.host, "rm -r %s; ls -la /tmp" % DIR))
    if not a.sim and ssh(a.host, "cat /sys/class/fpga_manager/fpga0/state") != "operating":
        raise SystemExit("STOP: the logic is not loaded")
    if a.what == "dies":
        return dies(a.host)
    t0, link = time.time(), Link([os.path.join(a.sim, "nsim")]) if a.sim else SudoLink(a.host)
    try:
        bad = steps(NoCard(link), bool(a.sim), a.secs or (1 if a.sim else 120))
    except Fault as e:
        bad = [str(e)]
    finally:
        link.close()
    print("%s in %.0f s" % ("ALL PASSED" if not bad else "%d NOT PASSED: %s" % (len(bad), "; ".join(bad)), time.time() - t0))
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
