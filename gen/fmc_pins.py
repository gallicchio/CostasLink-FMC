#!/usr/bin/env python3
"""The module's FMC interface: one table, and everything derived from it.

This is the source of truth for which signal is on which FMC pin (PLAN.md section 3.1). From it come
docs/INTERFACES.md, build/fmc_pinout.json (for the schematic's FMC sheet) and one Vivado constraint file per
carrier site in gateware/constraints/. It imports nothing but the standard library, so KiCad's Python can read it.

    python3 tools/fmc_carriers.py        first: where each FMC pin lands on each carrier (build/fmc_carriers.json)
    python3 gen/fmc_pins.py              then this: the checks, the document, the constraint files

Exits 1 if a rule of PLAN.md 3.1 is broken on any carrier site.

The assignment within each half is provisional until the board is placed: pairs may be swapped within LA00-LA16 or
within LA17-LA29 to shorten the routing, by editing this table and nothing else.

2026-11-25, second form: the transmit drive became eight LVDS pairs (it was eight single-ended lines), and the
table was regrouped so that each latency path stays in one bank. docs/DESIGN_NOTES.md section 6 has the reasons.
"""
import collections
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

M2C, C2M, BOTH = "module to carrier", "carrier to module", "both ways, open drain"
# kinds: "lvds" = a differential pair; "se" = one single-ended line on one leg of a pair
# (signal, FMC name, kind, direction, group, what it is)
# Groups. The two latency paths each stay inside one FPGA bank on every carrier site:
#   CHAL  the challenge leg: window comparators in, outputs out                (LA00-LA16)
#   ANS   the answer leg: two single-threshold inputs in, transmit pairs out   (LA17-LA29)
# SLOW is everything else the module needs; OPTION is what a module on ZCU102 J4 does without (LA30-LA33).
CHAL, ANS, SLOW, CLOCK, OPTION = "challenge", "answer", "slow", "clock", "option"
FAST = (CHAL, ANS)
T = []


def pair(sig, la, group, what, direction=M2C):
    T.append((sig, "LA%02d" % la, "lvds", direction, group, what))


def line(sig, la, leg, direction, group, what):
    T.append((sig, "LA%02d_%s" % (la, leg), "se", direction, group, what))


# ---- LA00-LA16, one FPGA bank on every carrier site: the challenge leg, and quiet or input-only lines ----
# The nine comparator pairs in the order of the comparators' column, pin-40 end first (2026-11-27, Prompt 41): their
# pads are then at nine successive pitches of the connector (LA09 D14/D15, LA07 H13/H14, LA08 G12/G13, LA05 D11/D12,
# LA04 H10/H11, LA03 G9/G10, LA01 D8/D9, LA02 H7/H8, LA00 G6/G7), no two at one height, and each pair runs from its
# comparator to its pads without crossing another (DESIGN_NOTES.md 18.3). Before: IW1 to IW4 on LA00 to LA03, QW1
# to QW4 on LA04 to LA07, the sign on LA08, and QW3 and QW1 at the same height in rows C and H.
for sig, la in (("IW1", 0), ("IW2", 2), ("IW3", 1), ("IW4", 3)):
    pair(sig, la, CHAL, "I window comparator %s of 4, lowest threshold first" % sig[-1])
for sig, la in (("QW1", 5), ("QW2", 8), ("QW3", 7), ("QW4", 9)):
    pair(sig, la, CHAL, "Q window comparator %s of 4, lowest threshold first" % sig[-1])
pair("SGN_I", 4, CHAL, "sign of I, for bit streams")
# the single-ended outputs (D+2, Prompt 83): OUT0 to OUT3 on every site, in the challenge leg's bank, where the
# receiver's comparators come in (they were rev B's four triggers)
for i in range(4):
    line("OUT%d" % i, (6, 10)[i // 2], "PN"[i % 2], C2M, CHAL, "single-ended output %d, every site" % i)
# the ADC's top eight bits (of the twelve it makes): inputs to the FPGA, so they add no switching outputs to this bank
for i in range(4, 12):
    line("ADC_D%d" % i, 11 + (i - 4) // 2, "PN"[i % 2], M2C, SLOW, "ADC data bit %d; I and Q alternate on the bus" % i)
# Two single-threshold inputs on every site, in this bank, outside the latency path: the 1 pps and slow inputs. LA15
# and LA16 carried the serial bus's select address and strobe until D+2: the address went to an I2C expander, the
# strobe to LA21_N (the 1 pps's line, the 1 pps now being one of these).
pair("IN2", 15, SLOW, "single-threshold input 2, every site: the 1 pps by convention")
# LA16 was input 3 on rev B. Rev C (docs/REVC_PLAN.md section 0): the station oscillator's data and the tone's gate, which every site must have
line("ST_SDA", 16, "P", BOTH, SLOW, "the station oscillator's I2C data; 4.7 kohm to VADJ (rev B: input 3's + leg, driven by the module)")
line("CAL_ON", 16, "N", C2M, SLOW, "high lets the calibration tone into the receiver, if the expander armed it. **High through a link too, armed for RX and with the tone's supply off:** it then turns the receiver's test input away from the card's own transmitter, 23 dB more isolation (DESIGN_NOTES 19.11) (rev B: input 3's - leg, driven by the module: leave undriven there)")
# ---- LA17-LA29, one FPGA bank on every carrier site: the answer leg, and the serial bus ----
# the two inputs in the latency path, in the bank that drives the transmitter (rev B's two detector inputs' places)
pair("IN0", 17, ANS, "single-threshold input 0, every site")
pair("IN1", 18, ANS, "single-threshold input 1, every site")
# The transmit drive: four equal pairs an axis, each steering its current one way or the other into one summing
# network on the module, so the five levels of an axis are -4, -2, 0, +2, +4 units and every pair is always on
# (docs/DESIGN_NOTES.md section 6).
# The ZCU102's second site (J4) puts LA17-LA21, LA22-LA25 and LA26-LA29 in three banks, so an axis's four pairs
# are kept inside one of those runs: there, I is in one bank and Q in another, and IN0 and IN1 in a third.
for i in range(4):
    pair("TXI%d" % i, 22 + i, ANS, "transmit drive, I axis, pair %d of 4" % (i + 1), C2M)
for i in range(4):
    pair("TXQ%d" % i, 26 + i, ANS, "transmit drive, Q axis, pair %d of 4" % (i + 1), C2M)
line("SPI_SCLK", 19, "P", C2M, SLOW, "serial clock, 5 MHz at most")
line("SPI_MOSI", 19, "N", C2M, SLOW, "serial data to the module; the ADC answers on it too, so the FPGA's pin is made bidirectional")
line("SPI_MISO", 20, "P", M2C, SLOW, "serial data from the module")
line("TX_ON", 20, "N", C2M, SLOW, "high throws the T/R switch to transmit, if the expander's TR_ARM is set; low, to receive (rev B: LOOP_HOLD)")
line("TX_ENABLE", 21, "P", C2M, SLOW, "high lifts the modulator's mute, if TR_ARM is set; low at power-up (rev B: the outputs' enable too, now OUT_EN)")
line("SPI_CS_STROBE", 21, "N", C2M, SLOW, "chip-select strobe: the select the expander's address names is asserted only while this is high")
# ---- the two clock pairs: the only clocks ----
T.append(("REF_CLK", "CLK0_M2C", "lvds", M2C, CLOCK, "the station's reference: REF IN, the TCXO, the recovered VCXO or the station clock's 125 MHz"))
T.append(("ADC_DCO", "CLK1_M2C_P", "se", M2C, CLOCK, "the ADC's data clock; a single-ended line, not a pair"))
T.append(("ST_SCL", "CLK1_M2C_N", "se", BOTH, SLOW, "the station oscillator's I2C clock; 4.7 kohm to VADJ says rev C (rev B: 1 kohm to ground)"))
# ---- LA30-LA33, absent on ZCU102 J4: a module there has four inputs and four outputs ----
# (IN4 on LA31 and IN5 on LA30, 2026-12-16: the three comparators stand west to east IN4, IN5, IN6 north of their
# jacks, and their pairs run west on In2 to the connector (gen/fastpath.py inputs()); on one layer a pair cannot cross
# another, so their pads run north to south IN6, IN5, IN4 as their comparators run east to west. With IN4 on LA30,
# north of LA31, IN5's pair had to pass IN4's comparator on the south, and its jack left no room: 25 mm round, between
# the jacks' rows.)
pair("IN5", 30, OPTION, "single-threshold input 5, not on ZCU102 J4")
pair("IN4", 31, OPTION, "single-threshold input 4, not on ZCU102 J4")
pair("IN6", 32, OPTION, "single-threshold input 6, not on ZCU102 J4")
line("OUT4", 33, "P", C2M, OPTION, "single-ended output 4, not on ZCU102 J4")
line("OUT5", 33, "N", C2M, OPTION, "single-ended output 5, not on ZCU102 J4")

# the serial bus and the slow controls leave the FPGA with its gentlest edge: the clock forks to the translator and the ADC
GENTLE = ("SPI_SCLK", "SPI_MOSI", "SPI_CS_STROBE", "TX_ON", "TX_ENABLE", "ST_SDA", "ST_SCL", "CAL_ON")
# how each I/O family is constrained
FAMILY = {
    "HP": dict(lvds="IOSTANDARD LVDS DIFF_TERM_ADV TERM_100", lvds_out="IOSTANDARD LVDS", se="IOSTANDARD LVCMOS18",
               vadj="1.8 V"),
    "HR": dict(lvds="IOSTANDARD LVDS_25 DIFF_TERM TRUE", lvds_out="IOSTANDARD LVDS_25", se="IOSTANDARD LVCMOS25",
               vadj="2.5 V"),
}
# Where a leg may be spread over banks, and why. The cost is in docs/research/FASTPATH_TIMING.md.
SPLIT_OK = {("ZCU102 HPC1 (J4)", ANS): "that site puts LA17-LA29 in three banks; it is the second module's site"}
FILE = {"ZCU102 HPC0 (J5)": "zcu102_j5_hpc0", "ZCU102 HPC1 (J4)": "zcu102_j4_hpc1", "ZC706 HPC (J37)": "zc706_j37_hpc",
        "ZC706 LPC (J5)": "zc706_j5_lpc", "ZedBoard LPC": "zedboard_lpc"}


def legs(fmc_name, kind):
    """The FMC signal names a table row occupies."""
    return [fmc_name + "_P", fmc_name + "_N"] if kind == "lvds" else [fmc_name]


def main():
    path = os.path.join(HERE, "build", "fmc_carriers.json")
    if not os.path.exists(path):
        sys.exit("run tools/fmc_carriers.py first: " + path + " is missing")
    carriers = json.load(open(path), object_pairs_hook=collections.OrderedDict)
    errors, used = [], collections.OrderedDict()

    # 1. each FMC pin once; nothing needed on LA30-LA33; clocks only on the clock pairs
    for sig, fmc, kind, direction, group, what in T:
        for leg in legs(fmc, kind):
            if leg in used:
                errors.append("%s and %s both on %s" % (used[leg], sig, leg))
            used[leg] = sig
        m = re.match(r"LA(\d\d)", fmc)
        if m and int(m.group(1)) >= 30 and group != OPTION:
            errors.append("%s is on %s, which ZCU102 J4 does not connect" % (sig, fmc))
        if m and group in FAST and (int(m.group(1)) > 16) != (group == ANS):
            errors.append("%s is in the %s leg but on %s" % (sig, group, fmc))
        if fmc.startswith("CLK") and direction != M2C and sig != "ST_SCL":      # a slow bus clock, no clock of the FPGA
            errors.append("%s drives a clock pair from the carrier" % sig)
    need = [l for l in used if re.match(r"LA([012]\d)_", l)]
    counts = collections.Counter(g for s, f, k, d, g, w in T for _ in legs(f, k))

    # 2. on every site: the fast group in one bank; every pair on a true P/N pair; every needed pin connected
    site_rows = []
    for site, s in carriers.items():
        pins, fam = s["pins"], s["family"][:2]
        banks = {CHAL: collections.Counter(), ANS: collections.Counter()}
        for sig, fmc, kind, direction, group, what in T:
            for leg in legs(fmc, kind):
                d = pins.get(leg)
                if not d or not d.get("ball"):
                    if group != OPTION:
                        errors.append("%s: %s (%s) has no FPGA pin" % (site, sig, leg))
                    continue
                if group in FAST:
                    banks[group][d["bank"] if d["bank"] is not None
                                 else pins[leg[:-1] + ("N" if leg.endswith("P") else "P")]["bank"]] += 1
            if kind == "lvds":
                p, n = pins.get(fmc + "_P"), pins.get(fmc + "_N")
                if p and n and p.get("fpga_pn") and n.get("fpga_pn") and (p["fpga_pn"], n["fpga_pn"]) != ("P", "N"):
                    errors.append("%s: %s lands with its P on an FPGA %s pin" % (site, sig, p["fpga_pn"]))
        for g in FAST:
            if len(banks[g]) != 1 and (site, g) not in SPLIT_OK:
                errors.append("%s: the %s leg is spread over banks %s" % (site, g, dict(banks[g])))
        for axis in ("TXI", "TXQ"):             # an axis's four pairs switch together: one bank, on every site
            ab = set(pins[fmc + "_P"]["bank"] if pins[fmc + "_P"]["bank"] is not None else pins[fmc + "_N"]["bank"]
                     for sig, fmc, kind, direction, group, what in T if sig.startswith(axis))
            if len(ab) != 1:
                errors.append("%s: the four %s pairs are spread over banks %s" % (site, axis, sorted(ab)))
        ref = pins.get("CLK0_M2C_P") or {}
        dco = pins.get("CLK1_M2C_P") or {}
        for nm, d in (("REF_CLK", ref), ("ADC_DCO", dco)):
            if not d.get("clock"):
                errors.append("%s: %s is not on a clock-capable pin" % (site, nm))
        site_rows.append((site, fam, FAMILY[fam]["vadj"],
                          " / ".join("+".join(str(b) for b in sorted(banks[g])) for g in FAST),
                          sum(1 for l in need if pins.get(l, {}).get("ball")), len(need)))

        # the constraint file for this site
        X = ["# %s: CostasLink-FMC on this site. Generated by gen/fmc_pins.py from build/fmc_carriers.json; do not edit."
             % site, "# VADJ %s. LVDS inputs are terminated on the chip." % FAMILY[fam]["vadj"], ""]
        for sig, fmc, kind, direction, group, what in T:
            port = sig.lower()
            if kind == "lvds":
                p, n = pins.get(fmc + "_P") or {}, pins.get(fmc + "_N") or {}
                if not p.get("ball"):
                    X.append("# %s: %s is not connected on this site" % (sig, fmc))
                    continue
                X.append("set_property -dict {PACKAGE_PIN %-5s %s} [get_ports %s_p]   ;# %s, FMC %s; N on %s (FMC %s)"
                         % (p["ball"], FAMILY[fam]["lvds" if direction == M2C else "lvds_out"], port, what, p["fmc"],
                            n.get("ball"), n.get("fmc")))
            else:
                d = pins.get(fmc) or {}
                if not d.get("ball"):
                    X.append("# %s: %s is not connected on this site" % (sig, fmc))
                    continue
                X.append("set_property -dict {PACKAGE_PIN %-5s %s} [get_ports %s]   ;# %s, FMC %s, %s"
                         % (d["ball"], FAMILY[fam]["se"] + (" DRIVE 4 SLEW SLOW" if sig in GENTLE else ""), port, what, d["fmc"], direction))
        os.makedirs(os.path.join(HERE, "gateware", "constraints"), exist_ok=True)
        open(os.path.join(HERE, "gateware", "constraints", FILE[site] + ".xdc"), "w").write("\n".join(X) + "\n")

    fmc_of = {}
    for site, s in carriers.items():
        for name, d in s["pins"].items():
            fmc_of.setdefault(name, d["fmc"])
    out = [dict(signal=sig, fmc=fmc, kind=kind, direction=direction, group=group, what=what,
                pins=[fmc_of.get(l) for l in legs(fmc, kind)]) for sig, fmc, kind, direction, group, what in T]
    os.makedirs(os.path.join(HERE, "build"), exist_ok=True)
    json.dump(out, open(os.path.join(HERE, "build", "fmc_pinout.json"), "w"), indent=1)

    L = ["# The module's FMC interface", "",
         "Generated by `gen/fmc_pins.py`, which is the source of truth; do not edit. PLAN.md section 3.1 has the reasons.",
         "", "## The signals", "",
         "| signal | FMC name | FMC pins | kind | direction | what |", "|---|---|---|---|---|---|"]
    for r in out:
        L.append("| %s | %s | %s | %s | %s | %s |" % (
            r["signal"], r["fmc"] + ("_P / _N" if r["kind"] == "lvds" else ""), " / ".join(p or "?" for p in r["pins"]),
            "LVDS pair" if r["kind"] == "lvds" else "single-ended", r["direction"], r["what"]))
    cnt = lambda g: counts[g]
    L += ["", "The assignment within LA00-LA16 and within LA17-LA29 is the routed board's: each comparator pair reaches its",
          "pads without crossing another, and each axis's four transmit pairs lie side by side in the bus.", "",
          "## Polarity", "",
          "A comparator pair is high (its _P above its _N) when its arm's leg, or its input jack's signal, is above its",
          "threshold. On the board the",
          "comparators are wired with both pairs of pins exchanged (signal on IN-, threshold on IN+, OUT- to _P), which",
          "gives the same logic and lets every pair reach the connector without crossing itself. The baseband arms",
          "are not inverted: each amplifier takes the demodulator's HI on IN+, so its _P leg is 1.81 x (HI - LO) above the",
          "middle (docs/DESIGN_NOTES.md 16.1, the signs end to end). The sign of a transmit pair is as drawn: _P high",
          "raises the modulator's + baseband pin of that axis.", "",
          '**Which leg each window comparator watches.** The two lower edges of an axis are watched on the - leg, the two upper ones on the + leg:',
          '',
          '| lines | leg | the pair is high while the arm is | ',
          '|---|---|---|',
          '| IW1, IW2, QW1, QW2 | - | **below** that edge |',
          '| IW3, IW4, QW3, QW4 | + | above that edge |',
          '',
          'So a point in the middle of an axis gives four lows, and every step away from it raises one line more. Along one axis the five steps of the 5 x 5 grid read 1 2 3 4 = 1100, 0100, 0000, 0010, 0011 from the lowest to the highest',
          "(on the 3 x 3 grid only 2 and 3 move). **At a link's idle, I one step up and Q in the middle, with the windows set round that idle, all eight lines are low: 0x00.** A table, a settling delay or a test that takes any other pattern for the idle",
          'never answers on a real card (`gateware/fastpath/settle.v` had 0x33 until 2026-12-29).',
          "",
          "The fast ADC (AD9251) samples the arms as the comparators see them. **Channel A is +Q; channel B is -I**: I's",
          "+ leg goes to VIN-B (rev B; so that neither input pair crosses the other on the board), so the gateware takes",
          "I as minus channel B. The eight bits ADC_D4-D11 are the top of channel A's bus in the interleaved mode (the low four",
          "are not wired): each clock",
          "period carries channel A's sample and then channel B's of the same instant (AD9251 data sheet, figure 3);",
          "which DCO edge latches which is to be set from that figure and confirmed on the bench (docs/BRINGUP.md).", "",
          "## Pins used", "",
          "| group | pins | where |", "|---|---|---|",
          "| the challenge leg: window comparators in, outputs OUT0-OUT3 out | %d | LA00-LA16 |" % cnt(CHAL),
          "| the answer leg: inputs IN0 and IN1 in, transmit pairs out | %d | LA17-LA29 |" % cnt(ANS),
          "| slow: ADC (top eight bits), serial control, TX_ON, CAL_ON, the station oscillator's bus, input IN2 (the 1 pps) | %d | both halves |" % cnt(SLOW),
          "| clocks | %d | CLK0_M2C, CLK1_M2C |" % cnt(CLOCK),
          "| what a module on ZCU102 J4 does without: inputs IN4-IN6, outputs OUT4 and OUT5 | %d | LA30-LA33 |"
          % cnt(OPTION), "",
          "## On each carrier site", "",
          "| site | I/O family | VADJ | bank of the challenge leg / the answer leg | needed pins connected | constraint file |",
          "|---|---|---|---|---|---|"]
    for site, fam, vadj, bank, got, want in site_rows:
        L.append("| %s | %s | %s | %s | %d of %d | `gateware/constraints/%s.xdc` |" % (site, fam, vadj, bank, got, want, FILE[site]))
    L += ["", "## Checks", "",
          "Each fails the build: every FMC pin used once; nothing the module needs on LA30-LA33; each latency leg in",
          "one FPGA bank on every site (but the answer leg on ZCU102 J4, which puts LA17-LA29 in three banks: there",
          "each axis's four pairs are still in one bank); every LVDS pair on a true P and N pair; both clocks on",
          "clock-capable pins on every site; no clock pair driven by the carrier (ST_SCL is a slow bus clock on a clock pin's N leg).", "",
          "GBTCLK0_M2C (D4, D5) carries the station's 250 MHz, or the VCXO's 25 MHz, as LVDS through 100 nF on the module. It ends on a",
          "transceiver's clock pins on both ZCU102 connectors and both ZC706 ones, and nowhere on a ZedBoard.", "",
          "Result: " + ("**all pass.**" if not errors else "**%d failed:** " % len(errors) + "; ".join(errors)), ""]
    open(os.path.join(HERE, "docs", "INTERFACES.md"), "w").write("\n".join(L))

    print("%d signals on %d FMC pins: challenge leg %d, answer leg %d, slow %d, clocks %d, options %d" % (
        len(T), len(used), counts[CHAL], counts[ANS], counts[SLOW], counts[CLOCK], counts[OPTION]))
    for site, fam, vadj, bank, got, want in site_rows:
        print("  %-18s %s %s  legs in banks %s  needed pins %d/%d" % (site, fam, vadj, bank, got, want))
    for e in errors:
        print("ERROR  " + e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
