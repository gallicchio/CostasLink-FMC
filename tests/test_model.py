#!/usr/bin/env python3
"""The model's rules must fire on the faults they exist for. Each case wires one fault and expects one rule.
The wired-in parts are UT00, RT00 and so on: U900 to U908 became the real comparators, and every case had been failing
on "reference U900 used twice" since then, unnoticed (found 2026-11-26 by running the build after a circuit change).

    python3 tests/test_model.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "gen"))
import build_model                                                      # noqa: E402
import lib                                                              # noqa: E402
from model import PartType, Pin, Level, PWR, GND, IN, OUT, ANA, LVDS_OUT, CMOS_IN, CMOS_OUT   # noqa: E402

BUF = PartType("a 3.3 V CMOS buffer", [Pin(1, "A", IN, "VCC", **CMOS_IN), Pin(2, "Y", OUT, "VCC", **CMOS_OUT),
                                       Pin(3, "VCC", PWR), Pin(4, "GND", GND)],
               supplies={"VCC": dict(vmin=3.0, vmax=3.6, absmax=4.6)}, provisional=False)
CMP = PartType("an LVDS comparator", [Pin(1, "OUT_P", LVDS_OUT), Pin(2, "OUT_N", LVDS_OUT), Pin(3, "VCC", PWR),
                                      Pin(4, "GND", GND)],
               supplies={"VCC": dict(vmin=2.4, vmax=5.5, absmax=6.0)}, provisional=False)


def case(name, wire, rule, state=None):
    c = build_model.build()
    wire(c)
    found = c.check(build_model.STATES)
    c.tree()                                    # the power tree adds its own findings
    got = [f for f in c.findings if f[0] == "error" and f[1] == rule and (state is None or state in f[2])]
    print("%-58s %s" % (name, "caught: " + got[0][2][:86] if got else "MISSED"))
    return bool(got)


def main():
    ok = []
    # a 3.3 V output straight onto an FPGA pin: over VADJ + 0.3 V, and worse with VADJ off
    ok.append(case("3.3 V logic into a 1.8 V FPGA pin",
                   lambda c: c.add("UT00", BUF, A="GND", Y="SPI_MISO", VCC="3P3V", GND="GND"),
                   "over a pin's maximum", "VADJ 1.8 V"))
    ok.append(case("the same pin with VADJ off",
                   lambda c: c.add("UT00", BUF, A="GND", Y="SPI_MISO", VCC="3P3V", GND="GND"),
                   "over a pin's maximum", "VADJ off"))
    # a 1.8 V FPGA output into a 3.3 V CMOS input: the high is too low
    ok.append(case("a 1.8 V output into a 3.3 V CMOS input",
                   lambda c: c.add("UT00", BUF, A="TX_ON", Y="X900", VCC="3P3V", GND="GND") and
                   c.two("RT00", lib.R("10k"), "X900", "GND"),
                   "logic high too low", "VADJ 1.8 V"))
    # the EEPROM put on VADJ: under its minimum at 1.8 V
    def eeprom_on_vadj(c):
        c.add("UT01", lib.ic("M24C02"), VCC="VADJ", VSS="GND", SCL="FMC_SCL", SDA="FMC_SDA", E0="GND", E1="GND",
              E2="GND", WC="GND")
    ok.append(case("a 2.5 V part on a 1.8 V rail", eeprom_on_vadj, "supply", "VADJ 1.8 V"))
    # a comparator with its outputs crossed
    ok.append(case("an LVDS pair crossed",
                   lambda c: c.add("UT02", CMP, OUT_P="IW1_N", OUT_N="IW1_P", VCC="3P3V", GND="GND"),
                   "pair polarity"))
    # a pair declared turned at a part where only one leg is (here: none), which would be a short of the declaration's sense
    ok.append(case("a pair declared turned at a chip where it is not", lambda c: c.turned_pair("U1535", "DIV", "planted"), "pair polarity"))
    # two outputs on one net
    def two(c):
        c.add("UT03", BUF, A="GND", Y="X903", VCC="3P3V", GND="GND")
        c.add("UT04", BUF, A="GND", Y="X903", VCC="3P3V", GND="GND")
    ok.append(case("two push-pull outputs on one net", two, "two drivers"))
    # a line that must rest low, with no pull-down; then with a pull-up that wins
    # (on a line of its own: TRIG0 has had its real pull-down since the trigger block was drawn, and this case, written
    # before it, then found nothing to catch)
    def no_pull(c):
        c.add("UT08", BUF, A="XT08", Y="XT08Y", VCC="3P3V", GND="GND")
        c.must_rest_low("XT08", "a line that must rest low and has nothing pulling it there")
    ok.append(case("a line that must rest low, with no pull-down", no_pull, "rests low"))
    def pulled_up(c):
        c.must_rest_low("TRIG0", "a Pockels driver must not fire at power-up")
        c.two("RT05", lib.R("100k"), "TRIG0", "GND")
        c.two("RT06", lib.R("10k"), "TRIG0", "3P3V")
    ok.append(case("a trigger line whose pull-up beats its pull-down", pulled_up, "rests low"))
    # a supply pin on a net that is not a supply
    ok.append(case("a supply pin on a signal",
                   lambda c: c.add("UT07", BUF, A="GND", Y="X907", VCC="PG_C2M", GND="GND") and
                   c.two("RT07", lib.R("10k"), "X907", "GND"), "supply"))
    # regulators: a 5 V rail made from a bus that can sag under it; a regulator asked for more than its rating
    LDO = PartType("an LDO", [Pin(1, "IN", PWR), Pin(2, "OUT", PWR), Pin(3, "GND", GND)],
                   supplies={"IN": dict(vmin=2.0, vmax=6.0, absmax=7.0), "OUT": dict(vmin=5.0, vmax=5.0, absmax=7.0)},
                   provisional=False)
    LOAD = PartType("a 400 mA load", [Pin(1, "V", PWR), Pin(2, "GND", GND)],
                    supplies={"V": dict(vmin=4.5, vmax=5.5, absmax=6.0)}, current={"V": 400}, provisional=False)

    def sagging(c):
        c.rail("BUS5", 5.2, tol=0.04)
        c.regulator("UT01", "OUT", "RAIL5", 5.0, 0.02, "BUS5", dropout=0.3)
        c.add("UT01", LDO, IN="BUS5", OUT="RAIL5", GND="GND")
    ok.append(case("an LDO whose input can sag under its output plus dropout", sagging, "headroom"))

    def overloaded(c):
        c.rail("BUS6", 5.8, tol=0.02)
        c.regulator("UT01", "OUT", "RAIL5", 5.0, 0.02, "BUS6", dropout=0.3, imax=300)
        c.add("UT01", LDO, IN="BUS6", OUT="RAIL5", GND="GND")
        c.add("UT02", LOAD, V="RAIL5", GND="GND")
    ok.append(case("a regulator loaded past its rating", overloaded, "regulator current"))
    # an enable pin limited to 6 V, pulled up to the 12 V bus with no lower resistor
    ENP = PartType("a part with a 6 V enable", [Pin(1, "EN", IN, "VIN", vih=Level(v=1.3), vil=Level(v=1.0), abs_v=6.0, above_rail=1e9),
                                              Pin(2, "VIN", PWR), Pin(3, "GND", GND)],
                   supplies={"VIN": dict(vmin=3.8, vmax=30, absmax=32)}, provisional=False)

    def pulled_up(c):
        c.add("UT03", ENP, EN="EN_X", VIN="12P0V", GND="GND")
        c.two("RT03", lib.R("100k"), "12P0V", "EN_X")
        c.two("CT03", lib.C("10n"), "EN_X", "GND")
    ok.append(case("a 6 V enable pulled up to 12 V", pulled_up, "over a pin's maximum", "sits at"))
    # an amplifier on an always-on rail into a comparator whose rail follows VADJ (rev B, 2026-12-01: the arms' THS4541
    # into the window comparators, about 18 mA into each input's clamp while the carrier's VADJ was off)
    AMP = PartType("an always-on amplifier", [Pin(1, "OUT", ANA), Pin(2, "V+", PWR), Pin(3, "GND", GND)],
                   supplies={"V+": dict(vmin=4.5, vmax=5.5, absmax=6.0)}, provisional=False)
    CIN = PartType("a comparator's input", [Pin(1, "IN", ANA), Pin(2, "VCC", PWR), Pin(3, "GND", GND)],
                   supplies={"VCC": dict(vmin=2.7, vmax=5.25, absmax=5.5)}, provisional=False)

    def left_on(c):
        c.add("UT09", AMP, OUT="XA09", GND="GND", **{"V+": "5V0_A"})
        c.two("RT09", lib.R("22R"), "XA09", "XA09F")
        c.add("UT10", CIN, IN="XA09F", VCC="3V3_CMP", GND="GND")
    ok.append(case("an amplifier left on into a comparator that is off", left_on, "into an unpowered part", "VADJ off"))
    print("\n%d of %d faults caught" % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == "__main__":
    sys.exit(main())
