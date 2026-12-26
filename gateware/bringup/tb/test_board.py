#!/usr/bin/env python3
"""test_board.py - the whole chain without hardware: sw/clfmc.py, sw/clfmc_io.c and the gateware, against the module as KiCad's netlist has it.

    python3 gateware/bringup/sim/build.sh; python3 gateware/bringup/tb/test_board.py

Each test starts a board of its own. The last line says how many passed. What the model does not cover is in ../README.md.
"""
import math
import os
import re
import subprocess
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
UP = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(UP))
OUT = os.path.join(ROOT, "build", "bsim")
sys.path.insert(0, os.path.join(UP, "sw"))
sys.path.insert(0, os.path.join(UP, "sim"))
import clfmc                                                                      # noqa: E402
import prepare                                                                    # noqa: E402

ROWS = prepare.pins(os.path.join(ROOT, "hardware", "checks", "netlist.net"))


class Bench:
    def __init__(self, vadj=2.5, power="carrier"):
        self.said = []
        self.l = clfmc.Link([os.path.join(OUT, "bsim"), OUT])
        self.m = clfmc.Module(self.l, self.said.append, vadj)
        for s in ["vaux 3.3", "v33 3.3", "vadj %g" % vadj] + (["v12 12"] if power == "carrier" else ["jack 12"]):
            self.sim("set " + s)
        self.sim("run 200000")

    def sim(self, s):
        return self.l.ask("! " + s)

    def get(self, n):
        return float(self.sim("get " + n))

    def volts(self, net):
        return float(self.sim("v " + net))

    def clean(self):
        c = self.sim("log")
        assert c == "none", c


def near(a, b, tol, what=""):
    assert abs(a - b) <= tol, "%s: %g, not %g within %g" % (what, a, b, tol)


def t_names():
    """The program's tables of pins against the netlist: expanders, selects, thresholds, comparators."""
    net = {(r, f): n for r, v, p, f, n in ROWS}
    for ref, names in (("U1200", ["ST_V1", "ST_V2", "LOOP_SEL", "PA_EN", "LED_EN", "REF_SEL", "CLK_SEL", "LED_STAT"]), ("U1201", ["MAST_TX", "MAST_RX", "FLT_N", "LD_RX", "LD_TX"])):
        for k, n in enumerate(names):
            assert net[ref, "P%d" % k].replace("_EN", "").startswith(n.replace("_EN", "")), (ref, k, net[ref, "P%d" % k])
            assert getattr(clfmc, n) == 1 << k
    for n, k in clfmc.LINKS.items():
        assert net["U1202", "P1%d" % k] == "LINK_" + n
    for k in range(7):
        assert net["U1202", "P%d%d" % divmod(4 + k, 8)] == "TERM_IN%d" % k
    assert net["U1202", "P03"] == "TERM_REFIN"
    for n, k in clfmc.TRIMS.items():
        assert net["U932", "OUT%d" % k] == "TRIM_" + n
    for n, (chip, out) in clfmc.DAC.items():
        got = net["U%d" % (930 + chip), "OUT%d" % out]
        assert got in ("TH_" + n, n + "_D"), (n, got)
    cs = {"CS_SYN_RX_N": 0, "CS_SYN_TX_N": 1, "SEL_ATT_RX_N": 2, "SEL_ATT_TX_N": 3, "CS_DAC_N": 4, "CS_VCXO_N": 5, "CS_ADC_M_N": 6, "CS_TELEM_N": 7}
    for n, k in cs.items():
        assert net["U402", "Y%d" % k] == n
    assert sorted(cs.values()) == sorted(clfmc.SEL.values())


def t_selftest():
    b = Bench()
    r = b.m.selftest()
    b.clean()
    near(math.degrees(b.get("theta")), 0, 5, "the carrier's phase on the board itself")
    near(b.get("beat_hz"), 0, 200, "the beat")


def t_selftest_jack():
    b = Bench(power="jack")
    b.m.selftest()
    b.clean()


def t_vadj_18():
    b = Bench(vadj=1.8)
    b.m.selftest()
    b.clean()


def t_edges():
    """The converter's bus the other way round: the program finds it by the pattern and exchanges the edges."""
    b = Bench()
    b.sim("set edges 1")
    b.m.selftest()
    assert any("other way round" in s for s in b.said)


def t_no_vadj():
    b = Bench(vadj=0)
    try:
        b.m.check()
    except clfmc.Fault as e:
        assert "RAILS_PG" in str(e) or "VADJ" in str(e), e
        return
    raise AssertionError("not noticed")


def t_oscillators():
    """Far off, both ways: the loop still finds the carrier, or says that it cannot."""
    for a, c in ((25, -25), (-25, 25), (0, 0)):
        b = Bench()
        b.sim("set ppm_vcxo %g" % a), b.sim("set ppm_tcxo %g" % c)
        r = b.m.selftest()
        near(r["first_beat"], (c - a) * 1e-6 * 5.8e9, 6000, "the first beat")


def t_same_frequency():
    """Two oscillators that agree: the beat is at zero, on top of the arms' offsets."""
    for d in (0.0, 0.05, -0.3):
        b = Bench()
        b.sim("set ppm_vcxo %g" % (1 + d)), b.sim("set ppm_tcxo 1")
        b.m.selftest()
        near(b.get("beat_hz"), 0, 200, "the beat")


def t_other_way():
    """A VCXO that slows down with voltage: the measured gain carries the sign."""
    b = Bench()
    b.sim("set kv -78.8")
    b.m.kv_sign = -1
    assert b.m.selftest()["gain"] > 0


def t_drift():
    """The loop follows a VCXO that moves by 5 ppm while it is locked."""
    b = Bench()
    b.sim("set ppm_vcxo 3")
    b.m.selftest()
    c0 = b.m.rd(0xB4)
    for k in range(50):
        b.sim("set ppm_vcxo %g" % (3 + 0.1 * (k + 1)))
        b.m.wait(5)
    b.m.wait(100)
    near(b.m.rd(0xB4) - c0, -5 / 78.8 * 65536 / 3.3, 60, "the code's move")
    near(b.get("beat_hz"), 0, 300, "the beat")


def t_acceptance():
    for power in ("carrier", "jack"):
        b = Bench(power=power)
        b.m.acceptance(b.sim, power)
        b.clean()


def t_watchdog():
    """The PC dies: 500 ms later nothing is transmitted, and it does not come back by itself."""
    b = Bench()
    b.m.selftest()
    assert b.get("tx_on") == 1
    b.sim("run 400000")
    assert b.get("tx_on") == 1, "too early"
    b.sim("run 200000")
    assert b.get("tx_on") == 0 and b.volts("TX_INH") > 3, "still transmitting"
    b.m.ok("a 500")
    b.m.wait(50)
    assert b.get("tx_on") == 0 and b.m.rd(0x0C) & 4, "came back by itself"


def t_leave():
    """The board program ends: TX_ENABLE and PA_EN go low at once."""
    b = Bench()
    b.m.selftest()
    b.sim("leave")
    b.sim("run 50000")
    assert b.get("tx_on") == 0 and b.get("pa") < 1 and b.volts("PA_EN") < 0.3
    assert not b.m.rd(0xA0) & 1, "the loop still has the bus"


def t_enable_needs_dog():
    b = Bench()
    b.m.wr(0x14, 1)
    assert not b.m.rd(0x0C) & 2 and b.volts("TX_ENABLE") < 0.1
    b.m.ok("a 500")
    b.m.wait(1)
    assert not b.m.rd(0x0C) & 2, "a request from before the watchdog was fed is remembered"


def t_reset_state():
    """From power-up to the first command nothing is on: TX_INH high, PA off, feeds off, the serial selects at rest."""
    b = Bench()
    assert b.volts("TX_INH") > 3 and b.get("pa") < 1 and b.volts("MRX_FEED") < 0.1 and b.volts("MTX_FEED") < 0.1 and b.volts("CS_STB") < 0.1
    for k in range(6):
        assert b.volts("OUT%d_JACK" % k) < 0.1
    b.clean()


def t_cables():
    """Every output to every input, a hundred pulses."""
    b = Bench()
    b.m.check()
    for o in range(6):
        for i in ((o, 6) if o < 5 else (5,)):
            b.sim("cable OUT%d IN%d" % (o, i))
            b.m.cable("OUT%d" % o, "IN%d" % i)
            b.sim("volts IN%d none" % i)
    b.clean()


def t_wrong_cable():
    b = Bench()
    b.m.check()
    b.sim("cable OUT1 IN3")
    try:
        b.m.cable("OUT1", "IN2")
    except clfmc.Fault:
        return
    raise AssertionError("not noticed")


def t_thresholds():
    """A voltage at each input jack against its threshold, 50 mV either side, -1.5 to +3 V."""
    b = Bench()
    b.m.check()
    for k in range(7):
        for v in (-0.9, 0.0, 1.5, 1.9):
            b.m.threshold("IN%d" % k, v)
            for d, want in ((-0.05, 0), (0.05, 1)):
                b.sim("volts IN%d %g" % (k, v + d))
                b.m.wait(1)
                assert b.m.rd(0x60) >> (9 + k) & 1 == want, "IN%d at %.2f V against %.2f V" % (k, v + d, v)
        b.sim("volts IN%d none" % k)
    b.clean()


def t_refin():
    b = Bench()
    b.m.check()
    for f in (10e6, 25e6):
        b.sim("set ref_in %g" % f)
        b.m.refin(f / 1e6)
    b.m.synth("tx", 5800, 25.0)
    b.clean()


def t_feeds():
    b = Bench(power="jack")
    b.m.check()
    b.sim("set feed_rx 0.2")
    b.m.feed("rx", True)
    near(b.volts("MRX_FEED"), 11.5, 0.6)
    b.m.feed("rx", False)
    assert b.volts("MRX_FEED") < 0.5
    b.m.feed("tx", True)
    near(b.volts("MTX_FEED"), 11.5, 0.6)
    b.m.feed("tx", False)
    b.clean()


def t_feeds_refused():
    """A 20 V supply in the jack: the module's eFuse locks it out and the carrier goes on feeding the module. The mast switches would pass the 20 V on, so the program refuses."""
    b = Bench()
    b.sim("set jack 20")
    b.m.check()
    near(b.volts("12V_BUS"), 12.0, 0.4)
    for side in ("rx", "tx"):
        try:
            b.m.feed(side, True)
        except clfmc.Fault as e:
            assert "DC jack" in str(e), e
        else:
            assert False, "the feed went on"
    assert max(b.volts("MRX_FEED"), b.volts("MTX_FEED")) < 0.5
    b.m.bits(clfmc.E1, clfmc.MAST_RX, 0)                                                  # and that it matters: the same by hand
    b.m.wait(50)
    near(b.volts("MRX_FEED"), 19.6, 0.4)


def t_fan():
    b = Bench()
    b.m.check()
    assert b.volts("FAN_12V") > 11
    b.m.fan = 0
    b.m.telemetry([9])
    b.m.wait(50)
    assert b.volts("FAN_12V") < 1
    b.clean()


def t_far_carrier():
    """A signal at RX IN from another station, -60 dBm, 37 kHz off: the loop locks to it with the transmitter off."""
    b = Bench()
    b.m.check()
    b.sim("set far_hz 5800037000"), b.sim("set far_dbm -45")
    b.m.attenuator("rx", 0)
    f, a, _ = b.m.beat()
    b.m.lock(f)
    near(b.get("beat_hz"), 0, 200)
    assert b.get("tx_on") == 0
    b.clean()


def t_eeprom():
    """The identity EEPROM keeps what is written to it (FRU images: docs/FRU_EEPROM.md)."""
    b = Bench()
    if b.m.i2c(0x50, [0x20, 0x43, 0x4C]) is None:
        raise AssertionError("write refused")
    b.m.wait(10)
    assert b.m.i2c(0x50, [0x20], 3) == [0x43, 0x4C, 0xFF]


def t_revision():
    """The program goes on with a blank EEPROM and with rev B's image, and stops at a rev C before it drives LOOP_HOLD, which there is TX_ON."""
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import datetime
    import fru_image
    b = Bench()
    keep = fru_image.PART
    for part, good in ((keep, True), ("CostasLink-FMC rev C", False), ("CostasLink-FMC rev B", True), ("something else", False)):
        fru_image.PART = part
        img = fru_image.image("T-001", datetime.datetime(2027, 1, 15))
        for k in range(0, 256, 16):
            assert b.m.i2c(0x50, [k] + list(img[k:k + 16])) is not None
            b.m.wait(6)
        assert b.m.part_number() == part
        b.m.wr(0x14, 0)
        try:
            b.m.start()
            assert good, part
        except clfmc.Fault as e:
            assert not good and "revision" in str(e), (part, str(e))
            assert b.m.rd(0x14) & 2 == 0, "LOOP_HOLD was driven high"
    fru_image.PART = keep


def t_strong_signal():
    """A strong station at RX IN: the program refuses to open the receive attenuator, which guards the demodulator. At -27 dBm it opens it."""
    b = Bench()
    b.m.check()
    b.m.attenuator("rx", 31.75)
    b.sim("set far_hz 5800037000"), b.sim("set far_dbm -27"), b.m.wait(5)
    b.m.attenuator("rx", 0)
    near(b.get("att_rx"), 0, 1e-6)
    b.m.attenuator("rx", 31.75)
    b.sim("set far_hz 5800037000"), b.sim("set far_dbm -15"), b.m.wait(5)
    try:
        b.m.attenuator("rx", 0)
    except clfmc.Fault:
        near(b.get("att_rx"), 31.75, 1e-6)
        b.m.attenuator("rx", 20)
        return
    raise AssertionError("opened")


def t_stuck_bus():
    """The carrier restarts while the EEPROM is sending zeros: it holds SDA low, and the next access clocks it free."""
    b = Bench()
    b.m.i2c(0x50, [0x20, 0]), b.m.wait(10)
    b.m.i2c(0x50, [0x20])

    def pins(scl, sda):
        b.m.wr(0x18, (not scl) | (not sda) << 1), b.sim("run 1000")
    pins(1, 0), pins(0, 0)
    for k in range(8):
        d = 0xA1 >> (7 - k) & 1
        pins(0, d), pins(1, d), pins(0, d)
    pins(0, 1), pins(1, 1), pins(0, 1)
    pins(1, 1), pins(0, 1), pins(1, 1)
    assert not b.m.rd(0x1C) & 2, "SDA is not held: the test is wrong"
    assert b.m.i2c(0x50, [0x20], 1) == [0]


def t_lamps():
    """The program's LED steps drive the LEDs as it says they do (LED_EN is inverted by U1210, an open drain with nothing but LEDs on it)."""
    b = Bench()
    b.m.check()
    seen = []
    b.m.lamps(lambda s: (b.m.wait(1), seen.append([b.volts(n) for n in ("LED_EN", "LED_STAT_K", "SIG_BAR1", "SIG_BAR2", "SIG_BAR3")])))
    lit = [(k > 2, s < 1, b1 > 2, b2 > 2, b3 > 2) for k, s, b1, b2, b3 in seen]
    assert lit == [(0, 0, 0, 0, 0), (0, 1, 0, 0, 0), (1, 0, 0, 0, 0), (1, 0, 1, 0, 0), (1, 0, 0, 1, 0), (1, 0, 0, 0, 1)], lit


def t_attenuators():
    b = Bench()
    b.m.check()
    for w in ("tx", "rx"):
        for db in (0, 0.25, 0.5, 1, 2, 4, 8, 16, 31.75, 12.75):
            b.m.attenuator(w, db)
            near(b.get("att_" + w), db, 1e-6, w)
    b.clean()


def t_synth():
    b = Bench()
    b.sim("set ppm_vcxo 3"), b.sim("set ppm_tcxo -1.5")
    b.m.check()
    b.m.wr(0x70, 0x3F)
    for f in (5150.0, 5803.7, 5925.0):
        got = b.m.synth("tx", f)
        near(b.get("tx_hz") / 1e6, got * (1 - 1.5e-6), 0.001, "TX")
        b.m.synth("rx", f)
        near(b.get("lo_hz") / 1e6, got * (1 + 3e-6), 0.002, "RX")
    b.clean()


def t_sudo():
    """--host, with stand-ins for ssh, for the carrier's sudo and id, and for clfmc_io (the simulator): sudo asks for a password or not, it is right, wrong or not given."""
    d = os.path.join(OUT, "sudo")
    os.makedirs(d, exist_ok=True)
    for name, text in {
            "ssh": 'echo "ssh $*" >>"$LOG"; cd "$(dirname "$0")"; unset CLFMC_SUDO; exec sh -c "$2"',
            "id": 'echo "$ID"',
            # as sudo does: -S reads one line and no more; a wrong one is followed by the wait for the next, three times; -n never asks
            "sudo": 'echo "sudo $*" >>"$LOG"; n= s=; while :; do case "$1" in -k) ;; -n) n=1 ;; -S) s=1 ;; -p) shift ;; *) break ;; esac; shift; done\n'
                    '[ "$FREE" = 1 ] && exec "$@"\n[ "$n" ] && { echo "sudo: a password is required" >&2; exit 1; }\n[ "$s" ] || { echo "sudo: a terminal is required" >&2; exit 1; }\n'
                    'for k in 1 2 3; do IFS= read -r x || exit 1; [ "$x" = "$RIGHT" ] && exec "$@"; done; exit 1',
            "clfmc_io": 'echo "clfmc_io $*" >>"$LOG"; exec "$BSIM" "$FOLDER"'}.items():
        with open(os.path.join(d, name), "w") as f:
            f.write("#!/bin/sh\n" + text + "\n")
        os.chmod(os.path.join(d, name), 0o755)
    log, word, keep, hello = os.path.join(d, "log"), "w 8 77 it's \\ \"$HOME\"", dict(os.environ), clfmc.Link.HELLO      # a password that would be a command: 77 into the scratch register
    os.environ.update(PATH=d + ":" + os.environ["PATH"], LOG=log, BSIM=os.path.join(OUT, "bsim"), FOLDER=OUT, RIGHT=word)
    clfmc.Link.HELLO = 3
    try:
        for who, free, given, good in (("1000", "0", word, True), ("1000", "1", word, True), ("0", "0", word, True), ("1000", "1", None, True), ("0", "0", None, True),
                                       ("1000", "0", None, False), ("1000", "0", "wrong", False)):
            case = "user %s, sudo %s, password %s" % (who, "free" if free == "1" else "asks", "given" if given == word else given)
            open(log, "w").close()
            os.environ.update(ID=who, FREE=free)
            os.environ.pop(clfmc.SUDO, None)
            if given is not None:
                os.environ[clfmc.SUDO] = given
            try:
                link = clfmc.carrier("user@carrier", "80000000", "mux:1-0075:0")
            except clfmc.Fault as e:
                assert not good, "%s: %s" % (case, e)
                assert clfmc.SUDO in str(e) and "it's" not in str(e), str(e)
            else:
                assert good, case + ": it started"
                assert link.asks(["r 0", "r 8", "w 8 5", "r 8"]) == ["434c464d", "0", "ok", "5"], case      # the answers are in step, and no command came before
                link.close()
            said = open(log).read()
            assert "it's" not in said and "wrong" not in said, case + ": the password stands in a command line"
            assert ("clfmc_io 80000000 mux 1-0075 0" in said.splitlines()) == good, said
            assert clfmc.SUDO not in os.environ
        for given in (word, None):                                                # the whole program. No supplies are on here: it stops at the I2C bus, or for want of a password
            os.environ.update({"ID": "1000", "FREE": "0", clfmc.SUDO: given or ""})
            p = subprocess.run([sys.executable, os.path.join(UP, "sw", "clfmc.py"), "--host", "user@carrier", "check"], capture_output=True, text=True, timeout=60)
            t = p.stdout + p.stderr
            assert p.returncode == 1 and ("434c464d" in t) == bool(given) and "STOPPED: " in t and "Traceback" not in t and "it's" not in t, t
    finally:
        os.environ.clear()
        os.environ.update(keep)
        clfmc.Link.HELLO = hello


def main():
    want = sys.argv[1:]
    n = bad = 0
    for name, f in list(globals().items()):
        if name.startswith("t_") and (not want or name[2:] in want):
            n += 1
            try:
                f()
                print("  pass  %s" % name[2:])
            except Exception as e:                                                # noqa: BLE001
                bad += 1
                at = traceback.extract_tb(e.__traceback__)[-1]
                print("  FAIL  %s: %s: %s (line %d)" % (name[2:], type(e).__name__, str(e)[:300], at.lineno))
    print("test_board: %d of %d passed" % (n - bad, n))
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
