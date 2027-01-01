#!/usr/bin/env python3
"""test_board.py - the whole chain without hardware: sw/clfmc.py, sw/clfmc_io.c and the gateware, against the module as KiCad's netlist has it.

    gateware/bringup/sim/build.sh; JOBS=10 python3 gateware/bringup/tb/test_board.py [names]          JOBS: so many at a time

Each test starts a board of its own. The last line says how many passed. What the model does not cover is in ../README.md.
"""
import math
import os
import re
import subprocess
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor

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


def stops(what, *words):
    """It has to end in a Fault that says these words."""
    try:
        what()
    except clfmc.Fault as e:
        for w in words:
            assert w in str(e), str(e)
        return str(e)
    raise AssertionError("no Fault, where one should say %r" % (words,))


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
    for k in (0, 1, 2, 4, 5, 6):
        assert net["U1202", "P%d%d" % divmod(4 + k, 8)] == "TERM_IN%d" % k
    assert net["U1202", "P03"] == "TERM_REFIN"
    assert net["U1202", "P17"] == "LOOP_HOLD_M"
    for ref, names in (("U1203", ["ST_EN", "TONE_EN", "ST_SEL", "DIV125_OE", "CLK_OE", "PPS_OE", "TX_ST", "TX_GRP", "RO_SEL", "RO_ST", "RO_GRP", "RXREF_SEL", "TR_ARM", "OUT_EN", "OUT4_EN", "OUT5_EN"]),
                       ("U1204", ["CAL_ANT_ARM", "CAL_RX_ARM", "W_CLK_EN", "W_PPS_EN", "LOOP0_EN_N", "VCXO_B_EN_N", "PG_ST", "PG_TONE"])):
        for k, n in enumerate(names):
            assert net[ref, "P%d%d" % divmod(k, 8)] == n and getattr(clfmc, n) == 1 << k, (ref, n)
    for n, k in clfmc.TRIMS.items():
        assert net["U932", "OUT%d" % k] == "TRIM_" + n
    at = {"000": 0x48, "100": 0x49, "001": 0x4C, "101": 0x4D}                    # TMP1075: A0, A1, A2
    assert sorted(at["".join("01"[net[u, a] == "3V3_D"] for a in ("A0", "A1", "A2"))] for u in ("U1690", "U1691", "U1692", "U1693")) == sorted(clfmc.TEMPS.values())
    assert net["U1721", "ADDR"] == net["U1721", "SCL"] and clfmc.MONITOR == 0x4B
    for n, (chip, out) in clfmc.DAC.items():
        got = net["U%d" % (930 + chip), "OUT%d" % out]
        assert got in ("TH_" + n, n + "_D"), (n, got)
    cs = {"CS_SYN_RX_N": 0, "CS_SYN_TX_N": 1, "SEL_ATT_RX_N": 2, "SEL_ATT_TX_N": 3, "CS_DAC_N": 4, "CS_VCXO_N": 5, "CS_ADC_M_N": 6, "CS_TELEM_N": 7}
    for n, k in cs.items():
        y = net["U402", "Y%d" % k]                                               # rev C: over 100 ohm at the decoder
        other = {x for r, v, p, f, x in ROWS if r in {r for r, v, p, f, x in ROWS if x == y and v == "100R"}}
        assert y != n and n in other, (y, other)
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


def t_selftest_ends():
    """The self-test's way through the card loses 44 to 58 dB, by the frequency and by 0.02 to 0.05 pF across two resistors (sim/aslaid/selftest_path.py): both ends."""
    for more in (-8, 6):
        b = Bench()
        b.sim("set st_loss %g" % more)
        b.m.selftest()
        b.clean()
        near(b.get("beat_hz"), 0, 200, "the beat, the way %+d dB from the middle" % more)


def t_leak():
    """The modulator's carrier leak at 5.8 GHz is a quarter of a full I and has any angle (ADL5375, figure 9). Until 2026-12-29 this model had none, and the program judged the points before it trimmed:
    a good board would have failed at its first corner. Five leaks, and one that no good modulator has."""
    def one(iq):
        i, q = iq
        b = Bench()
        b.sim("set leak_i %g" % i), b.sim("set leak_q %g" % q)
        b.m.selftest()
        b.clean()
        near(b.m.nulled["volts"]["IP"] - b.m.nulled["volts"]["IN"], -i * 3.4, 0.08, "the I trims' difference for a leak of %+g" % i)
        near(b.m.nulled["volts"]["QP"] - b.m.nulled["volts"]["QN"], -q * 3.4, 0.08, "the Q trims' difference for a leak of %+g" % q)
    with ThreadPoolExecutor(5) as pool:
        list(pool.map(one, ((-0.28, 0.02), (0.30, 0.0), (0.0, -0.3), (-0.1, 0.28), (0.0, 0.0))))
    b = Bench()
    b.sim("set leak_i 0.4"), b.sim("set leak_q 0.4")
    try:
        b.m.selftest()
    except clfmc.Fault as e:
        assert "leak" in str(e) or "beat" in str(e), e
        return
    raise AssertionError("not noticed")


def t_own_leak():
    """The transmitter in the card's own receiver: how far the beat falls with one switch of the self-test's way closed, with the other, and what is left with both, which comes over the air. The measurement must give what the model was
    told, and must notice a card or a load that leaks."""
    for more, air, want in ((0, -71, (18.9, 19.8, 71)), (6, -71, (21.5, 23.5, 71)), (-6, -69, (12.6, 12.8, 69))):
        b = Bench()
        b.sim("set st_loss %g" % more), b.sim("set air_db %g" % air)
        b.m.selftest()
        b.clean()
        for got, w, name in zip(b.m.isolation, want, ("closing U1680", "closing U780", "both closed")):
            near(got, w, 4.0, "the own transmitter, %s" % name)
    b.m.loop_off(), b.m.apart()
    b.m.wait(5)
    b.clean()                                                                     # both switches keep one control high and one low
    assert b.volts("CAL_RX") > 3 and b.volts("ST_V1") > 3 and b.volts("ST_V2") < 0.2 and b.get("tone_hz") == 0, "the state for a link"
    for air in (-58, -50):                                                        # a leak that only the last number shows, and one that hides both switches
        b = Bench()
        b.sim("set air_db %g" % air)
        try:
            b.m.selftest()
        except clfmc.Fault as e:
            assert "own transmitter" in str(e), e
            continue
        raise AssertionError("a leak of %g dB was not noticed" % air)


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


def t_windows():
    """Each window comparator's calibration against what the simulated board really has: a common level and an error of its own for every comparator, which the converter does not see."""
    b = Bench(power="jack")
    import json
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        b.m.windows(b.m.selftest(), os.path.join(d, "w.json"))
        w = json.load(open(os.path.join(d, "w.json")))
    assert set(w["trims_volts"]) == set(clfmc.TRIMS) and len(w["zero_slope"]) == 9 and all(5 < c < 70 for c in w["trimmed_at_celsius"]), w      # a later run needs the trims as much as the windows
    b.m.loop_off()
    b.m.transmit(False)
    for k, n in enumerate(clfmc.LINES[:9]):
        zero, slope = b.m.turns[n]
        assert abs(zero * 5 / 4096 - b.get("trip%d" % k)) < 3e-3, (n, zero * 5 / 4096, b.get("trip%d" % k))
        assert abs(abs(slope) * 5 / 4096 / (324 / 124 / 2) - 1) < 0.025, (n, slope)            # a leg moves by half of the converter's input over its divider, 200 and 124 ohm
    b.clean()


def t_acceptance(carrier=0):
    """From the DC jack alone."""
    b = Bench(power="jack")
    b.sim("set v12 %g" % carrier), b.sim("run 50000")
    b.m.acceptance(b.sim)
    b.clean()


def t_acceptance_both():
    """The same with the carrier's 12 V there too, and higher than the jack's, as on the bench."""
    t_acceptance(12.6)


def t_acceptance_needs_jack():
    b = Bench()
    stops(lambda: b.m.acceptance(b.sim), "runs from the DC jack")
    assert b.get("pa") < 1, "the PA is on"


def t_watchdog():
    """The PC dies: 500 ms later nothing is transmitted, and it does not come back by itself."""
    b = Bench()
    b.m.selftest()
    assert b.get("tx_on") == 1
    b.sim("run 400000")
    assert b.get("tx_on") == 1, "too early"
    b.sim("run 200000")
    assert b.get("tx_on") == 0 and b.volts("TX_MUTE") > 3, "still transmitting"
    assert b.get("tr") == 0, "the T/R switch stays at transmit"
    b.m.ok("a 500")
    b.m.wait(50)
    assert b.get("tx_on") == 0 and b.get("tr") == 0 and b.m.rd(0x0C) & 4, "came back by itself"


def t_watchdog_tone():
    """The same for the calibration tone, with no transmitter on: CAL_ON falls."""
    b = Bench(power="jack")
    b.m.check()
    b.m.tone(True)
    assert b.get("tone_hz") > 0
    b.sim("run 700000")
    assert b.get("tone_hz") == 0 and b.volts("CAL_ON") < 0.1 and b.m.rd(0x0C) & 4, "the tone still goes into the receiver"


def t_leave():
    """The board program ends: the transmitter off, the T/R switch at receive, the PA's supply off, at once."""
    b = Bench()
    b.m.selftest()
    assert b.get("tr") == 1
    assert b.sim("leave") == "ok"
    b.sim("run 50000")
    assert b.get("tx_on") == 0 and b.get("tr") == 0 and b.get("pa") < 1 and b.volts("PA_EN") < 0.3 and b.volts("TR_ARM") < 0.3
    assert not b.m.rd(0xA0) & 1, "the loop still has the bus"


def t_leave_tone():
    """And the calibration tone: its switch open, its supply and both ways off."""
    for where in ("rx", "ant"):
        b = Bench(power="jack")
        b.m.check()
        b.m.tone(True, where)
        assert b.sim("leave") == "ok"
        b.sim("run 50000")
        assert b.get("tone_hz") == 0 and max(b.volts(n) for n in ("CAL_ON", "CAL_RX_ARM", "CAL_ANT_ARM", "TONE_EN", "3V3_TONE")) < 0.3
        b.clean()


def t_leave_bad_bus():
    """12 V on a mast, and the bus drops a byte as the program ends: it tries again. The bus stays dead: it says what it could not switch off. Nothing was on: a silent chip is no news."""
    for naks, want in ((1, "ok"), (3, "ok"), (1000, "left on 1")):
        b = Bench(power="jack")
        b.m.check()
        b.m.feed("rx", True)
        b.sim("nak 21 0 %d" % naks)
        assert b.sim("leave") == want
        b.sim("run 50000")
        assert (b.volts("MAST_RX_EN") > 3) == (naks == 1000)
    b = Bench(power="jack")
    b.m.check()
    b.sim("nak 21 0 1000")
    assert b.sim("leave") == "ok"


def t_lease():
    """The line to the PC dies without a word: after the lease everything goes off. A k a second keeps it, and does not keep the transmitter on."""
    b = Bench(power="jack")
    b.m.check()
    b.m.ok("l 15000")
    b.m.feed("rx", True)
    for _ in range(3):
        assert b.sim("idle 10000") == "ok"
        b.m.ok("k")
    assert b.volts("MAST_RX_EN") > 3
    b.m.transmit(True)
    assert b.sim("idle 14000") == "ok" and b.get("tx_on") == 0 and b.get("tr") == 0
    assert b.sim("idle 15000") == "left"
    b.sim("run 50000")
    assert b.volts("MAST_RX_EN") < 0.3


def t_long_wait():
    """One wait of a second with the transmitter on and 500 ms on the watchdog: it goes on sending, as the program that waits is alive."""
    b = Bench()
    b.m.selftest()
    b.m.wait(1000)
    assert b.get("tx_on") == 1 and not b.m.rd(0x0C) & 4


def t_first_writes():
    """An expander's first write is lost: its pins stay inputs, and nothing on it is switched on. (Its output registers wake as ones.)"""
    for addr, nets in ((0x23, ("ST_EN", "TONE_EN", "TR_ARM", "OUT_EN", "OUT4_EN", "OUT5_EN")), (0x24, ("CAL_RX_ARM", "CAL_ANT_ARM")), (0x20, ("PA_EN",)), (0x21, ("MAST_RX_EN", "MAST_TX_EN")), (0x22, ())):
        for k in range(1, 6):                                                     # whichever transaction it is
            b = Bench(power="jack")
            b.sim("nak %x %d 1" % (addr, k))
            try:
                b.m.start()
            except clfmc.Fault as e:
                assert "U120" in str(e) or "expander" in str(e) or "0x2" in str(e), str(e)
            b.sim("run 20000")
            on = [n for n in nets if b.volts(n) > 0.5 and not (n.startswith("OUT") and b.m.wide[clfmc.E3] & clfmc.OUTPUTS)]
            assert not on, "0x%x, transaction %d lost: %s high" % (addr, k, on)


def t_carrier_budget():
    """From the carrier's 12 V no load goes on that takes the card over 1.05 A; a sensor that reads 0 is no supply from the jack; the gateware's loop must not have the bus."""
    b = Bench()
    b.m.check()
    b.m.station_clock()                                                           # 0.85 and 0.17 A
    t = stops(lambda: b.m.tone(True), "over the FMC's 1 A", "DC jack")
    assert b.volts("TONE_EN") < 0.3, t
    stops(lambda: b.m.room(0.15, "the PA"), "over the FMC's 1 A")
    b.sim("stick TEL9 0")
    b.m.wait(2)
    stops(lambda: b.m.room(0.15, "the PA"), "neither current sensor")
    b = Bench()
    b.m.selftest()                                                                # it leaves the loop on
    stops(lambda: b.m.room(0.1, "a load"), "the carrier loop has the serial bus")
    b = Bench(power="jack")
    b.m.check()
    b.m.tone(True)                                                                # the jack has room
    b.sim("stick TEL10 0")
    b.m.wait(2)
    stops(lambda: b.m.room(0.1, "a load"), "neither current sensor")


def t_deaf_detector():
    """The receive detector's tap open, or its line on a supply: the receiver is not opened under 10 dB, whatever the detector says."""
    b = Bench()
    b.m.check()
    b.m.attenuator("rx", 10.0)
    stops(lambda: b.m.attenuator("rx", 9.75), "nobody has yet seen")
    b.m.det_ok = True
    b.m.attenuator("rx", 31.75)
    b.sim("stick TEL1 2.47")
    b.m.wait(2)
    stops(lambda: b.m.attenuator("rx", 20), "no signal gives")


def t_feeds_off():
    """12 V on an antenna jack goes off when the board program ends, whatever ended it."""
    b = Bench(power="jack")
    b.m.check()
    for side in ("rx", "tx"):
        b.m.feed(side, True)
    assert b.volts("MAST_RX_EN") > 3 and b.volts("MAST_TX_EN") > 3
    assert b.sim("leave") == "ok"
    b.sim("run 50000")
    assert b.volts("MAST_RX_EN") < 0.3 and b.volts("MAST_TX_EN") < 0.3, "a feed is still on"


def t_tx_guard():
    """Under 7 dB at the transmit attenuator only with a load on TX OUT, and said so."""
    b = Bench()
    b.m.check()
    for db in (0.0, 6.75):
        try:
            b.m.attenuator("tx", db)
        except clfmc.Fault as e:
            assert "load" in str(e)
        else:
            raise AssertionError("%g dB was set" % db)
    b.m.attenuator("tx", 7.0), b.m.attenuator("tx", 0.0, load=True)


def t_ring():
    """The card times itself: the answer comes back into the receiver, and half the ring's period is once round. First over the self-test's way, then a slow comparator, a slow pair, then a cable from jack to jack."""
    b = Bench()
    r = b.m.windows(b.m.selftest())
    assert b.m.rd(0x100) & 1 == 0
    t = b.m.turnaround(r)
    b.clean()
    assert all(abs(x - 13.0) < 0.02 for x in list(t["comparators"].values()) + list(t["pairs"].values())), t
    near(t["gate"], 0.18, 0.01, "a gate of the settling chain")
    b.sim("set slow_cmp5 0.6")
    try:
        b.m.turnaround(r)
        raise AssertionError("a comparator 0.6 ns late was not seen")
    except clfmc.Fault as e:
        assert "each comparator" in str(e), e
    b.sim("set slow_cmp5 0"), b.sim("set slow_tx2 0.5")
    try:
        b.m.turnaround(r)
        raise AssertionError("a pair 0.5 ns late was not seen")
    except clfmc.Fault as e:
        assert "pair" in str(e), e
    b.sim("set slow_tx2 0"), b.sim("set loop_ns 16.9")
    t = b.m.turnaround(r, 5.0, lambda s: b.sim(s))
    near(t["turnaround"], 11.9, 0.03, "from jack to jack")


def t_ring_dog():
    """The PC dies while the card rings: the watchdog ends it, and the table stays off."""
    b = Bench()
    r = b.m.windows(b.m.selftest())
    b.m.quiet_bus(lambda: b.m.codes({n: b.m.turns[n][0] for n in clfmc.LINES[:9]}), clfmc.TH_MS)
    assert set(b.m.l.asks(["w 104 %x" % ((0xFF if w >> clfmc.LINE["QW3"] & 1 == 0 else 0x0F) << 8 | w) for w in range(256)])) == {"ok"}
    b.m.l.asks(["w a0 3", "w 100 80000003"])
    assert b.get("tx_on") == 1
    b.sim("run 700000")
    assert b.get("tx_on") == 0 and not b.m.rd(0x0C) & 2, "it still sends"


def t_enable_needs_dog():
    b = Bench()
    b.m.wr(0x14, 1)
    assert not b.m.rd(0x0C) & 2 and b.volts("TX_ENABLE") < 0.1
    b.m.ok("a 500")
    b.m.wait(1)
    assert not b.m.rd(0x0C) & 2, "a request from before the watchdog was fed is remembered"


def t_reset_state():
    """From power-up to the first command nothing is on: TX_MUTE high, PA off, feeds off, the serial selects at rest."""
    b = Bench()
    assert b.volts("TX_MUTE") > 3 and b.get("pa") < 1 and b.volts("MRX_FEED") < 0.1 and b.volts("MTX_FEED") < 0.1 and b.volts("CS_STB") < 0.1
    for k in range(6):
        assert b.volts("OUT%d_JACK" % k) < 0.1
    b.clean()


def t_cables():
    """Every output to every input, a hundred pulses."""
    b = Bench()
    b.m.check()
    for o in range(6):
        for i in ((o if o != 3 else 2, 6) if o < 5 else (5,)):
            b.sim("cable OUT%d IN%d" % (o, i))
            b.m.cable("OUT%d" % o, "IN%d" % i)
            b.sim("volts IN%d none" % i)
    b.clean()


def t_wrong_cable():
    b = Bench()
    b.m.check()
    b.sim("cable OUT1 IN4")
    try:
        b.m.cable("OUT1", "IN2")
    except clfmc.Fault:
        return
    raise AssertionError("not noticed")


def t_thresholds():
    """A voltage at each input jack against its threshold, 25 mV either side, over the whole range that can be set: the comparator's own feedback, up to 0.12 V, is taken off. Without the 50 ohm, which halve it."""
    b = Bench()
    b.m.check()
    for k in (0, 1, 2, 4, 5, 6):
        b.m.terminate("IN%d" % k, False)
    for k in (0, 1, 2, 4, 5, 6):
        for v in (-0.85, 0.0, 1.5, 1.9):
            b.m.threshold("IN%d" % k, v)
            b.m.wait(clfmc.TH_MS)
            for d, want in ((-0.025, 0), (0.025, 1)):
                b.sim("volts IN%d %g" % (k, v + d))
                b.m.wait(1)
                assert b.m.rd(0x60) >> (9 + k) & 1 == want, "IN%d at %.2f V against %.2f V" % (k, v + d, v)
        b.sim("volts IN%d none" % k)
    b.clean()


def t_threshold_range():
    """A threshold that the converter cannot make is refused, not set somewhere near."""
    b = Bench()
    b.m.check()
    for v in (-0.95, 1.99):
        try:
            b.m.threshold("IN0", v)
        except ValueError:
            continue
        raise AssertionError("%g V was taken" % v)
    b.clean()


def t_terminations():
    """The seven inputs keep the 50 ohm that they wake with: after the self-test, after a cable test, and after one that stopped in the middle."""
    F, b = clfmc, Bench()
    b.m.selftest()
    rest = lambda: [x & y for x, y in zip(b.m.i2c(F.E2, [2], 2), (0x78, 7))] == [0x78, 7]      # noqa: E731
    assert rest()
    b.m.transmit(False), b.sim("cable OUT0 IN0")
    stops(lambda: b.m.cable("OUT0", "IN0"), "the carrier loop has the serial bus")
    b.clean()
    b.m.loop_off(), b.m.cable("OUT0", "IN0")
    assert rest()
    b.sim("cable OUT0 IN0 20")
    pulses = b.m.pulses
    b.m.pulses = lambda *a, **k: (_ for _ in ()).throw(clfmc.Fault("the cable fell out"))
    for f in (lambda: b.m.pad("OUT0", "IN0"), lambda: b.m.link("OUT0", "IN0", "IN1")):
        stops(f, "the cable fell out")
        assert rest()
    b.m.pulses = pulses
    b.clean()
    with b.m.open_end("IN0"):
        b.sim("cable OUT0 IN0")
    assert "while its 50 ohm are off" in b.sim("log")


def t_open_input():
    """5 V into an input whose 50 ohm are off: the emulator calls it, as the README's table does."""
    b = Bench()
    b.m.check()
    b.sim("cable OUT0 IN0")
    with b.m.open_end("IN0"):
        b.m.pulses("OUT0", ["IN0"], 0.6)
    c = b.sim("log")
    assert "IN0_TAP is driven beyond its comparator's supplies" in c, c


def t_forgotten_pad():
    """The pad is not in the cable, or 10 dB in place of 20: every test that takes an input's 50 ohm off says so first, and the input never sees more than it bears."""
    b = Bench()
    b.m.check()
    for s in ("cable OUT0 IN0", "cable OUT0 IN0 10"):
        b.sim(s)
        for f in (lambda: b.m.pad("OUT0", "IN0"), lambda: b.m.link("OUT0", "IN0", "IN1")):
            stops(f, "the 20 dB pad in the cable from OUT0 to IN0")
            b.clean()
    b.sim("cable OUT0 IN0 20")
    b.m.pad("OUT0", "IN0"), b.m.link("OUT0", "IN0", "IN1")
    b.clean()


def t_forgotten_pad_ref():
    """The same for REF OUT into REF IN, where 10 dB belong into the cable."""
    b = Bench()
    b.m.check(), b.m.transmit(False)
    stops(lambda: b.m.station(lambda s: b.sim("cable REFOUT REFIN" if s.startswith("cable REFOUT") else s)), "the 10 dB pad in the cable from REF OUT to REF IN")
    b.clean()


def t_leave_fifty():
    """The program ends while two inputs are without their 50 ohm: they get them back, and nothing else of that chip changes."""
    b = Bench()
    b.m.check()
    b.m.terminate("IN0", False), b.m.terminate("REFIN", False)
    a = b.m.i2c(clfmc.E2, [2], 2)
    assert a[0] & 0x7F != 0x7F
    assert b.sim("leave") == "ok"
    assert b.m.i2c(clfmc.E2, [2], 2) == [a[0] | 0x7F, a[1]]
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
    """A 20 V supply in the jack: the module's eFuse locks it out and the carrier goes on feeding the module. The mast switches have a lockout of their own since rev C, and the program refuses too."""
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
    b.m.bits(clfmc.E1, clfmc.MAST_RX | clfmc.MAST_TX, 0)                                  # by hand: rev C's switches lock out by themselves (OV_MAST)
    b.m.wait(50)
    assert max(b.volts("MRX_FEED"), b.volts("MTX_FEED")) < 0.5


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
    b.m.det_ok = True                                                             # as selftest() leaves it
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
    """The program goes on with a blank EEPROM and with rev C's image, and stops at any other before it lets anything transmit."""
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import datetime
    import fru_image
    b = Bench()
    keep = fru_image.PART
    for part, good in ((keep, True), ("CostasLink-FMC rev B", False), ("something else", False), ("CostasLink-FMC rev C", True)):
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
            assert b.m.rd(0x14) == 0 and b.volts("TX_GO") < 0.5
    fru_image.PART = keep


def t_wrong_gateware():
    """Rev B's program in a rev C card: it holds LA20_N high, there LOOP_HOLD, here TX_ON. With TR_ARM as the card wakes, nothing transmits and the T/R switch stays."""
    b = Bench()
    b.m.ok("a 500")
    b.m.wr(0x14, 3)
    b.m.wait(5)
    assert b.volts("TX_ON") > 1.5 and b.volts("TX_ENABLE") > 1.5
    assert b.volts("TX_GO") < 0.1 and b.volts("TX_MUTE") > 4.5 and b.get("tr") == 0 and b.get("tx_on") == 0


def t_transmit_receive():
    """TX_ON throws the T/R switch, TX_ENABLE lifts the mute, each alone, both only while TR_ARM is set."""
    b = Bench()
    b.m.selftest()
    assert b.get("tx_on") == 1 and b.get("tr") == 1
    b.m.wr(0x14, 1)                                                               # a receive slot with the modulator left on: rev A's LO moved by 7 to 16 ppb when it was switched
    assert b.get("tx_on") == 1 and b.get("tr") == 0 and b.volts("TX_MUTE") < 0.5
    b.m.wr(0x14, 0)
    assert b.get("tx_on") == 0 and b.get("tr") == 0 and b.volts("TX_MUTE") > 4.5
    b.m.wr(0x14, 3)
    assert b.get("tx_on") == 1 and b.get("tr") == 1 and b.volts("TX_MUTE") < 0.5
    b.m.wr(0x14, 2)
    assert b.get("tx_on") == 0 and b.get("tr") == 1
    b.clean()


def station(b):
    b.m.station_clock()
    b.m.wait(600)
    assert b.m.pins16(clfmc.E4) & clfmc.PG_ST and 3.2 < b.volts("3V3_ST") < 3.4, b.volts("3V3_ST")


def t_station_rest():
    """The station's supply is off at rest, no pin of its chips is held up, and its power-good does not touch RAILS_PG."""
    b = Bench()
    b.m.check()
    assert b.volts("3V3_ST") < 0.1 and b.volts("3V3_TONE") < 0.1 and b.volts("RAILS_PG") > 3
    assert b.get("ref_tx") > 0 and b.get("ref_rx") > 0 and b.get("ref_out") > 0 and b.get("st_hz") == 0 and b.get("gbt") == 0
    station(b)
    near(b.get("st_hz") / 250e6, 1, 1e-5), near(b.get("gbt") / 250e6, 1, 1e-5)
    b.clean()


def t_references():
    """Every source at every destination: the transmit synthesizer and REF OUT from four, the receive synthesizer from two, the station's buffer from two."""
    F, b = clfmc, Bench()
    b.sim("set ppm_vcxo 5"), b.sim("set ppm_tcxo -2"), b.sim("set ppm_si 1"), b.sim("set ref_in 10000000")
    b.m.check()
    station(b)
    b.m.mute("tx"), b.m.mute("rx")
    b.m.threshold("REFIN", 0.0), b.m.terminate("REFIN", True)
    b.m.bits16(F.E3, F.DIV125_OE), b.m.bits16(F.E4, 0, F.VCXO_B_EN_N), b.m.wait(1)
    tcxo, vcxo, st = 25e6 * (1 - 2e-6), b.get("vcxo_hz"), 125e6 * (1 + 1e-6)
    for name, e0, tx, ro, want in (("TCXO", 0, 0, 0, tcxo), ("REF IN", F.REF_SEL, 0, F.RO_SEL, 10e6), ("VCXO", 0, F.TX_GRP, F.RO_GRP, vcxo), ("125 MHz", 0, F.TX_GRP | F.TX_ST, F.RO_GRP | F.RO_ST, st)):
        b.m.bits(F.E0, e0, F.REF_SEL & ~e0)
        b.m.bits16(F.E3, tx, (F.TX_GRP | F.TX_ST) & ~tx)
        near(b.get("ref_tx"), want, 2, "the transmitter from " + name)
        b.m.bits16(F.E3, tx | ro, (F.RO_SEL | F.RO_GRP | F.RO_ST) & ~ro)
        near(b.get("ref_out"), want, 2, "REF OUT from " + name)
    near(b.get("ref_rx"), vcxo, 2)
    b.m.bits16(F.E3, F.RXREF_SEL)
    near(b.get("ref_rx"), st, 2, "one carrier: the receiver from the station")
    b.m.bits16(F.E3, F.ST_SEL)
    near(b.get("gbt"), vcxo, 2, "the FPGA's second clock from the VCXO")
    b.clean()


def t_station_oscillator():
    """The stocked Si549 starts at 125 MHz at an address nobody told: found, set to 250 MHz once, set again after its supply was off, and missed when it is not there."""
    F = clfmc
    for at in (0x2A, 0x55, 0x08, 0x77):
        b = Bench()
        b.sim("set si_at %d" % at), b.sim("set ppm_si 0")
        b.m.check()
        b.m.bits16(F.E3, F.ST_EN), b.m.wait(1200)
        near(b.get("gbt"), 125e6, 1, "as it starts")
        assert b.m.station_clock() == at
        near(b.get("gbt"), 250e6, 0.1, "set")
        sent = []
        osc = b.m.osc
        b.m.osc = lambda frames: sent.extend(frames) or osc(frames)
        b.m.station_clock()
        assert all(n for _, n in sent), "set a second time, though it ran"
        b.m.osc = osc
        b.m.osc([([at << 1, 17, 0], 0)])                                          # as if a setting had been broken off: the output is off
        assert b.get("gbt") == 0
        b.m.station_clock()
        near(b.get("gbt"), 250e6, 0.1, "after a broken setting")
        b.m.bits16(F.E3, 0, F.ST_EN), b.m.wait(1200)
        assert b.get("gbt") == 0
        b.m.station_clock()
        near(b.get("gbt"), 250e6, 0.1, "after its supply was off")
        b.clean()
    b = Bench()
    b.sim("set si_at 127")                                                       # outside the addresses that chips may have
    b.m.check()
    try:
        b.m.station_clock()
    except F.Fault as e:
        assert "answers at no address" in str(e), e
    else:
        raise AssertionError("an oscillator that is not there was found")


def t_station_carriers():
    """5250 and 5750 MHz from the station's 125 MHz, both synthesizers: whole multiples, so no divider's start shows in the phase."""
    F, b = clfmc, Bench()
    b.sim("set ppm_si 1")
    b.m.check()
    station(b)
    b.m.bits16(F.E3, F.DIV125_OE)
    b.m.mute("tx"), b.m.mute("rx")
    b.m.bits16(F.E3, F.TX_GRP | F.TX_ST | F.RXREF_SEL)
    b.m.wr(0x70, 0x3F)
    b.m.transmit(True)
    for f in (5250.0, 5750.0):
        for w in ("tx", "rx"):
            near(b.m.synth(w, f, 125.0), f, 1e-9)
        near(b.get("tx_hz") / 1e6, f * (1 + 1e-6), 1e-5, "TX")
        near(b.get("lo_hz") / 1e6, f * (1 + 1e-6), 1e-5, "RX")
    b.clean()


def t_clean_clocks():
    """OUT4 and OUT5 through the station's flip-flops to the CLK and PPS jacks, each seen by IN4 through its switch; and OUT0 at IN2 without a cable."""
    F, b = clfmc, Bench()
    b.m.check()
    station(b)
    b.m.bits16(F.E3, F.CLK_OE | F.PPS_OE)
    b.m.wait(1)

    def levels(k, bit, jack):                                                     # bit: the input's number
        out = []
        b.m.transmit(True)                                                        # the gateware makes pulses only then
        for v in (1, 0, 1, 0):
            b.m.wr(0x80, 2000), b.m.wr(0x84, 2000), b.m.wr(0x88, 100000), b.m.wr(0x8C, v << k)       # one pulse after the other without a gap: a level
            b.m.wait(0.05)
            out.append((b.m.rd(0x60) >> (9 + bit) & 1, b.volts(jack) if jack else None))
        return out
    for k, jack, en in ((4, "CLK_JACK", F.W_CLK_EN), (5, "PPS_JACK", F.W_PPS_EN)):
        b.m.threshold("IN4", 0.12), b.m.terminate("IN4", True)
        got = levels(k, 4, jack)
        assert [g[0] for g in got] == [0, 0, 0, 0] and [g[1] > 2.5 for g in got] == [1, 0, 1, 0], (jack, got)
        b.m.bits16(F.E4, en)
        got = levels(k, 4, jack)
        assert [g[0] for g in got] == [1, 0, 1, 0], (jack, got)
        b.m.bits16(F.E4, 0, en)
    b.m.transmit(False)
    b.m.bits16(F.E3, F.OUT_EN)
    b.m.threshold("IN2", 0.08), b.m.terminate("IN2", True)
    assert [g[0] for g in levels(0, 2, None)] == [0, 0, 0, 0]
    b.m.bits16(F.E4, 0, F.LOOP0_EN_N)
    got = levels(0, 2, "OUT0_JACK")
    assert [g[0] for g in got] == [1, 0, 1, 0], got
    b.clean()


def t_tone():
    F, b = clfmc, Bench(power="jack")
    b.m.check()
    b.m.tone(True)
    near(b.get("tone_hz") / 250e6, 1, 1e-5)
    b.m.cal(False)                                                                # the FPGA's fast switch alone
    assert b.get("tone_hz") == 0 and b.get("tone_ant") == 0 and b.volts("CAL_RX") < 0.2
    b.m.cal(True)
    near(b.get("tone_hz") / 250e6, 1, 1e-5)
    b.m.tone(True, "ant")
    assert b.get("tone_ant") == 1 and b.get("tone_hz") == 0
    b.m.tone(False)
    assert b.get("tone_hz") == 0 and b.get("tone_ant") == 0 and b.volts("CAL_ANT") < 0.2
    b.clean()


def t_strap_is_a_key():
    """A program that says "rev C" in front of another card: G3 stands low there, and the gateware drives neither CAL_ON nor the station oscillator's bus, whatever it is told."""
    b = Bench()
    b.sim("stick ST_SCL 0"), b.m.wait(1)
    b.m.ok("a 500")
    b.m.wr(0x14, clfmc.CAL_ON | clfmc.CARD_C), b.m.wr(0x18, 12), b.m.wait(10)
    assert not b.m.rd(0x14) & clfmc.CARD_C and b.volts("CAL_ON") < 0.1 and b.volts("ST_SDA") > 2.3
    b.m.wr(0x18, 0)
    b.sim("stick ST_SCL none")


def t_pulse_length():
    """No write makes an output pulse longer than it was asked for: 300 more starts, and a new width, while it is high. And a zero stops the train."""
    b = Bench()
    b.m.check()
    b.m.transmit(True)
    b.m.wr(0x80, 300), b.m.wr(0x84, 1200), b.m.wr(0x88, 50), b.m.wr(0x60, 0)
    b.sim("cable OUT0 IN0")
    b.m.terminate("IN0", True), b.m.threshold("IN0", 1.5), b.m.wait(clfmc.TH_MS)
    b.m.wr(0x60, 0), b.m.wr(0x54, clfmc.LINE["IN0"]), b.m.wr(0x50, 70000)
    b.m.l.asks(["w 8c 1"] + ["w 80 5000", "w 8c 1"] * 300)
    b.m.wait(40)
    rises, high = b.m.rd(0x5C), b.m.rd(0x58)
    assert high <= 300 * rises + 600, (rises, high)                                   # some trains may have followed one another: each of their pulses is 300 long
    b.m.wr(0x80, 300), b.m.wr(0x88, 1000000), b.m.wr(0x8C, 1), b.m.wait(1)
    assert b.m.rd(0x0C) & 128
    b.m.wr(0x8C, 0)
    assert not b.m.rd(0x0C) & 128


def t_hot_pa():
    """The PA's thermistor over 80 C, or gone, in the middle of a run: the PA goes off, and the run stops."""
    for t in (95, -60):
        b = Bench()
        b.m.selftest()
        assert b.volts("PA_EN") > 2
        b.sim("set temp %d" % t)
        b.m.felt = 0
        stops(lambda: b.m.quiet_bus(lambda: None), "the PA is off again", "TH1233")
        assert b.volts("PA_EN") < 0.5 and b.volts("TX_ENABLE") < 0.1


def t_slow_hands():
    """The turnaround's cable takes a person a while: nothing is sent meanwhile, the PA has no 8 V, and afterwards the run switches both on again."""
    b = Bench()
    b.m.ok("l 15000")
    r = b.m.windows(b.m.selftest())
    seen = []

    def plug(text):
        seen.append((b.volts("TX_ENABLE"), b.volts("PA_EN")))
        for _ in range(5):                                                        # five seconds: the watchdog has long run out
            b.m.ok("k")
            b.sim("idle 1000")
        b.sim(text)
    b.sim("set loop_ns 18.9")
    b.m.turnaround(r, 7.0, plug)
    assert len(seen) == 1 and max(seen[0]) < 0.5, seen


def t_words():
    """The words after a command are looked at before anything is opened."""
    bad = clfmc.bad_words
    assert not any(bad(*x) for x in (("feed", ["rx", "on"]), ("feed", ["tx", "off"]), ("fan", ["on"]), ("cable", ["OUT0", "IN2"]), ("refin", ["10"]), ("turnaround", []), ("turnaround", ["7.5"]), ("windows", ["x.json"]), ("check", [])))
    assert all(bad(*x) for x in (("feed", ["RX", "on"]), ("feed", ["rx", "ON"]), ("feed", ["rx"]), ("feed", []), ("fan", ["rx", "on"]), ("cable", ["OUT0", "IN3"]), ("refin", ["-5"]), ("refin", ["ten"]), ("turnaround", ["0"]), ("check", ["x"])))


def t_cal_undriven():
    """CAL_ON and the station oscillator's bus stay undriven until the program has read "rev C": on a rev B card a comparator drives those pins. And without an arming line the tone goes nowhere."""
    b = Bench()
    b.m.ok("a 500")
    b.m.wr(0x14, clfmc.CAL_ON), b.m.wr(0x18, 12)
    assert b.volts("CAL_ON") < 0.1 and b.volts("ST_SCL") > 2.3 and b.volts("ST_SDA") > 2.3 and b.m.rd(0x1C) >> 2 == 3
    b.m.wr(0x14, clfmc.CAL_ON | clfmc.CARD_C)
    assert b.volts("CAL_ON") < 0.1 and not b.m.rd(0x14) & clfmc.CARD_C                # the gateware looks at the strap for a millisecond first
    b.m.wait(3)
    assert b.volts("CAL_ON") > 2.3 and b.volts("ST_SCL") < 0.1 and b.volts("ST_SDA") < 0.1 and b.m.rd(0x1C) >> 2 == 0
    assert b.volts("CAL_RX") < 0.1 and b.volts("CAL_ANT") < 0.1
    b.m.wr(0x18, 0)
    b.clean()


def t_cal_vadj_18():
    """The tone's gates take a 1.8 V carrier's levels."""
    b = Bench(vadj=1.8, power="jack")
    b.m.check()
    b.m.tone(True)
    near(b.get("tone_hz") / 250e6, 1, 1e-5)
    b.m.tone(False)
    b.clean()


def t_monitor():
    """The transmit monitor: pilots in four directions give the transmitter's phase against the comb, offset gone; the size falls to nothing without the cable to the T/R switch."""
    b = Bench()
    b.m.selftest()
    b.m.wr(0xA0, 0)
    try:                                                                          # PA, clock and tone from the carrier: 1.25 A, where U200 may stop
        b.m.tone(True, "ant")
        assert 0, "not refused"
    except clfmc.Fault as e:
        assert "DC jack" in str(e), e
    b = Bench(power="jack")
    b.m.selftest()
    b.m.wr(0xA0, 0)
    b.m.tone(True, "ant")
    b.m.attenuator("tx", 7.0)
    b.sim("set tr_cable 1")
    b.m.wait(5)
    assert 16.5 < b.get("tx_dbm") < 21, b.get("tx_dbm")
    got = []
    for p in (0.4, 0.5, -2.0):
        b.sim("set tx_path %g" % p)
        a, size = b.m.monitor()
        near(size, 8e-3, 2e-3, "the mark")
        got.append(a)
    near(got[1] - got[0], 0.1, 0.02, "a tenth of a radian")
    near(math.remainder(got[2] - got[0] + 2.4, 2 * math.pi), 0, 0.03, "a jump")
    b.sim("set tr_cable 0")
    assert b.m.monitor()[1] < 1e-4
    b.clean()


def t_strong_signal():
    """A strong station at RX IN: the program refuses to open the receive attenuator, which guards the window comparators' inputs and the demodulator. At -31 dBm it opens it
    (+2 dBm at this model's demodulator); at -25 dBm it stops at 10 dB; at -15 dBm at 20 dB. The detector stands some 21 dB under the demodulator: until 2026-12-29 the program and this model
    both took it for the line itself, so the test passed and the guard would have let 20 dB too much through."""
    b = Bench()
    b.m.check()
    b.m.det_ok = True                                                             # as selftest() leaves it
    b.m.attenuator("rx", 31.75)
    b.sim("set far_hz 5800037000"), b.sim("set far_dbm -31"), b.m.wait(5)
    b.m.attenuator("rx", 0)
    near(b.get("att_rx"), 0, 1e-6)
    b.m.attenuator("rx", 31.75)
    b.sim("set far_hz 5800037000"), b.sim("set far_dbm -25"), b.m.wait(5)
    b.m.attenuator("rx", 10)
    try:
        b.m.attenuator("rx", 0)
    except clfmc.Fault:
        near(b.get("att_rx"), 10, 1e-6)
    else:
        raise AssertionError("opened at -25 dBm")
    b.m.attenuator("rx", 31.75)
    b.sim("set far_hz 5800037000"), b.sim("set far_dbm -15"), b.m.wait(5)
    try:
        b.m.attenuator("rx", 0)
    except clfmc.Fault:
        near(b.get("att_rx"), 31.75, 1e-6)
        b.m.attenuator("rx", 20)
        return
    raise AssertionError("opened")


def t_howl():
    """The receiver's two amplifiers oscillate through their shared supply (10 pF in place of the 1 nF at their chokes: sim/aslaid/rail_loop.py), some +10 to +18 dBm on the line: the self-test
    stops there, before anything is sent. The same board without it goes on past that step (selftest)."""
    b = Bench()
    b.sim("set howl_dbm -12")
    try:
        b.m.selftest()
    except clfmc.Fault as e:
        assert "the receiver alone" in str(e), e
        return
    raise AssertionError("not seen")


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
    b.m.det_ok = True                                                             # as selftest() leaves it
    for w in ("tx", "rx"):
        for db in (0, 0.25, 0.5, 1, 2, 4, 8, 16, 31.75, 12.75):
            b.m.attenuator(w, db, load=True)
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
    jobs = int(os.environ.get("JOBS", 1))
    if jobs > 1:
        names = [k[2:] for k in globals() if k.startswith("t_") and (not want or k[2:] in want)]
        names.sort(key=lambda k: not k.startswith(("acceptance", "leak", "carrier_budget", "first_writes")))      # the long ones first
        env = dict(os.environ, JOBS="1", OMP_NUM_THREADS="1")
        with ThreadPoolExecutor(jobs) as pool:
            out = pool.map(lambda k: subprocess.run([sys.executable, os.path.abspath(__file__), k], capture_output=True, text=True, env=env).stdout, names)
            good = 0
            for t in out:
                print(t.splitlines()[0] if t else "  FAIL  (no word)", flush=True)
                good += t.startswith("  pass")
        print("test_board: %d of %d passed" % (good, len(names)))
        return good != len(names)
    n = bad = 0
    for name, f in list(globals().items()):
        if name.startswith("t_") and (not want or name[2:] in want):
            n += 1
            try:
                f()
                print("  pass  %s" % name[2:], flush=True)
            except Exception as e:                                                # noqa: BLE001
                bad += 1
                at = traceback.extract_tb(e.__traceback__)[-1]
                print("  FAIL  %s: %s: %s (line %d)" % (name[2:], type(e).__name__, str(e)[:300], at.lineno))
    print("test_board: %d of %d passed" % (n - bad, n))
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
