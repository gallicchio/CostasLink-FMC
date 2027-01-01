#!/usr/bin/env python3
"""The board's blocks: each adds its parts to the model and connects their pins by name (docs/METHOD.md 2.1).

A block is a function of the circuit. Reference designators carry the block's hundred: 1xx the FMC connector,
2xx and 3xx power (sixteen regulators, a decade each), 4xx housekeeping, and so on as the blocks are added
(PLAN.md section 3).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fmc_pins                                                         # noqa: E402
import lib                                                              # noqa: E402


def rails(c):
    """What the carrier gives (docs/research/FMC_FACTS.md section 2: each within 5 %)."""
    c.rail("12P0V", 12.0, source="the carrier, FMC C35 and C37; 1 A at most")
    c.rail("3P3V", 3.3, source="the carrier, FMC C39, D36, D38, D40; 3 A at most")
    c.rail("3P3VAUX", 3.3, source="the carrier, FMC D32; 20 mA at most")
    c.rail("VADJ", 1.8, source="the carrier, FMC G39 and H40: 1.8 V on a ZCU102, 2.5 V on a ZC706 or ZedBoard, "
                               "0 V on a ZCU102 until the EEPROM is written")


def fmc(c):
    """The connector, the identity EEPROM, and what the standard asks of a module with no JTAG device."""
    c.block = "fmc"
    conn = {"GND": "GND", "12P0V": "12P0V", "3P3V": "3P3V", "3P3VAUX": "3P3VAUX", "VADJ": "VADJ"}
    for sig, name, kind, direction, group, what in fmc_pins.T:
        if kind == "lvds":
            conn[name + "_P"], conn[name + "_N"] = sig + "_P", sig + "_N"
            c.pair(sig, sig + "_P", sig + "_N")
        else:
            conn[name] = sig
    conn.update(SCL="FMC_SCL", SDA="FMC_SDA", GA0="FMC_GA0", GA1="FMC_GA1",
                PG_C2M=None,                                # the carrier's power good: the module does not need it
                TDI="JTAG_LOOP", TDO="JTAG_LOOP",           # no JTAG device: TDI joined to TDO (rule 5.53)
                PRSNT_M2C_L="GND",                          # present (rule 5.74)
                GBTCLK0_M2C_P="GBTCLK_P", GBTCLK0_M2C_N="GBTCLK_N")
    c.add("J101", lib.fmc_connector(), **conn)
    c.pair("GBTCLK", "GBTCLK_P", "GBTCLK_N")
    # The strap that says rev C: this line rests high, where rev B's 1 kohm holds it low (docs/REVC_PLAN.md section 1).
    # To VADJ itself, on the FMC's side of the shifter U1501, and fitted in every variant.
    c.two("R101", lib.R("4k7"), "ST_SCL", "VADJ")
    c.two("R105", lib.R("4k7"), "ST_SDA", "VADJ")
    c.two("R106", lib.R("2k2"), "CAL_ON", "GND")          # as R401: beats the pull-up of an FPGA that is not loaded
    c.must_rest_low("CAL_ON", "no tone until the FPGA says so")

    # the identity EEPROM: on the auxiliary supply alone, so a carrier that gives no VADJ can still read and
    # write it (PLAN.md 3.1). Address pins from the carrier's GA pins: GA1 to E0, GA0 to E1 (FMC_FACTS.md 3).
    c.add("U101", lib.ic("M24C02"), VCC="3P3VAUX", VSS="GND", SCL="FMC_SCL", SDA="FMC_SDA",
          E0="EE_E0", E1="EE_E1", E2="GND", WC="EE_WC")
    c.two("C101", lib.C("100n"), "3P3VAUX", "GND")
    c.two("R102", lib.R("100R"), "FMC_GA1", "EE_E0")
    c.two("R103", lib.R("100R"), "FMC_GA0", "EE_E1")
    c.two("R104", lib.R("10k"), "EE_WC", "GND")             # low: writable. No pad to tie it high


def power(c):
    """The module's rails (docs/DESIGN_NOTES.md sections 1 and 10). First stage: the linear regulators. The two
    eFuses that join the FMC's 12 V and the jack, the two buck converters and the charge pump for -2.5 V go in when
    their data sheets are read; until then the buses they make are declared here with the figures they will have.
    References 2xx; each regulator takes a decade."""
    c.block = "power"
    R, C, FB = lib.R, lib.C, lib.FB
    # the 12 V bus: the FMC's 12 V (11.4 to 12.6 V) or the jack, each through an eFuse (to come)
    # ---- the 12 V bus: the FMC's 12 V or the jack, each through a TPS259470A, the jack first ----
    # The data sheet's own priority arrangement (its figure 8-10): the jack's eFuse says "my input is good" on
    # AUXOFF, which holds the FMC's eFuse off through its OVLO pin. AUXOFF is pulled up from the jack itself, so
    # that with no jack nothing can lift it (an unpowered part lets the pin sit as high as 1 V).
    ef = lib.ic("tps259470")
    c.regulator("U200", "OUT", "12V_BUS", 12.0, 0.05, "12P0V", kind="switch", dropout=0.1,
                note="the FMC's 12 V through U200 (1.25 A limit), or the jack through U350 (2.5 A), the jack first")
    c.rail("12V_JACK", 12.0, lo=10.0, hi=15.75, source="the auxiliary DC jack: a supply of 11 to 15 V and 3 A; locked out above 17 V")
    c.filtered("JACK_IN", "12V_JACK", drop=0.55)                      # behind the reverse-polarity diode
    c.add("J350", lib.dc_jack_vertical(), TIP="12V_JACK", SLEEVE="GND")
    c.two("D350", lib.D("SS34", lcsc="C8678"), "JACK_IN", "12V_JACK")   # cathode to the eFuse: a reversed plug sees a diode
    c.two("C350", C("10u", "1206"), "JACK_IN", "GND")
    c.two("C351", lib.electrolytic(), "JACK_IN", "GND")               # its resistance damps the ring of a plug-in (rev C)
    # A TVS across the eFuse's input (rev B; the audit of CLAUDE_PCB.md's lessons, 2026-12-01). A supply plugged in
    # rings to about twice its voltage on a ceramic input, and the series diode holds the peak on C350: 24 V from a
    # 12 V supply, 30 V from the 15 V the jack's label allows, where the TPS259470A's IN is rated 28 V (its sheet
    # 6.1, and its section on transients asks for a TVS). 20 V standoff, so the 20 V supply of the states below leaves
    # it off; it breaks down from 22.2 V. SMF20A in SOD-123FL, 200 W: the ring
    # of a plug-in is little energy, and the SMA package's SMAJ20A did not fit under the jack with the diode
    # (Prompt 54 cleared the top below the jack for its label).
    c.two("D351", lib.D("SMF20A", package="SOD-123F", lcsc="C353298"), "JACK_IN", "GND")
    for ref, vin, ilm, ov in (("U200", "12P0V", "2k67", None), ("U350", "JACK_IN", "1k33", "OV_JACK")):
        k = ref[1:3]
        c.add(ref, ef, IN=vin, OUT="12V_BUS", GND="GND", OVLO=ov or "JACK_GOOD", AUXOFF="JACK_GOOD" if ov else None,
              FLT="FLT_%s_N" % k, DVDT="DVDT_" + k, ILM="ILM_" + k, ITIMER="ITIMER_" + k, **{"EN/UVLO": "UV_" + k})
        c.two("R%s0" % k, R("402k"), vin, "UV_" + k)                   # on above 10 V; 3.4 V on the pin at 28 V
        c.two("R%s1" % k, R("54k9"), "UV_" + k, "GND")
        c.two("R%s2" % k, R(ilm), "ILM_" + k, "GND")                   # the limit, and 0.18 mA per ampere to read
        c.two("C%s3" % k, C("10n"), "DVDT_" + k, "GND")                # the bus's capacitors charge at 13 mA (0.2 V a ms into 66 uF)
        c.two("C%s4" % k, C("2n2"), "ITIMER_" + k, "GND")              # an overload of under 2 ms is let pass
        c.two("R%s5" % k, R("100k"), "3V3_D", "FLT_%s_N" % k)
    c.second_source("U350", "OUT")
    # Locked out above 16.7 to 17.9 V, back below 15.2 to 16.3 V at JACK_IN, which is the jack less D350's 0.25 V or more:
    # a 15 V supply comes back after the ring of its own plug-in. The mast switches U1301 and U1351 hang on JACK_IN itself; since rev C
    # their OVLO pins have the same divider (blocks2.antennas), so a wrong 20 V supply cannot reach an antenna's cable. Until
    # 2026-12-24 this was 34.8 k: out above 14.6 V, back below 13.3 V in the worst case, so that a supply over 13.5 V
    # could stay locked out from the moment it was plugged in, where the label at the jack says 11 to 15 V
    # (tools/jack_range.py, a gate).
    c.two("R356", R("402k"), "JACK_IN", "OV_JACK")
    c.two("R357", R("30k1"), "OV_JACK", "GND")
    # JACK_GOOD, while U350 lets go of it: 1.53 V or more from the moment U350 itself is on (AUXOFF's 3 uA of leakage counted), over the 1.223 V at which the FMC's eFuse U200 is off for certain;
    # 2.5 V at 15.4 V. AUXOFF is made for 5 V; U200's OVLO for 1.5, and bears 6.5: TI ties the two together at a logic supply's level as well (tps25947.txt Figure 8-10). A wrong 28 V would make 4.7 V.
    # Its notes ask for 350k or more where the wrong polarity can reach a pin: here D350 blocks it and D351 holds JACK_IN at -0.7 V, so some -0.1 V gets there. 402k over 56k2, here until 2026-12-31, gave 1.12 V at U350's lowest threshold: from 9.7 to 10.8 V at JACK_IN
    # both eFuses could be on, and the carrier fed the bus beside the jack (Astra's A1; tools/jack_range.py, a gate, has this divider too now)
    c.two("R358", R("51k"), "JACK_IN", "JACK_GOOD")
    c.two("R359", R("10k"), "JACK_GOOD", "GND")
    # holds the bus through a changeover: two 22 uF 25 V (no 1206 of 100 uF is rated for the 12.6 V bus)
    c.two("C205", C("22u", "1206"), "12V_BUS", "GND")
    c.two("C206", C("22u", "1206"), "12V_BUS", "GND")
    # the FMC's eFuse is 130 mm from those: its own capacitors at its IN and OUT pins, as its sheet asks (section 9.4 and
    # the layout guide: 0.1 uF or more at IN, 1 uF or more at OUT). Missing until 2026-12-24.
    c.two("C208", C("100n"), "12P0V", "GND")
    c.two("C207", C("1u", "0603"), "12V_BUS", "GND")

    # ---- the two buck converters: TPS62933F, forced continuous, 1.66 MHz (RT = 12 k: 17293 kHz x 12^-0.942, the sheet's equation 2), no spread spectrum ----
    # 0.8 V at FB; 4.7 uH gives 0.33 and 0.38 A of ripple: its current-mode control wants some 10 % of its 3 A or more (tps62933.txt L1860),
    # and at 2.16 MHz (9.09 k, until 2026-12-29) both had less, the 3.8 V one 0.26. The enable divider starts them when the bus passes 9.4 V
    # and keeps EN under its 5.5 V (1.6 V at 12.6 V). On-time at 12.6 V in: 181 ns for 3.8 V, against 70 ns minimum.
    def buck(n, rail, volts, rtop, note):
        ref, k = "U3%d0" % n, rail.split("_")[0]
        c.regulator(ref, "SW", rail, volts, 0.022, "12V_BUS", kind="buck", dropout=1.5, imax=3000, eff=0.88, note=note)
        c.add(ref, lib.ic("tps62933f"), VIN="12V_BUS", GND="GND", SW="SW_" + k, BST="BST_" + k, FB="FB_" + k,
              EN="EN_" + k, SS="SS_" + k, RT="RT_" + k)
        c.two("C3%d0" % n, C("10u", "1206"), "12V_BUS", "GND")
        c.two("C3%d1" % n, C("100n"), "12V_BUS", "GND")
        c.two("C3%d2" % n, C("100n"), "BST_" + k, "SW_" + k)
        c.two("L3%d0" % n, lib.L("4u7"), "SW_" + k, rail)
        c.two("C3%d3" % n, C("22u", "1206"), rail, "GND")
        c.two("C3%d4" % n, C("22u", "1206"), rail, "GND")
        c.two("R3%d0" % n, R(rtop), rail, "FB_" + k)
        c.two("R3%d1" % n, R("10k0"), "FB_" + k, "GND")
        c.two("R3%d2" % n, R("100k"), "12V_BUS", "EN_" + k)
        c.two("R3%d3" % n, R("14k7"), "EN_" + k, "GND")
        c.two("C3%d5" % n, C("10n"), "SS_" + k, "GND")
        c.two("R3%d4" % n, R("12k"), "RT_" + k, "GND")
    # Both dividers of 0.1 % since 2026-12-31 (Astra's A2, A3): the converter's own 2 % (0.784 to 0.816 V at FB) is then all there is. With 1 % parts the 5.5 V bus could stand at 5.73 V, over the
    # TPS7A94's 5.7; and the 3.8 V bus at 3.66, which less the board's own 0.12 V left the station clock's regulator too little to hold the switcher's ripple back (38k3 for 37k4: 70 mV more)
    buck(2, "5V5_SW", 5.52, "59k0", "5.40 to 5.64 V: under the TPS7A94's 5.7 V, and its dropout above 5.05 V")
    buck(3, "3V8_SW", 3.86, "38k3", "3.78 to 3.95 V")

    def bead(ref, bus, node, cap="10u"):
        """A ferrite from a bus to a regulator's input, with the input capacitor: -> the filtered node."""
        c.filtered(node, bus, drop=0.05)
        c.two("FB%s" % ref, FB("600R"), bus, node)
        c.two("C%s0" % ref, C(cap, "0805"), node, "GND")
        return node

    # ---- 8 V for the PA, from the bus: TPS7A4700, its output set by grounding program pins ----
    # 1.4 V + 6.4 V (6P4V1) + 0.2 V (0P2V) = 8.0 V. Enabled by PA_EN, which rests low.
    n = bead("21", "12V_BUS", "12V_PA")
    c.regulator("U210", "OUT", "8V0_PA", 8.0, 0.02, "12V_BUS", dropout=0.45 + 0.05, imax=1000)
    c.add("U210", lib.ic("tps7a47"), IN=n, OUT="8V0_PA", SENSE="8V0_PA", EN="PA_EN", NR="PA_NR", GND="GND", EP="GND",
          **{"6P4V1": "GND", "0P2V": "GND", "6P4V2": None, "3P2V": None, "1P6V": None, "0P8V": None, "0P4V": None,
             "0P1V": None})
    c.two("C211", C("1u"), "PA_NR", "GND")
    c.two("C212", C("22u", "1206"), "8V0_PA", "GND")
    c.two("C213", C("22u", "1206"), "8V0_PA", "GND")
    c.two("R211", R("100k"), "PA_EN", "GND")
    c.must_rest_low("PA_EN", "the PA has no supply until the transmit enable is given")

    # ---- TPS7A94: 150 uA into a resistor at NR/SS sets the output; FB_PG's divider sets power-good at 87 % ----
    # (Until 2026-12-16 at 95 %: with the sheet's limits, FB_PG 0.19 to 0.21 V and 100 nA (tps7a94.txt L374, L380),
    # the set current's 1 % (L283) and 1 % resistors, the trip could sit above the output, and one PG low holds the
    # SPI translator off through RAILS_PG: design review round 1, GPT-6.3 Astra's P2. At 87 % the worst trip is
    # 5 % under the worst output; the divider's 11.8 kohm keeps the full current limit (under 12.5 k, L1528). The
    # fast start ends at PG, so the last 13 % comes on NR/SS's own time constant, about 0.4 s to within 1 %.)
    def a94(n, bus, rail, volts, rset, rtop, imax=1000, dropout=0.24, en=None):
        ref = "U2%d0" % n
        node = bead("2%d" % n, bus, "%s_IN_%s" % (bus.split("_")[0], rail.split("_", 1)[-1]))
        c.regulator(ref, "OUT", rail, volts, 0.015, bus, dropout=dropout + 0.05, imax=imax)
        c.add(ref, lib.ic("tps7a94"), IN=node, OUT=rail, SNS=rail, EN_UV=en or ("EN_" + rail), PG="RAILS_PG",
              FB_PG="FB_" + rail, GND="GND", EP="GND", **{"NR/SS": "NR_" + rail})
        if en is None:
            c.two("R2%d1" % n, R("100k"), node, "EN_" + rail)         # on whenever its input is there
        c.two("R2%d2" % n, R(rset), "NR_" + rail, "GND")
        c.two("C2%d2" % n, C("4u7", "0603"), "NR_" + rail, "GND")
        c.two("R2%d3" % n, R(rtop), rail, "FB_" + rail)
        c.two("R2%d4" % n, R("12k4"), "FB_" + rail, "GND")
        c.two("C2%d5" % n, C("10u", "0805"), rail, "GND")
        c.two("C2%d6" % n, C("10u", "0805"), rail, "GND")
    a94(2, "5V5_SW", "5V0_RX", 4.98, "33k2", "255k")
    a94(3, "5V5_SW", "5V0_TX", 4.98, "33k2", "255k")
    # 5V0_A at 5.10 V: the DAC60508s' gain of two on their internal 2.5 V reference needs VDD of 5.0 V or more, or
    # they raise a reference alarm and drive every output to 0 V (APPLICATION_FACTS_BB.md, dac60508.txt L398, L1678).
    # Its load is about 50 mA. The regulator's dropout does not shrink with the load: its current source runs out of room first (tps7a94.txt L1512),
    # 140 mV typically at 1 mA as well (L328). Until 2026-12-29 12 mV stood here. In the worst corner of both dividers 0.2 V are there, less the bead.
    a94(4, "5V5_SW", "5V0_A", 5.10, "34k0", "261k", dropout=0.14)
    # +2.5 V (and -2.5 V, power3) only while the carrier gives VADJ, as the comparators' 3.3 V is: the four detector
    # comparators and the reference clock's buffer are on these rails and drive LVDS into the carrier's bank, and
    # until rev B nothing held them off while that bank was unpowered (the module on its DC jack with the carrier
    # off, or a ZCU102 before its controller has raised VADJ). CMP_EN is VADJ x 100/110: 1.56 V at the least VADJ
    # (1.71 V) against this regulator's 1.25 V turn-on at most and the charge pump's 1.2 V (tps7a94.txt L368,
    # lm27761.txt L202).
    a94(5, "3V8_SW", "2V5", 2.475, "16k5", "121k", en="CMP_EN")
    c.gate("2V5", "VADJ")
    # every TPS7A94's power-good is open drain: joined, and pulled up to the logic rail, they are "rails good"
    c.two("R209", R("47k"), "3V3_D", "RAILS_PG")

    # ---- TPS7A20: fixed 3.3 V and 1.8 V, 300 mA each ----
    t33 = lib.ic("tps7a20")
    t18 = lib.variant(t33, "TPS7A2018", "TPS7A2018PDBVR", "C963430")

    def a20(n, rail, volts=3.3, ptype=None, en=None):
        ref = "U2%d0" % n
        node = bead("2%d" % n, "3V8_SW", "3V8_IN_%s" % rail.split("_", 1)[-1], cap="1u")
        c.regulator(ref, "OUT", rail, volts, 0.02, "3V8_SW", dropout=0.145 + 0.05, imax=300)
        c.add(ref, ptype or t33, IN=node, OUT=rail, EN=en or node, GND="GND")
        c.two("C2%d1" % n, C("2u2", "0603"), rail, "GND")
    a20(6, "3V3_PLL_RX")
    a20(7, "3V3_PLL_TX")
    a20(8, "3V3_A")
    a20(9, "3V3_D")
    # the comparators' rail is on only while the carrier gives VADJ, so they push nothing into an unpowered bank
    # (DESIGN_NOTES.md 2.2): the regulator's enable is VADJ itself, through a resistor
    c.block = "power"
    node = "CMP_EN"
    c.two("R281", R("10k"), "VADJ", node)
    c.two("R282", R("100k"), node, "GND")
    c.block = "power"


def power2(c):
    """The rest of the power block's regulators (kept apart only so the references stay in decades)."""
    c.block = "power"
    R, C, FB = lib.R, lib.C, lib.FB
    t33 = lib.ic("tps7a20")
    t18 = lib.variant(t33, "TPS7A2018", "TPS7A2018PDBVR", "C963430")
    for ref, rail, volts, pt, en in (("U300", "3V3_CMP", 3.3, t33, "CMP_EN"), ("U310", "1V8_ADC", 1.8, t18, None)):
        node = "3V8_IN_%s" % rail.split("_", 1)[-1]
        c.filtered(node, "3V8_SW", drop=0.05)
        c.two("FB" + ref[1:], FB("600R"), "3V8_SW", node)
        c.two("C%s1" % ref[1:3], C("1u"), node, "GND")
        c.regulator(ref, "OUT", rail, volts, 0.02, "3V8_SW", dropout=0.145 + 0.05, imax=300)
        c.add(ref, pt, IN=node, OUT=rail, EN=en or node, GND="GND")
        if en == "CMP_EN":
            c.gate(rail, "VADJ")
        c.two("C%s2" % ref[1:3], C("2u2", "0603"), rail, "GND")


def power3(c):
    """-2.5 V for the detector comparators: LM27761, an inverting charge pump with its own regulator.
    VOUT = -1.22 V x (R1 + R2) / R2 with R2 at least 50 k: 105 k and 100 k give -2.50 V."""
    c.block = "power"
    R, C, FB = lib.R, lib.C, lib.FB
    node = "3V8_IN_NEG"
    c.filtered(node, "3V8_SW", drop=0.05)
    c.two("FB340", FB("600R"), "3V8_SW", node)
    c.regulator("U340", "VOUT", "N2V5", -2.5, 0.04, "3V8_SW", kind="inverter", imax=250)
    c.gate("N2V5", "VADJ")
    c.add("U340", lib.ic("lm27761"), VIN=node, GND="GND", EP="GND", CPOUT="CP_NEG", VOUT="N2V5", VFB="FB_N2V5", EN="CMP_EN",
          **{"C1+": "CP_C1P", "C1-": "CP_C1N"})
    c.two("C340", C("4u7", "0603"), node, "GND")
    c.two("C341", C("1u"), "CP_C1P", "CP_C1N")
    c.two("C342", C("4u7", "0603"), "CP_NEG", "GND")
    c.two("C343", C("2u2", "0603"), "N2V5", "GND")
    # Seven comparators hang between 2V5 and this rail. At switch-off the pump stops first, and their 20 mA each would lift the rail above ground until 2V5 is empty;
    # their sheet allows VEE no more than ground (tlv3801.txt L246). The diode holds it: the fan switch's own part (2026-12-29)
    c.two("D340", lib.D("B5819W", package="SOD-123", lcsc="C8598"), "GND", "N2V5")       # cathode on ground
    c.two("R340", R("105k"), "N2V5", "FB_N2V5")
    c.two("R341", R("100k"), "FB_N2V5", "GND")


def io(c):
    """Where the FPGA's slow lines cross into the module (docs/DESIGN_NOTES.md sections 2 and 3). References 4xx.

    Five lines from the FPGA through one SN74AXC8T245 (VADJ to the 3.3 V logic rail), enabled only while the
    module's rails are good; two lines to the FPGA through single SN74AXC1T45; the select decoder (its address from
    the expander U1202 since D+2); the two attenuators' latch lines inverted."""
    c.block = "io"
    R, C = lib.R, lib.C
    # channels 3 to 5 carried the select address until D+2 (Prompt 83), which moved it to an I2C expander (U1202) to
    # free LA15 and LA16 for inputs: their A inputs to ground now, their B outputs open
    out = [("SPI_SCLK", "SCLK_D"), ("SPI_MOSI", "MOSI_D"), ("GND", None), ("GND", None),
           ("GND", None), ("SPI_CS_STROBE", "CS_STB"), ("TX_ON", "TX_ON_M"), ("TX_ENABLE", "TX_EN")]
    conn = {"VCCA": "VADJ", "VCCB": "3V3_D", "GND": "GND", "DIR1": "VADJ", "DIR2": "GND", "OE": "XLT_OE_N"}
    for i, (a, b) in enumerate(out, 1):                  # DIR1 high, DIR2 low: all eight from A to B
        conn["A%d" % i], conn["B%d" % i] = a, b
    c.add("U400", lib.ic("sn74axc8t245"), **conn)
    # The clock's 280 mm go to nine chips and the translator's edge takes under a nanosecond: unloaded by a resistor it
    # rang 1.2 V back through the chips' thresholds (sim/slow_lines.py, 2026-12-24). 330 ohm: 0.12 V. The data the same, so
    # that both are late together. The bus runs at 5 MHz at most.
    c.two("R405", R("330R"), "SCLK_D", "SCLK")
    c.two("R406", R("330R"), "MOSI_D", "MOSI")
    c.two("C400", C("100n"), "VADJ", "GND")
    c.two("C401", C("100n"), "3V3_D", "GND")
    # the enable: off (high, by R400) until "rails good" lets the open-drain inverter pull it low
    c.two("R400", R("10k"), "VADJ", "XLT_OE_N")
    c.add("U401", lib.ic("sn74lvc1g06"), A="RAILS_PG", Y="XLT_OE_N", VCC="3V3_D", GND="GND")
    c.two("C402", C("100n"), "3V3_D", "GND")
    # what must rest off: the transmit enable on both sides of the translator, and the select strobe
    c.two("R401", R("2k2"), "TX_ENABLE", "GND")          # beats an unconfigured FPGA's pull-up
    c.two("R420", R("2k2"), "SPI_CS_STROBE", "GND")      # the same for the select strobe: no part is picked while the FPGA's pins are still pulled up (Astra's A8)
    c.two("R402", R("10k"), "TX_EN", "GND")
    c.two("R403", R("10k"), "CS_STB", "GND")
    # LOOP_HOLD comes from the expander U1202 since rev C: 4.7 kohm, against the expander's pull-up of 100 uA at most
    # (0.47 V; U638 reads up to 0.6 V as low)
    c.two("R404", R("4k7"), "LOOP_HOLD_M", "GND")
    c.two("R408", R("2k2"), "TX_ON", "GND")
    c.two("R409", R("10k"), "TX_ON_M", "GND")
    c.must_rest_low("TX_ON", "receive and mute until the FPGA says otherwise")
    c.must_rest_low("TX_ON_M", "the same line on the module's side, while the translator is disabled")
    c.must_rest_low("TX_ENABLE", "the transmitter is off until the FPGA says otherwise")
    c.must_rest_low("TX_EN", "the same line on the module's side, while the translator is disabled")
    c.must_rest_low("CS_STB", "no part is selected while the translator is disabled")

    # the select decoder: three address lines and a strobe to eight selects, active low
    sel = ["CS_SYN_RX_N", "CS_SYN_TX_N", "SEL_ATT_RX_N", "SEL_ATT_TX_N", "CS_DAC_N", "CS_VCXO_N", "CS_ADC_M_N", "CS_TELEM_N"]
    c.add("U402", lib.ic("sn74lvc138a"), A="CS_A0", B="CS_A1", C="CS_A2", G1="CS_STB", G2A="GND", G2B="GND",
          VCC="3V3_D", GND="GND", **{"Y%d" % i: n + "_Y" for i, n in enumerate(sel)})
    for i, n in enumerate(sel):                          # rev C: an edge of a nanosecond on 100 to 200 mm needs its end matched
        c.two("R%d" % (410 + i), R("100R"), n + "_Y", n)
    c.two("C403", C("100n"), "3V3_D", "GND")
    # an attenuator is transparent while its latch line is high: its line is the select inverted, resting low
    c.add("U403", lib.ic("sn74lvc2g04"), VCC="3V3_D", GND="GND", **{"1A": "SEL_ATT_RX_N", "1Y": "LE_ATT_RX_Y",
                                                                   "2A": "SEL_ATT_TX_N", "2Y": "LE_ATT_TX_Y"})
    c.two("R418", R("100R"), "LE_ATT_RX_Y", "LE_ATT_RX")
    c.two("R419", R("100R"), "LE_ATT_TX_Y", "LE_ATT_TX")
    c.two("C404", C("100n"), "3V3_D", "GND")

    # to the FPGA: B (3.3 V) to A (VADJ), DIR low
    one = lib.ic("sn74axc1t45")
    for n, (b, a) in ((5, ("MISO_M", "SPI_MISO")), (7, ("CS_ADC_M_N", "CS_ADC_N"))):      # (U406, the 1 pps's, gone)
        c.add("U40%d" % n, one, VCCA="VADJ", VCCB="3V3_D", GND="GND", DIR="GND", A=a, B=b)
        c.two("C4%d0" % n, C("100n"), "VADJ", "GND")
        c.two("C4%d1" % n, C("100n"), "3V3_D", "GND")
    c.two("R407", R("10k"), "VADJ", "CS_ADC_N")          # the fast ADC is deselected while its translator is off



# Until the sheets that use them exist, each FMC signal ends on the connector alone. The model would call that a
# one-pin net, which is right: build_model.py lists them as "waiting for their sheet" instead of as errors.
WAITING = "waiting for its sheet"
