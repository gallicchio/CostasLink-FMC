#!/usr/bin/env python3
"""The radio's blocks (PLAN.md sections 3.3 to 3.9; docs/DESIGN_NOTES.md sections 6 to 12).

References: 5xx the synthesizers, 6xx the reference and the loops, 7xx the transmitter, 8xx the receiver and its
arms, 9xx the comparators, the fast ADC and the threshold DACs, 10xx the detector inputs, 11xx the trigger outputs,
12xx housekeeping (expanders, telemetry, LEDs), 13xx the antenna jacks and their mast feeds.

Values that are not settled yet carry the word "provisional" in their comment, with what settles them.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lib                                                              # noqa: E402

R, C, L, FB = lib.R, lib.C, lib.L, lib.FB
DCB = "100p"         # an RF DC block: 100 pF C0G 0402, as the PMA3 and ADL5375 data sheets' own circuits use
# The block at an antenna jack is part of the match (2026-12-29): the bias tee's 6.8 nH, the 1 k tap and their pads load the 50 ohm line there, and with
# 100 pF the stretch from the jack to the first device returned 10 to 13 dB at both jacks. An antenna's cable then makes an echo of its own, near the
# limit of the 5 x 5 grid's decision (sim/concept/cable_echo.py). 1.5 pF is 18 ohm of reactance in series, which takes up what those parts do:
# sim/aslaid/chains.py, a gate. Class 1 dielectric, 50 V, for the mast feed's 12 V.
JACKB = "1p5"
CHOKE = "6n8"        # the mast feed's choke at the line, 0402 wire-wound (LQW15AN6N8G80D, 1.45 A)
SW_BLK = "47p"       # the RF switch's blocks: "CBL = 47 pF for >1 GHz" (SKY13370, APPLICATION_FACTS_RF.md)


def decouple(c, ref, rail, vals=("100n",)):
    """Capacitors from a supply pin to ground: ref is the first reference, numbered up from there."""
    n = int(ref[1:])
    for i, v in enumerate(vals):
        c.two("C%d" % (n + i), C(v, "0603" if v in ("4u7", "10u") else "0402"), rail, "GND")


# ---------------------------------------------------------------------------------------------------------------
def synth(c):
    """Two MAX2871 synthesizers, rev A's circuit (DESIGN_NOTES.md 12): the receive one on the VCXO, the transmit
    one on the TCXO or REF IN. Output A, differential, to the demodulator's or modulator's LO through 27 nH pull-ups
    at the pins and 1.5 pF blocks; output B unused (off in its register at power-up)."""
    c.block = "synth"
    for base, k, rail, le, ld in ((500, "RX", "3V3_PLL_RX", "CS_SYN_RX_N", "LD_RX"),
                                  (520, "TX", "3V3_PLL_TX", "CS_SYN_TX_N", "LD_TX")):
        u = "U%d" % base
        c.add(u, lib.ic("max2871"), CLK="SCLK", DATA="MOSI", LE=le, CE="CE_" + k, SW=None, CP_OUT="CP_" + k,
              VCC_CP=rail, VCC_PLL=rail, VCC_RF=rail, VCC_VCO=rail, VCC_DIG=rail, VCC_SD=rail,
              GND_CP="GND", GND_PLL="GND", GND_RF="GND", GND_VCO="GND", GND_TUNE="GND", GND_DIG="GND", GND_SD="GND",
              EP="GND", RFOUTA_P="RFA_P_" + k, RFOUTA_N="RFA_N_" + k, RFOUTB_P=rail, RFOUTB_N=rail,   # unused: "tied directly to VCC_RF"
              NOISE_FILT="NF_" + k, TUNE="TUNE_" + k, RSET="RSET_" + k, BIAS_FILT="BF_" + k, REG="REG_" + k,
              LD=ld, RFOUT_EN="RFEN_" + k, REF_IN="REFIN_" + k, MUX=None)
        b = base
        for i in range(6):                                   # one 100 nF at each of the six supply pins
            c.two("C%d" % (b + 1 + i), C("100n"), rail, "GND")
        c.two("C%d" % (b + 7), C("10u", "0603"), rail, "GND")
        c.two("C%d" % (b + 17), C("100n"), rail, "GND")      # on the back, at the vias of pins 28 (VCC_DIG) and 32 (VCC_SD): the six stand 9 to 12 mm of copper from those two (Astra's C5)
        c.two("C%d" % (b + 18), C("100n"), rail, "GND")
        c.two("R%d" % (b + 1), R("10k"), rail, "CE_" + k)
        c.two("R%d" % (b + 2), R("10k"), rail, "RFEN_" + k)
        c.two("R%d" % (b + 3), R("5k1"), "RSET_" + k, "GND")
        c.two("C%d" % (b + 8), C("1u"), "NF_" + k, "GND")
        c.two("C%d" % (b + 9), C("1u"), "BF_" + k, "GND")
        c.two("C%d" % (b + 10), C("1u"), "REG_" + k, "GND")
        # the loop filter: 80 kHz at a 25 MHz phase detector (rev A's values)
        c.two("C%d" % (b + 11), C("390p"), "CP_" + k, "GND")
        c.two("R%d" % (b + 4), R("820R"), "CP_" + k, "LF_" + k)
        c.two("C%d" % (b + 12), C("6n8"), "LF_" + k, "GND")
        c.two("R%d" % (b + 5), R("2k"), "CP_" + k, "TUNE_" + k)
        c.two("C%d" % (b + 13), C("160p"), "TUNE_" + k, "GND")
        c.two("C%d" % (b + 14), C("100n"), "REF_" + k, "REFIN_" + k)
        # output A: a pull-up at each pin, a block to the LO line. The synthesizer's + output drives the mixer's - LO
        # input and its - the +: two chips with pins numbered the same way round, side by side on one face, meet pin
        # for opposite pin, so the pair would otherwise cross (a via in a 5.8 GHz line; 2026-11-26, LO_RX_N and both
        # LO_TX lines had needed one). The LO's sign is free: it turns I and Q both over (the demodulator), or the
        # carrier's phase by 180 degrees (the modulator); the Costas loop's I x Q and a BPSK decision are blind to it.
        c.two("L%d" % (b + 1), L("27n", "0402"), rail, "RFA_P_" + k)
        c.two("L%d" % (b + 2), L("27n", "0402"), rail, "RFA_N_" + k)
        c.two("C%d" % (b + 15), C("1p5"), "RFA_P_" + k, "LO_%s_N" % k)
        c.two("C%d" % (b + 16), C("1p5"), "RFA_N_" + k, "LO_%s_P" % k)


# ---------------------------------------------------------------------------------------------------------------
def clocks(c):
    """The references (DESIGN_NOTES.md 12): TCXO and VCXO at 25 MHz; REF IN through a comparator; a switch choosing the transmit
    synthesizer's reference (TCXO or REF IN), which also leaves on REF OUT; a buffer that sends either reference to
    the carrier's clock pair as LVDS; the VCXO's control from a DAC or from the analog loop; the fast ADC's own
    oscillator. (The 1 pps comes in on a single-threshold input since D+2: inputs(), below.)"""
    c.block = "clocks"
    c.add("Y600", lib.ic("tcxo25"), VCC="3V3_PLL_TX", GND="GND", OUT="TCXO_OUT", **{"E/D_NC": "3V3_PLL_TX"})
    c.two("C600", C("100n"), "3V3_PLL_TX", "GND")
    c.add("Y610", lib.ic("vcxo25"), VDD="3V3_PLL_RX", GND="GND", OUT="VCXO_OUT", VC="VCXO_VC")
    c.two("C610", C("100n"), "3V3_PLL_RX", "GND")
    c.two("R611", R("33R"), "REF_RX_SRC", "REF_RX")               # the receive synthesizer's reference: the VCXO, or in
    #                                                               one-carrier mode the station's 125 MHz (U1621, blocks3)
    c.two("C611", C("10n"), "VCXO_VC", "GND")

    # REF IN (D+2, Prompt 83): a single-threshold input as the seven are (front_end, below), on the front edge
    # (Prompt 10). 50 ohm for a GPSDO's sine (threshold 0 V), AC terminated for a CMOS square from a source that
    # wants no DC load (threshold at the middle of its swing). The comparator's LVDS into a receiver with its own
    # 110 ohm and a 3.3 V output, which takes the place of rev B's Schmitt squarer: the synthesizer's reference input
    # wants 0.7 V peak to peak or more, one LVDS leg gives 0.35 V. Its output goes where the squarer's went (the
    # transmit reference's switch, so REF OUT and the carrier's clock too), not to the FMC.
    front_end(c, "REFIN", lib.sma_vertical(slim=True), 650, full=True)
    threshold_buffer(c, "U652", ("C657", "C658"), "REFIN")
    c.add("U651", lib.ic("sn65lvdt2"), VCC="3V3_A", GND="GND", A="REFIN_P", B="REFIN_N", R="REFIN_SQ")
    c.two("C656", C("100n"), "3V3_A", "GND")
    # the transmit reference: REF_TX_SRC comes from the multiplexers of blocks3.references() (rev C: U660 is gone)
    c.two("R660", R("100k"), "REF_SEL", "GND")
    c.must_rest_low("REF_SEL", "the transmit synthesizer starts on the TCXO")
    c.two("R661", R("33R"), "REF_TX_SRC", "REF_TX")
    # REF OUT: the transmit reference again, buffered, 33 ohm into the cable
    c.add("U670", lib.ic("sn74lvc1g34dck"), A="REFOUT_SRC", Y="REFOUT_DRV", VCC="3V3_A", GND="GND", NC=None)
    c.two("C670", C("100n"), "3V3_A", "GND")
    c.two("R670", R("33R"), "REFOUT_DRV", "REFOUT_JACK")
    c.add("J670", lib.sma_vertical(slim=True), SIG="REFOUT_JACK", GND="GND")

    # The carrier's clock: CDCLVD1204 on 2.5 V; input 0 the transmit reference, input 1 the VCXO.
    #
    # Each source through a buffer of its own (SN74LVC1G34), 124 ohm at the buffer, the line across the board, and at the
    # clock buffer's pin 10 nF and 68.1 ohm to VAC_REF (the line's end: a 0.10 mm stripline here is about 62 ohm), the
    # - input on VAC_REF itself (its sheet's description: "the appropriate bias voltage, VAC_REF, must be applied to
    # the unused negative input pin"). The pin sees 3.3 V x 68.1 / (68.1 + 124 + the driver's some 20 ohm) = 1.06 Vpp
    # about VAC_REF (1.1 to 1.35 V), on an edge the 74LVC makes and not the oscillator. 1.06 V and no more because of
    # the first edge after the clock has stood still (power-up, the reference switch changing over): the 10 nF then
    # holds the line's resting level and the whole step lands on one side of VAC_REF, 1.35 + 1.17 = 2.52 V or
    # 1.1 - 1.17 = -0.07 V at the corners (the rail 5 % high, the driver 10 ohm), inside the pin's -0.2 V to
    # VCC + 0.2 V (sim/clk_edge.py; 68.1 and 100 ohm, a faster edge, would reach 3.3 V and -0.85 V).
    #
    # Until 2026-11-27 each source drove a 1k/1k divider at its own end and the divided clock crossed the board (the
    # VCXO's 55 mm) to a 10 nF at the pin. The clock buffer's sheet characterises an LVCMOS input at 1.5 V/ns (20 to
    # 80 %); the oscillators' own edges are up to 5 ns (VCXO) and 8 ns (TCXO) into 15 pF, and 500 ohm of divider into
    # 9 pF of line and pin made that 0.11 to 0.22 V/ns on a 500 ohm line among the SPI and telemetry lines: an edge
    # that slow is moved by a few millivolts of crosstalk and can cross the threshold twice. (And its first edge after
    # a rest reached 1.25 + 1.65 = 2.9 V at the pin.) DESIGN_NOTES.md 17.8. Found when that line was the one net the
    # first full route left in pieces.
    c.add("U640", lib.ic("cdclvd1204"), VCC="2V5", GND="GND", EP="GND", IN_SEL="CLK_SEL_B", VAC_REF="VAC_REF",
          INP0="CLKIN0_P", INN0="VAC_REF", INP1="CLKIN1_P", INN1="VAC_REF",
          OUTP0="REF_CLK_P", OUTN0="REF_CLK_N", OUTP1=None, OUTN1=None, OUTP2=None, OUTN2=None, OUTP3=None, OUTN3=None)
    c.two("C640", C("100n"), "2V5", "GND")
    c.two("C641", C("10n"), "2V5", "GND")
    c.two("C642", C("100n"), "VAC_REF", "GND")
    for n, src, rail, u, p in ((0, "REF_TX_SRC", "3V3_PLL_TX", "U665", "CLKIN0_P"), (1, "VCXO_OUT", "3V3_PLL_RX", "U615", "CLKIN1_P")):
        b = 6400 + 10 * n
        # on its source's own rail: the edge it draws current on is the reference's own
        c.add(u, lib.ic("sn74lvc1g34dck"), A=src, Y="CLK%d_DRV" % n, VCC=rail, GND="GND", NC=None)
        c.two("C" + u[1:], C("100n"), rail, "GND")
        c.two("R%d" % b, R("124R"), "CLK%d_DRV" % n, "CLK%d_LINE" % n)        # at the driver: sets the swing
        c.two("C%d" % b, C("10n"), "CLK%d_LINE" % n, p)                       # at the clock buffer's pin
        c.two("R%d" % (b + 2), R("68R1"), "VAC_REF", p)                       # the line's end, and the pin's bias
    # IN_SEL is a 2.5 V pin: the expander's 3.3 V through a divider, low (input 0) at rest
    c.two("R668", R("4k7"), "CLK_SEL", "CLK_SEL_B")       # (R655/R656 until D+2; REF IN's front end took 650-658)
    c.two("R669", R("10k"), "CLK_SEL_B", "GND")
    c.must_rest_low("CLK_SEL_B", "the carrier's clock starts on the transmit reference")

    # the VCXO's control: DAC8551 (16 bits, the FPGA's loop) or the analog integrator, by a switch (DAC at rest)
    c.add("U620", lib.ic("dac8551"), VDD="3V3_A", VREF="VREF_VC", VFB="VC_DAC", VOUT="VC_DAC", SYNC="CS_VCXO_N",
          SCLK="SCLK", DIN="MOSI", GND="GND")
    c.two("C620", C("100n"), "3V3_A", "GND")
    c.two("R620", R("100R"), "3V3_A", "VREF_VC")
    c.two("C621", C("1u"), "VREF_VC", "GND")
    c.add("U630", lib.ic("ts5a3159"), COM="VC_SW", NC="VC_DAC", NO="VC_ANA", IN="LOOP_SEL", **{"V+": "3V3_A"},
          GND="GND")
    c.two("R631", R("100R"), "VC_SW", "VCXO_VC")         # the DAC and the op-amp see 100 ohm before the 10 nF
    c.two("C630", C("100n"), "3V3_A", "GND")
    c.two("R630", R("100k"), "LOOP_SEL", "GND")
    c.must_rest_low("LOOP_SEL", "the VCXO starts on the DAC, which powers up at a known code")
    # the analog loop: rev A's integrator of the Q arm, with a reset switch across its capacitor (REVB U4), and the
    # mid-point that every common mode comes from, on the same dual op-amp
    c.add("U635", lib.ic("opa2388"), **{"V+": "3V3_A", "V-": "GND", "-IN A": "INT_SUM", "+IN A": "INT_REF",
                                        "OUT A": "VC_ANA", "+IN B": "VMID_DIV", "-IN B": "VMID_DRV", "OUT B": "VMID_DRV"})
    c.two("R639", R("22R"), "VMID_DRV", "VMID")          # its capacitive-load curve stops at 1 nF: 22 ohm before 1 uF
    c.two("C635", C("100n"), "3V3_A", "GND")
    # R632 and R633 are the loop's zero (100 nF x 1.2 k = 120 us, 1.3 kHz). Without them the integrator and the VCXO are two
    # integrators in a row: the phase margin is below zero at every level and the loop swings, it does not lock. They were
    # lost between rev A (75 us) and rev B, found 2026-12-24. With 49.9 k (it was 10 k) the margin is 45 degrees or more
    # for an idle of 0.15 to 0.9 V between the arm's outputs (sim/lock/analog_loop.py, a gate). Inside U638's loop they
    # also hold the current of its closing on a charged C636 to 3 mA, where the switch alone let amperes through.
    c.two("R635", R("49k9"), "Q_AMPP", "INT_SUM")
    c.two("R636", R("49k9"), "Q_AMPN", "INT_REF")
    c.two("C636", C("100n"), "INT_SUM", "INT_Z")
    c.two("R632", R("1k2"), "INT_Z", "VC_ANA")
    c.two("C637", C("100n"), "INT_REF", "INT_ZR")
    c.two("R633", R("1k2"), "INT_ZR", "VMID")
    c.add("U638", lib.ic("ts5a3159"), COM="INT_SUM", NO="VC_ANA", NC=None, IN="LOOP_HOLD_M", **{"V+": "3V3_A"},
          GND="GND")
    c.two("C638", C("100n"), "3V3_A", "GND")
    # the mid-point: 2.40 V from 3.3 V, buffered
    c.two("R637", R("3k74"), "3V3_A", "VMID_DIV")
    c.two("R638", R("10k"), "VMID_DIV", "GND")
    c.two("C639", C("100n"), "VMID_DIV", "GND")
    c.two("C631", C("1u"), "VMID", "GND")

    # the fast ADC's oscillator: 80 MHz at 1.8 V, AC coupled into CLK+, CLK- held at AC ground
    c.add("Y690", lib.osc80(), VDD="1V8_ADC", OE="1V8_ADC", OUT="ADC_OSC", GND="GND")
    c.two("C690", C("100n"), "1V8_ADC", "GND")
    c.two("C691", C("100n"), "ADC_OSC", "ADC_CLKP")
    c.two("C692", C("100n"), "ADC_CLKN", "GND")


# ---------------------------------------------------------------------------------------------------------------
def tx(c):
    """The transmitter (DESIGN_NOTES.md 6): the LVDS drive networks, the ADL5375-05, a PE43711, the PMA3-83LN+ as
    driver, the PMA3-83MP+ on 8 V, a 1 k pick-off to a switch that sends it to a log detector or to the receiver
    (self-test). The modulator is mute until TX_ON and TR_ARM say otherwise; OUT0 to OUT3 are off until software sets OUT_EN."""
    c.block = "tx"
    for ax, b in (("I", 700), ("Q", 720)):
        for k in range(4):
            c.two("R%d" % (b + 2 * k), R("68R1"), "TX%s%d_P" % (ax, k), "TX%s_JP" % ax)
            c.two("R%d" % (b + 2 * k + 1), R("68R1"), "TX%s%d_N" % (ax, k), "TX%s_JN" % ax)
        c.two("R%d" % (b + 8), R("174R"), "TX%s_JP" % ax, "BB%sP" % ax)
        c.two("R%d" % (b + 9), R("124R"), "BB%sP" % ax, "GND")
        c.two("R%d" % (b + 10), R("174R"), "TX%s_JN" % ax, "BB%sN" % ax)
        c.two("R%d" % (b + 11), R("124R"), "BB%sN" % ax, "GND")
        c.two("R%d" % (b + 12), R("909R"), "TRIM_%sP" % ax, "BB%sP" % ax)
        c.two("R%d" % (b + 13), R("909R"), "TRIM_%sN" % ax, "BB%sN" % ax)
    c.add("U740", lib.ic("adl5375"), IBBP="BBIP", IBBN="BBIN", QBBP="BBQP", QBBN="BBQN", LOIP="LO_TX_P",
          LOIN="LO_TX_N", RFOUT="TX_MOD", VPS1="5V0_TX", VPS2="5V0_TX", COMM="GND", EP="GND", NC=None, DSOP="TX_MUTE")
    decouple(c, "C740", "5V0_TX", ("100p", "100n"))
    decouple(c, "C742", "5V0_TX", ("100p", "100n", "10u"))
    c.two("C745", C(DCB), "TX_MOD", "TX_A1")
    c.add("U750", lib.ic("pe43711"), RF1="TX_A1", RF2="TX_A2", VDD="3V3_PLL_TX", GND="GND", LE="LE_ATT_TX", CLK="SCLK",
          SI="MOSI", **{"P/S": "3V3_PLL_TX", "C0.25": "GND", "C0.5": "GND", "C1": "GND", "C2": "GND", "C4": "GND",
                        "C8": "GND", "C16": "GND"})
    decouple(c, "C750", "3V3_PLL_TX", ("100p", "100n"))
    c.two("C752", C(DCB), "TX_A2", "TX_D_IN")

    gain_block = lambda *a: ln_block(c, *a)

    gain_block("U760", "TX_D_IN", "TX_D_OUT", "5V5_GB_TX", 760)
    c.two("C763", C(DCB), "TX_D_OUT", "TX_P_IN")
    # the PA, its maker's circuit: 33 nH 0603 choke, 0.3 pF at each RF pin, 10 pF, 1 uF, 10 uF; Iadj at 1.7 V
    # (115 uA) from its own 8 V through 3.48 k / 1 k, so the bias goes when the PA's supply does
    c.add("U770", lib.ic("pma3_83mp"), **{"RF-IN": "TX_P_IN", "RF-OUT & VDD": "TX_P_OUT", "NC": None,
                                          "Ground": "GND", "Iadj": "PA_IADJ"})
    c.tie("U770", ("1", "3", "4", "5", "6", "7", "9", "10", "11"), "GND")    # as its test board (pma3_83mp.txt L184)
    c.two("L770", L("33n", "0603"), "TX_P_OUT", "BIAS_U770")
    c.filtered("TX_P_OUT", "BIAS_U770", drop=0.02)
    c.filtered("BIAS_U770", "8V0_PA", drop=0.0)
    c.two("R770", R("0R", "0603"), "8V0_PA", "BIAS_U770")
    for i, v in enumerate(("10p", "1u", "10u")):
        c.two("C%d" % (770 + i), C(v, "0603" if v == "10u" else "0402"), "BIAS_U770", "GND")
    c.two("C774", C("0p3"), "TX_P_IN", "GND")
    # The output's 0.3 pF, the maker's test board's: a place, not fitted. On this board the output pin's own pad and
    # line already are that capacitance, and with the 0.3 pF added the chain as laid loses 0.4 to 1.0 dB across the
    # band (33.7 / 35.3 / 34.0 / 34.2 dB at 5.0 / 5.5 / 5.8 / 6.0 GHz without it, 32.7 / 34.9 / 33.4 / 33.5 with:
    # sim/aslaid/cascade.py on the routed board, 2026-11-27; DESIGN_NOTES.md 17.11). The input's stays: without it the
    # chain gains 1.2 dB at 5.0 GHz and loses 1.3 to 1.7 dB at 5.8 to 6.0.
    c.two("C775", C("0p3"), "TX_P_OUT", "GND", dnp=True)
    c.two("R771", R("3k48"), "8V0_PA", "PA_IADJ")
    c.two("R772", R("1k"), "PA_IADJ", "GND")
    c.two("C773", C(DCB), "TX_P_OUT", "TX_OUT")
    # the pick-off: 1 k into the switch (0.21 dB off the line; -26 dB of the line at the switch)
    c.two("R775", R("1k"), "TX_OUT", "TX_TAP")
    c.add("U780", lib.ic("sky13370"), RFC="TX_TAP_B", RF1="TXDET_SW", RF2="ST_SW", V1="ST_V1", V2="ST_V2", GND="GND")
    c.two("R780", R("100k"), "ST_V1", "GND")
    c.two("R781", R("100k"), "ST_V2", "GND")
    c.two("C781", C(SW_BLK), "TXDET_SW", "TXDET_IN")
    c.two("C782", C(SW_BLK), "ST_SW", "ST_LINE")
    c.must_rest_low("ST_V1", "the self-test switch is off until software sets it")
    c.must_rest_low("ST_V2", "the self-test switch is off until software sets it")
    log_detector(c, "U790", "TXDET_IN", "TXDET_V", 790)
    c.two("C776", C(SW_BLK), "TX_TAP", "TX_TAP_B")
    # OUT0 to OUT3 are held off unless the expander enables them (rev C: until then with the modulator, by TX_EN; a clock
    # output must not stop because the transmitter does. The modulator's own mute is in blocks3.transmit_receive())
    c.add("U795", lib.ic("sn74lvc1g06"), A="OUT_EN", Y="OUT_INH", VCC="3V3_D", GND="GND", NC=None)
    c.two("C795", C("100n"), "3V3_D", "GND")
    c.two("R795", R("10k"), "5V0_OUT", "OUT_INH")       # the drivers' own 5 V, as R1620 and R1622 (5V0_TX until 2026-12-29: with one of the two rails missing
                                                        # the pin stood at 1 V, a low, or above its supply)
    c.two("R796", R("4k7"), "OUT_EN", "GND")
    c.must_rest_low("OUT_EN", "no output pulse until software enables the outputs")


def ln_block(c, u, rf_in, rf_out, feed, b, l_in="18n"):
    """PMA3-83LN+ as its maker draws it (pma3_83ln.txt L165-L171, L208-L213): 18 nH from RF-IN to ground (l_in), the
    bias through 39 nH to pin 8, at the choke's supply end 1 nF where the maker has 10 pF, and 10 nF; the output block is the next stage's."""
    c.add(u, lib.ic("pma3_83ln"), **{"RF-IN": rf_in, "RF-OUT & DC-IN": rf_out, "NC": None, "Ground": "GND"})
    # the "not connected" pads its maker's test board grounds (pma3_83ln.txt L179: all but 11 and 12), as there: the
    # S-parameters the chain model uses were measured that way (rev B, the CLAUDE_PCB.md audit, 2026-12-01)
    c.tie(u, ("1", "3", "4", "5", "6", "7", "9", "10"), "GND")
    c.two("L%d" % b, L("39n", "0402"), rf_out, "BIAS_" + u)
    c.two("L%d" % (b + 1), L(l_in, "0402"), rf_in, "GND")
    c.two("R%d" % b, R("0R", "0603"), feed, "BIAS_" + u)        # the feed, a place for a damping resistor
    c.filtered("BIAS_" + u, feed, drop=0.02)
    c.filtered(rf_out, "BIAS_" + u, drop=0.02)                 # the pin's supply arrives through the choke
    # Not the maker's 10 pF (2026-12-29): here the 10 nF is 10 mm of strip away, and 10 pF resonates with that strip near 800 MHz. The
    # choke's cold end is then not cold, and the receiver's two amplifiers, which share a rail, are not stable into every antenna
    # (mu 0 to 0.3 from 755 to 915 MHz). With 1 nF the pair is as stable as on two perfect rails: sim/aslaid/rail_loop.py, a gate.
    c.two("C%d" % b, C("1n"), "BIAS_" + u, "GND")
    c.two("C%d" % (b + 1), C("10n"), "BIAS_" + u, "GND")
    c.two("C%d" % (b + 2), C("4u7", "0603"), feed, "GND")


def log_detector(c, u, rf, vout, b):
    """AD8317: a 51 ohm match and two blocks at its input (the data sheet's figure is 52.3 ohm; 51 is a Preferred part
    at JLCPCB, and with the detector's own input it is 48.9 ohm: under 0.1 dB, which calibration takes out; Prompt 27),
    VSET to VOUT (measurement mode), TADJ through 500 ohm for 5.8 GHz."""
    c.add(u, lib.ic("ad8317"), INHI="%s_HI" % u, INLO="%s_LO" % u, VPOS="3V3_A", COMM="GND", EPAD="GND",
          VSET=vout, VOUT=vout, CLPF=None, TADJ="%s_TADJ" % u)
    c.two("R%d" % b, R("51R"), rf, "GND")
    c.two("C%d" % b, C("47n"), rf, "%s_HI" % u)                 # 47 nF, "for 1 MHz to 10 GHz" (L705)
    c.two("C%d" % (b + 1), C("47n"), "%s_LO" % u, "GND")
    c.two("R%d" % (b + 1), R("499R"), "%s_TADJ" % u, "GND")
    c.two("C%d" % (b + 2), C("100n"), "3V3_A", "GND")
    c.two("C%d" % (b + 3), C("100p"), "3V3_A", "GND")


# ---------------------------------------------------------------------------------------------------------------
def rx(c):
    """The receiver after its jack (PLAN.md 3.3): the self-test injection, PMA3-83LN+ as LNA, PE43711, PMA3-83LN+
    as gain, a 1 k pick-off to a log detector, rev A's balun into the ADL5380, and its I and Q outputs DC coupled
    into one THS4541 each at a gain of 1.81 from the demodulator's pins (402 / (22 + 200) ohm) on 5 V, outputs about the 2.40 V mid-point. No filter bank on these first
    boards: the band is the antennas' until the frequencies are chosen (PLAN.md 3.3)."""
    c.block = "rx"
    c.two("R801", R("1k"), "INJ_LINE", "RX_IN")                    # self-test or calibration tone in (U1680, blocks3): -26 dB, off the line by 0.21 dB
    gain_block = lambda *a: ln_block(c, *a)

    # 2.7 nH at the first input, not the maker's 18 nH: with the jack's 1.5 pF it matches the 13 mm from the antenna to the amplifier (JACKB above).
    # The return at the jack's end goes from 11 dB to over 20, the loss before the first amplifier from 1.0 to 0.5 dB (2026-12-29).
    ln_block(c, "U810", "RX_IN", "RX_L_OUT", "5V5_GB_RX", 810, l_in="2n7")
    c.two("C813", C(DCB), "RX_L_OUT", "RX_A1")
    c.add("U820", lib.ic("pe43711"), RF1="RX_A1", RF2="RX_A2", VDD="3V3_A", GND="GND", LE="LE_ATT_RX", CLK="SCLK",
          SI="MOSI", **{"P/S": "3V3_A", "C0.25": "GND", "C0.5": "GND", "C1": "GND", "C2": "GND", "C4": "GND",
                        "C8": "GND", "C16": "GND"})
    decouple(c, "C820", "3V3_A", ("100p", "100n"))
    c.two("C822", C(DCB), "RX_A2", "RX_G_IN")
    gain_block("U830", "RX_G_IN", "RX_G_OUT", "5V5_GB_RX", 830)
    c.two("C833", C(DCB), "RX_G_OUT", "RX_G_PAD")
    # 3 dB before the balun: with no attenuation set, the gain block's 1 dB point would drive the demodulator past its +15 dBm
    c.two("R836", R("18R"), "RX_G_PAD", "RX_DEM")
    c.two("R837", R("300R"), "RX_G_PAD", "GND")
    c.two("R838", R("300R"), "RX_DEM", "GND")
    c.two("R835", R("1k"), "RX_G_PAD", "RXDET_TAP")
    c.two("C835", C(DCB), "RXDET_TAP", "RXDET_IN")
    log_detector(c, "U840", "RXDET_IN", "RXDET_V", 840)

    # the demodulator, through rev A's balun; both balanced legs blocked (the balun has a DC path to ground)
    c.add("T850", lib.balun(), UNBAL="RX_DEM", BAL1="BAL_1", BAL2="BAL_2", GND="GND")
    c.two("C850", C("1p5"), "BAL_1", "DEM_RFP")
    c.two("C851", C("1p5"), "BAL_2", "DEM_RFN")
    c.add("U850", lib.ic("adl5380"), RFIP="DEM_RFP", RFIN="DEM_RFN", LOIP="LO_RX_P", LOIN="LO_RX_N",
          ENBL="GND", ADJ=None, NC=None,    # ENBL low (or open) = enabled (pin table L234; rev A grounded it)
          VCC1="5V0_RX", VCC2="5V0_RX", VCC3="5V0_RX",
          GND1="GND", GND2="GND", GND3="GND", GND4="GND", EP="GND",
          IHI="DEM_IHI_S", ILO="DEM_ILO_S", QHI="DEM_QHI_S", QLO="DEM_QLO_S")
    # Each output pair back-terminated (2026-11-27, Prompt 41): the chip has 25 ohm in series with each pin on chip
    # (its sheet's "50 ohm differential output impedance"), the pair to the amplifiers is 100 ohm between its legs
    # (50 ohm a leg, sim/pair_xsec.py) and ends in the amplifier's 2 x 200 ohm. 22 ohm more at each pin makes the
    # source 47 ohm a leg: what the far end reflects is absorbed here, and the amplifier sees one clean step
    # (without them: 20 % of overshoot and a ring every 0.65 ns). It costs 0.9 dB (400 / 494 against 400 / 450).
    for k, n in ((867, "DEM_IHI"), (868, "DEM_ILO"), (877, "DEM_QHI"), (878, "DEM_QLO")):
        c.two("R%d" % k, R("22R"), n + "_S", n)
    decouple(c, "C852", "5V0_RX", ("100p", "100n"))
    decouple(c, "C854", "5V0_RX", ("100p", "100n"))
    decouple(c, "C856", "5V0_RX", ("100p", "100n", "10u"))

    # the arms: gain 1.81 from the demodulator's pins (402 / (22 + 200) ohm; 1.63 from its internal source, which adds
    # 25 ohm a leg, adl5380.txt L606), Vocm from the mid-point; the demodulator's 3.2 to 3.8 V common mode puts
    # the amplifier's inputs near 3.1 V (provisional: the THS4541's input range on 5 V is being read).
    # Each output drives its comparators through 22 ohm (2026-11-26, the top-to-bottom review): the THS4541's sheet
    # says a capacitive load straight on its output "can lead to an unstable response" and asks for series Ro, with
    # the feedback taken at the pin (its section 7.7, figure 7-11: 17 ohm for 22 pF at a gain of 2). The comparators'
    # inputs and their copper are 5 to 8 pF a leg. The ADC's divider and the fallback integrator tap the amplifier's
    # own pin, so neither hangs on the comparators' net.
    ths = lib.ic("ths4541")
    for ax, u, b, hi, lo in (("I", "U860", 860, "DEM_IHI", "DEM_ILO"), ("Q", "U870", 870, "DEM_QHI", "DEM_QLO")):
        c.add(u, ths, **{"IN+": "%s_INP" % ax, "IN-": "%s_INN" % ax, "OUT+": "%s_AMPP" % ax, "OUT-": "%s_AMPN" % ax,
                         "Vs+": "5V0_A", "Vs-": "GND", "EP": "GND", "Vocm": "%s_VOCM" % ax, "PD": "%s_PD" % ax,
                         "FB+": "%s_FBP" % ax, "FB-": "%s_FBN" % ax})        # the outputs again, on the inputs' side: joined inside the chip
        # PD on the comparators' own rail (rev B, 2026-12-01): the arms are on exactly when the comparators are.
        # With the carrier's VADJ off, CMP_EN turns 3V3_CMP off (no LVDS into an unpowered FPGA bank); an amplifier
        # left on would hold its arm at 2.4 V and drive its comparators' inputs through 22 ohm into their clamps,
        # 10 mA or more where the TLV3801 allows 10 mA and its supply + 0.3 V (its sheet L230 to L233). PD is on
        # above (Vs-) + 1.7 V and off below + 0.7 V (THS4541 sheet L392 to L397); the TPS7A20's output discharge
        # holds a disabled 3V3_CMP near 0 V. Through 10 kohm: 3V3_CMP (a TPS7A20, up in a millisecond) can be up
        # before 5V0_A (a TPS7A94 whose 4.7 uF soft start takes about 11 ms: its sheet's equation 3), and PD's limit is Vs+ + 0.5 V and
        # 20 mA (its sheet L183 to L190): 10 kohm holds that case to 0.3 mA and costs 0.5 mV of the pin's 50 nA.
        c.two("R%d" % (b + 9), R("10k"), "3V3_CMP", "%s_PD" % ax)
        # (2026-11-27, Prompt 41) LO into IN- and HI into IN+, which they were not: at the demodulator each pair's
        # HI pin is the southern one and at the amplifier IN- is the northern, and a pair laid as a pair does not
        # cross itself. So the arms are NOT inverted: with its feedback from OUT+ to IN-, the THS4541 gives
        # OUT+ - OUT- = (402/222) x (what drives IN+'s 22 + 200 ohm - what drives IN-'s) = 1.81 (HI - LO). (Until rev B this
        # comment said both arms were inverted, as they had been before Prompt 41 put HI on IN-; re-derived for
        # the CLAUDE_PCB.md audit's lesson on signs. Either way both axes alike: a half turn at most, which the
        # carrier loop takes out; the one mirror is the ADC's channel B, below.)
        c.two("R%d" % b, R("200R"), lo, "%s_INN" % ax)
        c.two("R%d" % (b + 1), R("200R"), hi, "%s_INP" % ax)
        c.two("R%d" % (b + 2), R("402R"), "%s_INN" % ax, "%s_FBP" % ax)
        c.two("R%d" % (b + 3), R("402R"), "%s_INP" % ax, "%s_FBN" % ax)
        c.two("R%d" % (b + 5), R("22R"), "%s_AMPP" % ax, "%s_OUTP" % ax)
        c.two("R%d" % (b + 6), R("22R"), "%s_AMPN" % ax, "%s_OUTN" % ax)
        # 0.5 pF across each 402 ohm, fitted since 2026-12-29 (an empty place until then). The amplifier alone overshoots 10 % at this
        # gain (its sheet's 7.5), and with the board's 2.3 pF at each summing node and the transmit drive's own ringing a step came
        # out 19 to 29 % too far (two models): on the 5 x 5 grid's two-step moves the return to the idle then passes the far side's
        # threshold. It also let 2.5 dB more noise through than the documents count. With 0.5 pF: 10 to 17 %, 0.9 dB, 63 degrees of
        # phase margin in place of 48. NOT MORE THAN 0.5 pF: the amplifier's own gain levels off at 7 dB near 750 MHz, where its phase
        # passes -180 (its figures 66 and 67), and a bigger capacitor feeds more of that back: 5.0 dB of gain margin with 0.5 pF, 2.5 with
        # 1 pF, none with 2 pF. sim/baseband.py stops under 4.5 dB.
        c.two("C%d" % b, C("0p5"), "%s_INN" % ax, "%s_FBP" % ax)
        c.two("C%d" % (b + 1), C("0p5"), "%s_INP" % ax, "%s_FBN" % ax)
        c.two("C%d" % (b + 2), C("2p2"), hi, lo, dnp=True)       # a place for the 400 MHz low-pass
        # 1 kohm (rev B; 100 ohm before): for the 11 ms 5V0_A takes to rise, VMID (on 3V3_A, up in a millisecond)
        # pushes into Vocm's clamp on an unpowered amplifier: (2.4 - 0.5) V / 1 kohm is 2 mA, not 19 mA. Vocm's
        # 0.7 uA at most costs 0.7 mV of common mode; with the 100 nF the filter is 1.6 kHz.
        c.two("R%d" % (b + 4), R("1k"), "VMID", "%s_VOCM" % ax)
        c.two("C%d" % (b + 3), C("100n"), "%s_VOCM" % ax, "GND")
        c.two("C%d" % (b + 4), C("100n"), "5V0_A", "GND")
        c.two("C%d" % (b + 5), C("10n"), "5V0_A", "GND")


# ---------------------------------------------------------------------------------------------------------------
def comparators(c):
    """Eight window comparators and the sign comparator (DESIGN_NOTES.md 7): TLV3801 on 3V3_CMP, LVDS out to the
    connector. The two upper windows of an axis on its + leg and the two lower on its - leg, so every threshold is
    above the 2.40 V mid-point. Each threshold through 1 kohm with 1 uF at the pin."""
    c.block = "cmp"
    tlv = lib.ic("tlv3801")
    rows = [("U900", "I_OUTN", "IW1"), ("U901", "I_OUTN", "IW2"), ("U902", "I_OUTP", "IW3"), ("U903", "I_OUTP", "IW4"),
            ("U904", "Q_OUTN", "QW1"), ("U905", "Q_OUTN", "QW2"), ("U906", "Q_OUTP", "QW3"), ("U907", "Q_OUTP", "QW4"),
            ("U908", "I_OUTP", "SGN_I")]
    for i, (u, leg, out) in enumerate(rows):
        th = "TH_" + out
        # Both pairs of pins swapped (2026-11-27, Prompt 41): the signal on IN-, the threshold on IN+, OUT- to the
        # connector's P pin and OUT+ to its N pin. The logic at the FPGA is the same (the pair is high when the
        # signal is above the threshold). The comparator stands with its output end toward the connector, OUT+ on
        # the north corner and OUT- on the south; the connector's N pads are the north ones: the pair runs to its
        # pads without crossing itself (DESIGN_NOTES.md 18.3).
        c.add(u, tlv, **{"IN-": leg, "IN+": th + "_F", "OUT-": out + "_P", "OUT+": out + "_N", "VCC": "3V3_CMP",
                         "VEE": "GND", "GND": "GND", "Thermal Pad": "GND"})
        c.swap(u, "IN-", leg)
        # 1 kohm (rev B; 100 ohm before): the DACs are on 5 V and always up, the comparators' 3.3 V only with the
        # carrier's VADJ, so a code held while 3V3_CMP is off, or a code above 3.6 V written by mistake, puts at most
        # (5 - 0.6) V / 1 kohm = 4.4 mA into the comparator's input clamp, under its 10 mA. The threshold's filter is
        # 1 ms instead of 0.1 ms; thresholds are set, not swept.
        c.two("R%d" % (900 + 2 * i), R("1k"), th, th + "_F")
        c.two("C%d" % (900 + 2 * i), C("1u"), th + "_F", "GND")
        c.two("C%d" % (901 + 2 * i), C("100n"), "3V3_CMP", "GND")
    c.two("C920", C("10u", "0603"), "3V3_CMP", "GND")


def adc(c):
    """AD9251-80 (PLAN.md 3.5): Q on channel A, minus I on B, each through a divider that brings the arm's 2.40 V common
    mode to the converter's 0.9 V and its swing to 0.38 of itself; the twelve high bits of A's multiplexed bus to
    the carrier. Its serial lines come from the carrier's side of the translator (VADJ, the bus's own supply)."""
    c.block = "adc"
    conn = {"AVDD": "1V8_ADC", "DRVDD": "VADJ", "GND": "GND", "NC": None, "CLK+": "ADC_CLKP", "CLK-": "ADC_CLKN",
            "SYNC": "GND", "OEB": "GND", "PDWN": "GND", "CSB": "CS_ADC_N", "SCLK/DFS": "SPI_SCLK",
            "SDIO/DCS": "SPI_MOSI", "VIN+A": "ADC_AP", "VIN-A": "ADC_AN", "VIN+B": "ADC_BP", "VIN-B": "ADC_BN",
            "VREF": "ADC_VREF", "SENSE": "GND", "VCM": "ADC_VCM", "RBIAS": "ADC_RBIAS", "DCOA": "ADC_DCO",
            "DCOB": None, "ORA": None, "ORB": None, "D0A": None, "D1A": None}
    for i in range(12):                     # the low four not wired since D+2 (Prompt 83): their pins went to I/O
        conn["D%dA" % (i + 2)] = "ADC_D%d" % i if i >= 4 else None
    for i in range(14):
        conn["D%dB" % i] = None
    c.add("U910", lib.ic("ad9251"), **conn)
    for i in range(4):
        c.two("C%d" % (950 + i), C("100n"), "1V8_ADC", "GND")
        c.two("C%d" % (954 + i), C("100n"), "VADJ", "GND")
    c.two("C958", C("10u", "0603"), "1V8_ADC", "GND")
    c.two("C959", C("1u"), "ADC_VREF", "GND")
    c.two("C961", C("100n"), "ADC_VREF", "GND")
    c.two("C962", C("100n"), "ADC_VCM", "GND")
    c.two("R950", R("10k"), "ADC_RBIAS", "GND")
    # 200 over 124 ohm: 77 ohm a leg into the converter with 1.5 pF across, about 200 MHz, so the samples see the same
    # edge the comparators do (2026-11-26: 1 k over 604 with 4.7 pF was 29 MHz, where PLAN.md 3.5 asks for the edge and
    # sim/lock samples the arms' own 320 MHz). The arm's 2.40 V becomes 0.92 V; each leg takes 7.4 mA from its arm.
    # Q on channel A, as drawn; I on channel B and turned over (I's + leg on VIN-B): the Q arm is the northern one
    # on the board and channel A's pins the northern, and at each arm the + leg's tap is north of the - leg's while
    # channel B's pins have - north of +. So neither pair crosses the other or itself (rev B; until then I was on A
    # and Q on B, and the pairs were not laid as pairs). The gateware takes I as minus channel B (docs/INTERFACES.md).
    for n, (leg, pin) in enumerate((("I_AMPP", "ADC_BN"), ("I_AMPN", "ADC_BP"), ("Q_AMPP", "ADC_AP"),
                                    ("Q_AMPN", "ADC_AN"))):
        c.two("R%d" % (951 + 2 * n), R("200R"), leg, pin)
        c.two("R%d" % (952 + 2 * n), R("124R"), pin, "GND")
    c.two("C963", C("1p5"), "ADC_AP", "ADC_AN")
    c.two("C964", C("1p5"), "ADC_BP", "ADC_BN")


def dacs(c):
    """Three DAC60508 in a chain on one select (DESIGN_NOTES.md 3): the window thresholds; the sign threshold and the
    seven inputs' thresholds; the transmit trims and REF IN's threshold. 5 V, internal reference at a gain of two (provisional: the data sheet's
    reference capacitor)."""
    c.block = "dac"
    d = lib.ic("dac60508")
    outs = {"U930": ["TH_IW1", "TH_IW2", "TH_IW3", "TH_IW4", "TH_QW1", "TH_QW2", "TH_QW3", "TH_QW4"],
            "U931": ["TH_SGN_I", "IN0_D", "IN1_D", "IN2_D", None, "IN4_D", "IN5_D", "IN6_D"],
            "U932": ["TRIM_IP", "TRIM_IN", "TRIM_QP", "TRIM_QN", "REFIN_D", None, None, None]}
    chain = ["MOSI", "DAC_SDO1", "DAC_SDO2", "MISO_M"]
    for i, (u, o) in enumerate(outs.items()):
        conn = {"VDD": "5V0_A", "VIO": "3V3_D", "GND": "GND", "EP": "GND", "REF": "DAC_REF%d" % i, "CS": "CS_DAC_N",
                "SCLK": "SCLK", "SDI": chain[i], "SDO/ALARM": chain[i + 1]}
        for k in range(8):
            conn["OUT%d" % k] = o[k]
        c.add(u, d, **conn)
        c.two("C%d" % (930 + 3 * i), C("100n"), "5V0_A", "GND")
        c.two("C%d" % (931 + 3 * i), C("100n"), "3V3_D", "GND")
        c.two("C%d" % (932 + 3 * i), C("150n"), "DAC_REF%d" % i, "GND")
    c.tristate_out("U932", "SDO/ALARM", "CS_DAC_N")


# ---------------------------------------------------------------------------------------------------------------
def front_end(c, n, jack_fp, x0, full=False):
    """One single-threshold input's analog end (DESIGN_NOTES.md 8; docs/IO_OPTIONS.md, D+2): the jack; 50 ohm as two
    24.9 ohm that also halve the signal at their middle, the second returning to a node of its own (n_X) with 1 nF to
    ground and a FET to ground; 100 ohm and clamps to both rails; a TLV3801 on +-2.5 V against a threshold from a DAC
    (0 to 5 V, divided to -2.5 V by 10k over 15k: -1.0 to +2.0 V at the pin), buffered, 100 ohm and 100 nF at the pin.
    x0 is the first reference of each kind (J, R, C, Q, D, U); the threshold's buffer is threshold_buffer's."""
    tlv = lib.ic("tlv3801")
    jack, tap, x, inp = n + "_JACK", n + "_TAP", n + "_X", n + "_IN"
    c.add("J%d" % x0, jack_fp, SIG=jack, GND="GND")
    # 0.4 W parts in 0805 (Vishay RCS0805): 5 V held at the jack in the 50 ohm mode puts 0.25 W in each
    # full: the whole voltage to the comparator, the 50 ohm below the tap (REF IN since rev C: a weak sine then has twice the
    # slope at the threshold); 0.5 W, which 5 V held at the jack just reaches
    c.two("R%d" % x0, R("0R" if full else "24R9", "0805"), jack, tap)
    c.two("R%d" % (x0 + 1), R("49R9" if full else "24R9", "0805"), tap, x)
    # The termination's foot. 50 ohm mode: the FET on, X at ground. AC-terminated: the FET off, the 50 ohm ends on
    # 1 nF alone (50 ns): an edge still sees 50 ohm, a level sees no load. The FET's body diode holds X above
    # about -0.6 V. On at power-up (the expander's port is an input then, and pulled up inside it, tca9555.txt L157).
    c.two("C%d" % (x0 + 5), C("1n"), x, "GND")
    c.add("Q%d" % x0, lib.nmos(), G="TERM_" + n, S="GND", D=x)
    c.two("R%d" % (x0 + 2), R("100R"), tap, inp)
    c.add("D%d" % x0, lib.bav99(), A="N2V5", K="2V5", **{"K/A": inp})
    u = "U%d" % x0
    # both pairs of pins swapped, as the window comparators' (comparators(), above): signal on IN-, OUT- to _P
    c.add(u, tlv, **{"IN-": inp, "IN+": n + "_REF", "OUT-": n + "_P", "OUT+": n + "_N", "VCC": "2V5",
                     "VEE": "N2V5", "GND": "GND", "Thermal Pad": "N2V5"})
    # Hysteresis (Jason, 2026-12-15): the TLV3801's own is 2 mV (tlv3801.txt L316). OUT+ falls when the signal on IN-
    # rises past IN+, so OUT+ through 3k3 into IN+ is positive feedback: IN+ steps by VOD x 100 / (100 + 3k3), 350 mV
    # (L372) x 0.029 = 10 mV at the pins (20 mV at the jack in the 50 ohm mode, whose two 24.9 ohm halve the signal),
    # within 0.2 ns (IN+'s 2 pF on 97 ohm). The 100 ohm between the threshold's 100 nF and IN+ is what the step works
    # against: the input's bias current (10 uA at most, L350) puts 1 mV on it. The feedback pulls the threshold 2.9 %
    # of the way to the outputs' 1.2 V (L363: VCC - GND < 2.6 V), a fixed map the software inverts; the LVDS leg carries 0.66 mA at
    # most. 6k8: 5 mV. Not fitted: the internal 2 mV alone. 330 ohm in place of the 100 ohm: 32 mV (3 mV of bias error).
    c.two("R%d" % (x0 + 7), R("100R"), n + "_TH_F", n + "_REF")
    c.two("R%d" % (x0 + 8), R("3k3"), n + "_N", n + "_REF")
    c.swap(u, "IN-", inp)
    c.two("C%d" % x0, C("100n"), "2V5", "GND")
    c.two("C%d" % (x0 + 1), C("100n"), "N2V5", "GND")
    c.two("R%d" % (x0 + 3), R("100R"), n + "_TH", n + "_TH_F")
    c.two("C%d" % (x0 + 2), C("100n"), n + "_TH_F", "GND")
    c.two("R%d" % (x0 + 4), R("10k"), n + "_D", n + "_TDIV")
    c.two("R%d" % (x0 + 5), R("15k"), n + "_TDIV", "N2V5")
    c.two("C%d" % (x0 + 3), C("100n"), n + "_TDIV", "GND")


def threshold_buffer(c, u, caps, a, b=None):
    """An OPA2388 on +-2.5 V as two followers: unit A for input a's threshold, unit B for b's (or tied off: its +
    input at ground, the rails' middle, and its output on its - input)."""
    conn = {"V+": "2V5", "V-": "N2V5", "+IN A": a + "_TDIV", "-IN A": a + "_TH", "OUT A": a + "_TH"}
    if b:
        conn.update({"+IN B": b + "_TDIV", "-IN B": b + "_TH", "OUT B": b + "_TH"})
    else:
        conn.update({"+IN B": "GND", "-IN B": u + "_SPARE", "OUT B": u + "_SPARE"})
    c.add(u, lib.ic("opa2388"), **conn)
    c.two(caps[0], C("100n"), "2V5", "GND")
    c.two(caps[1], C("100n"), "N2V5", "GND")


# The inputs, seven on rev B (D+2, Jason, Prompt 83): IN0 and IN1 on LA17 and LA18 (the answer leg's bank, every site), IN2 and
# IN3 on LA15 and LA16 (the challenge leg's bank, every site: the 1 pps and slow inputs), IN4 to IN6 on LA30 to LA32
# (absent on ZCU102 J4). In jack order along the row: IN0, IN1, IN4, IN5, IN6, IN2, IN3.
INPUTS = (0, 1, 2, 4, 5, 6)               # IN3 gave its pins to the station clock (rev C, docs/REVC_PLAN.md section 0)
IN_PAIRS = [(0, 1), (4, 5)]          # neighbours in the row, joined into one LVDS input by a link


def inputs(c):
    """Six single-threshold inputs (docs/IO_OPTIONS.md, D+2; DESIGN_NOTES.md 8): each a 50 ohm or AC-terminated
    jack into one TLV3801, LVDS to the FPGA; two neighbouring pairs can be joined into one LVDS input."""
    c.block = "inputs"
    for k in INPUTS:
        x0 = 1000 + 10 * k
        front_end(c, "IN%d" % k, lib.sma_vertical(), x0)
    for a, b in IN_PAIRS:
        threshold_buffer(c, "U%d" % (1001 + 10 * a), ("C%d" % (1006 + 10 * a), "C%d" % (1007 + 10 * a)),
                         "IN%d" % a, "IN%d" % b)
    threshold_buffer(c, "U1021", ("C1026", "C1027"), "IN2")
    threshold_buffer(c, "U1061", ("C1066", "C1067"), "IN6")
    # LVDS mode: the two feet joined, both FETs to ground off: 100 ohm across the pair, its middle at AC ground on
    # the two 1 nF. Two FETs back to back (sources joined), so that neither body diode joins the feet while the link
    # is off. Off at power-up: 4.7 k holds the gates under 0.41 V against the expander's pull-up (100 uA at most at
    # 0 V, tca9555.txt L364), below the FETs' 0.65 V least threshold (ao3400a.txt L73).
    for a, b in IN_PAIRS:
        x0 = 1000 + 10 * a
        link = "LINK_IN%d%d" % (a, b)
        c.add("Q%d" % (x0 + 1), lib.nmos(), G=link, S=link + "_S", D="IN%d_X" % a)
        c.add("Q%d" % (x0 + 2), lib.nmos(), G=link, S=link + "_S", D="IN%d_X" % b)
        c.two("R%d" % (x0 + 6), R("4k7"), link, "GND")
        c.must_rest_low(link, "each input on its own 50 ohm until software joins a pair")


def outputs(c):
    """Six single-ended outputs (docs/IO_OPTIONS.md, D+2; DESIGN_NOTES.md 9, rev B's trigger channel): VADJ to 3.3 V
    through an SN74AXC1T45, an LMG1025 on 5 V, 2 ohm into the cable. Low at rest on both sides of the translator;
    held low until software enables them (OUT_INH for OUT0 to OUT3, a line each for OUT4 and OUT5, on IN-). OUT0 to OUT3 on LA06 and LA10 (every site), OUT4 and
    OUT5 on LA33 (absent on ZCU102 J4)."""
    c.block = "outputs"
    # Their own regulator (D+2): an output held high into 50 ohm draws 90 mA, six 0.54 A; until rev B's four shared
    # the analog 5 V (1 A) with the arms, the DACs and the log detectors behind a ferrite. A TPS7A94 as the other 5 V
    # rails have, from the 5.5 V bus. Each driver's edge charge comes from its own 1 uF and 100 nF and the rail's
    # two 10 uF.
    node = "5V5_IN_OUT"
    c.filtered(node, "5V5_SW", drop=0.05)
    c.two("FB1160", FB("600R"), "5V5_SW", node)
    c.two("C1160", C("10u", "0805"), node, "GND")
    c.regulator("U1160", "OUT", "5V0_OUT", 4.98, 0.015, "5V5_SW", dropout=0.29, imax=1000)
    c.add("U1160", lib.ic("tps7a94"), IN=node, OUT="5V0_OUT", SNS="5V0_OUT", EN_UV="EN_5V0_OUT", PG="RAILS_PG",
          FB_PG="FB_5V0_OUT", GND="GND", EP="GND", **{"NR/SS": "NR_5V0_OUT"})
    c.two("R1161", R("100k"), node, "EN_5V0_OUT")
    c.two("R1162", R("33k2"), "NR_5V0_OUT", "GND")
    c.two("C1162", C("4u7", "0603"), "NR_5V0_OUT", "GND")
    c.two("R1163", R("255k"), "5V0_OUT", "FB_5V0_OUT")      # PG at 87 %, as gen/blocks.py a94()
    c.two("R1164", R("12k4"), "FB_5V0_OUT", "GND")
    c.two("C1165", C("10u", "0805"), "5V0_OUT", "GND")
    c.two("C1166", C("10u", "0805"), "5V0_OUT", "GND")
    for k in range(6):
        b = 1100 + 10 * k
        o, t3 = "OUT%d" % k, "OUT%d_3V3" % k
        c.add("U%d" % b, lib.ic("sn74axc1t45"), VCCA="VADJ", VCCB="3V3_D", GND="GND", DIR="VADJ", A=o, B=t3)
        c.two("C%d" % b, C("100n"), "VADJ", "GND")
        c.two("C%d" % (b + 1), C("100n"), "3V3_D", "GND")
        c.two("R%d" % b, R("2k2"), o, "GND")               # as R401: beats the pull-up of an FPGA that is not loaded (10 k until 2026-12-29)
        c.two("R%d" % (b + 1), R("10k"), t3, "GND")
        c.must_rest_low(o, "no output pulse while the FPGA is unconfigured")
        c.must_rest_low(t3, "no output pulse while the translator is unpowered")
        c.add("U%d" % (b + 1), lib.ic("lmg1025"), VDD="5V0_OUT", GND="GND", **{"IN+": t3, "IN-": "OUT_INH" if k < 4 else o + "_INH",
                                                                        "OUTH": o + "_DRV", "OUTL": o + "_DRV",
                                                                        "Thermal Pad": "GND"})
        c.two("C%d" % (b + 2), C("100n"), "5V0_OUT", "GND")
        c.two("C%d" % (b + 3), C("1u", "0603"), "5V0_OUT", "GND")
        c.two("R%d" % (b + 2), R("2R", "0603"), o + "_DRV", o + "_JACK")
        c.add("J%d" % b, lib.sma_vertical(), SIG=o + "_JACK", GND="GND")


# ---------------------------------------------------------------------------------------------------------------
def housekeeping(c):
    """Two TCA6408A expanders and a TCA9555 on the carrier's I2C, behind a hot-swap buffer (both their supplies are the
    module's logic rail, so an unpowered expander must not hang on a live bus), the telemetry ADC, and the LEDs, all of
    which one open-drain switch can turn off."""
    c.block = "hk"
    ex = lib.ic("tca6408a")
    ports = {"U1200": ["ST_V1", "ST_V2", "LOOP_SEL", "PA_EN", "LED_EN", "REF_SEL", "CLK_SEL", "LED_STAT_K"],
             "U1201": ["MAST_TX_EN", "MAST_RX_EN", "FLT_N", "LD_RX", "LD_TX", "SIG_BAR1", "SIG_BAR2", "SIG_BAR3"]}
    # the expanders' bus behind a hot-swap buffer: their sheet asks for VCCP before VCCI (tca6408a.txt L1797), and
    # neither is up before the carrier's auxiliary 3.3 V. The buffer runs from that auxiliary rail (2.5 mA), joins
    # the two sides only while the module's logic rail is up, and its pins are high impedance unpowered (L29)
    c.add("U1205", lib.ic("tca4307"), VCC="3P3VAUX", GND="GND", EN="I2C_EN", SCLIN="FMC_SCL", SDAIN="FMC_SDA",
          SCLOUT="HK_SCL", SDAOUT="HK_SDA", READY="I2C_READY")
    c.two("C1206", C("100n"), "3P3VAUX", "GND")
    c.two("R1206", R("1k"), "3V3_D", "I2C_EN")
    c.two("R1207", R("100k"), "I2C_EN", "GND")
    c.two("R1208", R("10k"), "3P3VAUX", "I2C_READY")       # "Connect a 10-kOhm resistor from this pin to VCC" (L131)
    c.two("R1209", R("4k7"), "3V3_D", "HK_SCL")
    c.two("R1210", R("4k7"), "3V3_D", "HK_SDA")
    for i, (u, p) in enumerate(ports.items()):
        conn = {"VCCI": "3V3_D", "VCCP": "3V3_D", "GND": "GND", "EP": "GND", "SCL": "HK_SCL", "SDA": "HK_SDA",
                "RESET": "EXP_RST_N", "INT": None, "ADDR": "GND" if i == 0 else "3V3_D"}
        for k in range(8):
            conn["P%d" % k] = p[k]
        c.add(u, ex, **conn)
        c.two("C%d" % (1200 + 2 * i), C("100n"), "3V3_D", "GND")
        c.two("C%d" % (1201 + 2 * i), C("1u"), "3V3_D", "GND")
    c.two("R1200", R("10k"), "3V3_D", "EXP_RST_N")
    # The third expander (D+2, Prompt 83): a TCA9555 at 0x22 (the TCA6408As are at 0x20 and 0x21, the only two
    # addresses they have). It takes the serial bus's three select-address lines, which left the FMC to free LA15 and
    # LA16, and the inputs' termination and link switches. Its ports are inputs at power-up, pulled up inside: the
    # select address rests at 7 with the strobe low (nothing selected), every input at 50 ohm, every link off (its
    # 4.7 k). Two ports spare.
    term = {"P03": "TERM_REFIN", "P04": "TERM_IN0", "P05": "TERM_IN1", "P06": "TERM_IN2", "P07": None,
            "P10": "TERM_IN4", "P11": "TERM_IN5", "P12": "TERM_IN6", "P13": "LINK_IN01", "P14": "LINK_IN45",
            "P15": None, "P16": None, "P17": "LOOP_HOLD_M"}
    c.add("U1202", lib.ic("tca9555"), VCC="3V3_D", GND="GND", EP="GND", SCL="HK_SCL", SDA="HK_SDA", INT=None,
          A0="GND", A1="3V3_D", A2="GND", P00="CS_A0", P01="CS_A1", P02="CS_A2", **term)
    c.two("C1204", C("100n"), "3V3_D", "GND")
    c.two("C1205", C("1u"), "3V3_D", "GND")
    for k, n in enumerate(("SIG_BAR1", "SIG_BAR2", "SIG_BAR3")):
        c.two("R%d" % (1201 + k), R("10k"), n, "GND")
    # every fault line of the three eFuses behind the bus (the two antenna feeds, the fan), joined (open drain), read on one port
    c.two("R1204", R("10k"), "3V3_D", "FLT_N")
    # the LEDs: on at power-up (LED_EN pulled up), off from software; about 1 mA each
    c.two("R1205", R("10k"), "3V3_D", "LED_EN")
    c.add("U1210", lib.ic("sn74lvc1g06"), A="LED_EN", Y="LED_K", VCC="3V3_D", GND="GND", NC=None)
    c.two("C1210", C("100n"), "3V3_D", "GND")
    for k, (src, what) in enumerate((("3V3_D", "power"), ("LD_RX", "RX locked"), ("LD_TX", "TX locked"))):
        # the synthesizers' LD pins drive theirs: 3.3 k, 0.4 mA, so that the level still reads as a high on U1201
        c.two("R%d" % (1211 + k), R("3k3" if k else "1k"), src, "LED%d_A" % k)
        c.add("D%d" % (1211 + k), lib.led(), **{"1": "LED_K", "2": "LED%d_A" % k})
    c.two("R1214", R("1k"), "3V3_D", "LED3_A")
    c.add("D1214", lib.led(), **{"1": "LED_STAT_K", "2": "LED3_A"})
    # the signal bar (rev A's REVB U1, Jason: "LEDs to indicate lock status and signal strength with a bar of LEDs or
    # something"): three LEDs on the second expander's spare lines, set by the FPGA from the received level (the
    # log detector on telemetry and the receive attenuator's setting), for pointing a dish without a laptop; their
    # cathodes on the switched line with the others. The carrier loop's state is the status LED's (blink codes).
    for k in range(3):
        c.two("R%d" % (1215 + k), R("1k"), "SIG_BAR%d" % (k + 1), "LED%d_A" % (4 + k))
        c.add("D%d" % (1215 + k), lib.led(), **{"1": "LED_K", "2": "LED%d_A" % (4 + k)})

    # telemetry: ADS7953, 16 channels, 0 to 2.475 V (the 2.5 V rail as its reference), on the serial bus. What they
    # read, by what matters most (Jason, Prompt 53: operation first, then bring-up, then debugging):
    # - in operation (11): the two detectors (received and transmitted level), the VCXO's control (the carrier loop
    #   near a rail), the PA's, the demodulator's and the oscillators' temperatures, the current from the FMC's 12 V
    #   (852 mA of its 1 A) and from the jack, each mast feed's current, the 12 V bus;
    # - at bring-up (5): the PA's 8 V (also says the transmit enable works), 5V0_RX, 5V0_TX, 5V0_A (the threshold
    #   DACs disable their outputs below 5.0 V) and 3V3_CMP (whether the rails that follow VADJ came up);
    # - left to a probe: the two switcher buses (a good regulator output already says its bus is good; until rev B
    #   they had channels 4 and 5), the synthesizers' 3.3 V, the ADC's 1.8 V, +/-2.5 V (2.5 V is the reference).
    chans = [("VCXO_VC", "10k", "10k"), ("RXDET_V", "1k", None), ("TXDET_V", "1k", None), ("12V_BUS", "51k", "10k"),
             ("5V0_A", "20k", "10k"), ("3V3_CMP", "10k", "10k"), ("5V0_RX", "20k", "10k"), ("5V0_TX", "20k", "10k"),
             ("8V0_PA", "30k", "10k"), ("ILM_20", "10k", None), ("ILM_35", "10k", None), ("ILM_MTX", "10k", None),
             ("ILM_MRX", "10k", None), ("NTC_PA", None, None), ("NTC_DEM", None, None), ("NTC_OSC", None, None)]
    conn = {"+VA": "3V3_A", "+VBD": "3V3_A",                                  # one rail for both: the sheet lets VBD be VA at the most, and two regulators of 1 % do not promise that (Astra's A5)
             "AGND": "GND", "BDGND": "GND", "EP": "GND", "REFP": "TEL_REF",
            "REFM": "GND", "CS": "CS_TELEM_N", "SCLK": "SCLK", "SDI": "MOSI", "SDO": "MISO_M", "GPIO0": "FAN_EN",
            "MXO": "TEL_MUX", "AINP": "TEL_MUX", "AINM": "GND"}
    for ch, (src, rtop, rbot) in enumerate(chans):
        node = "TEL%d" % ch
        conn["Ch%d" % ch] = node
        b = 1220 + 2 * ch
        if src.startswith("NTC"):
            c.two("R%d" % b, R("10k"), "TEL_REF", node)
            c.add("TH%d" % (1220 + ch), lib.ntc(), **{"1": node, "2": "GND"})
        else:
            c.two("R%d" % b, R(rtop), src, node)
            if rbot:
                c.two("R%d" % (b + 1), R(rbot), node, "GND")
        c.two("C%d" % (1220 + ch), C("10n"), node, "GND")
    c.add("U1220", lib.ic("ads7953"), **conn)
    c.tristate_out("U1220", "SDO", "CS_TELEM_N")
    c.two("C1240", C("1u"), "3V3_A", "GND")                         # 1 uF at each supply, "required" (ads7953.txt L3773); 100 nF until 2026-12-29
    c.two("C1241", C("1u"), "3V3_A", "GND")
    c.two("C1244", C("1u"), "3V3_A", "GND")                         # where the analog rail comes up beside it
    c.two("R1260", R("10R"), "2V5", "TEL_REF")
    c.two("C1242", C("10u", "0603"), "TEL_REF", "GND")
    c.two("C1245", C("1u"), "TEL_REF", "GND")                       # under the reference's pins, for the charge that each conversion takes: C1242 is across the board (Astra's D7)
    c.two("C1243", C("470p"), "TEL_MUX", "GND")

    # The fan (Jason, Prompt 63: a 60 to 80 mm 12 V fan, on and off under the processor's control, for a box on the
    # roof). The 12 V bus through a TPS259470A as the mast feeds have, limited to 0.5 A (6.49 k; 9.09 k for 0.37 A until 2026-12-16: a quiet fan of that
    # size draws 0.05 to 0.15 A running, twice that starting, and the FMC's eFuse U200 trips at 1.25 A, 0.85 A of it
    # the module's own). Its enable is the telemetry ADC's GPIO0, the one line left: every FMC user pin and both
    # expanders' sixteen lines are taken. GPIO0 is an input at power-up and after a reset (ads7953.txt Table 11), so
    # the pull-up runs the fan until software makes GPIO0 an output and drives it low: a module whose FPGA is not
    # loaded or has hung keeps its fan. A fault joins the other eFuses' on FLT_N. The cable's inductance: a Schottky
    # from OUT to ground and 1 uF at OUT (tps25947.txt L3778, L3914). The tachometer is pulled up for a probe; no
    # line is left to read it.
    ef = lib.ic("tps259470")
    c.regulator("U1400", "OUT", "FAN_12V", 12.0, 0.05, "12V_BUS", kind="switch", dropout=0.05,
                note="the fan's 12 V: on at power-up, off from software (the telemetry ADC's GPIO0); 0.5 A")
    c.add("U1400", ef, IN="12V_BUS", OUT="FAN_12V", GND="GND", OVLO="GND", AUXOFF=None, FLT="FLT_N", DVDT="DVDT_FAN",
          ILM="ILM_FAN", ITIMER="ITIMER_FAN", **{"EN/UVLO": "FAN_EN"})
    c.two("R1400", R("100k"), "3V3_D", "FAN_EN")
    # ILM 6.49 k: 0.43 to 0.60 A (tps25947.txt L451, scaled, with the resistor's 1 %). The sheet allows 549 to 6650 ohm (L354): 6.65 k, here until 2026-12-31, passed that with its 1 % (Astra's D5); the 9.09 k until
    # 2026-12-16 (0.37 A by the formula) was outside it (design review round 1: Grok 4.7 F4, GPT-6.3 Astra P6).
    c.two("R1401", R("6k49"), "ILM_FAN", "GND")
    c.two("C1400", C("10n"), "DVDT_FAN", "GND")
    c.two("C1401", C("2n2"), "ITIMER_FAN", "GND")
    c.two("C1402", C("1u", "0603"), "12V_BUS", "GND")
    c.two("C1403", C("1u", "0603"), "FAN_12V", "GND")
    c.two("D1400", lib.D("B5819W", package="SOD-123", lcsc="C8598"), "FAN_12V", "GND")     # cathode on OUT
    c.add("J1400", lib.fan_header(), GND="GND", PWM=None, **{"12V": "FAN_12V", "TACH": "FAN_TACH"})
    c.two("R1402", R("10k"), "3V3_D", "FAN_TACH")


# ---------------------------------------------------------------------------------------------------------------
def antennas(c):
    """The two antenna jacks at the board's far edge, each with a DC feed for a mast unit: a TPS259470A from the
    jack's supply (never the FMC's 12 V), 0.5 A, switched from software and read on the telemetry; 6.8 nH at the
    line, 100 pF, 1 uH; 10 k from the feed to ground drains the line's static charge while the feed is off."""
    c.block = "ant"
    ef = lib.ic("tps259470")
    for k, b, line in (("TX", 1300, "TX_OUT"), ("RX", 1350, "RX_IN")):
        ant, rf, feed = "%s_ANT" % k, "M%s_RF" % k, "M%s_FEED" % k
        c.add("J%d" % b, lib.sma_end_launch(), SIG=ant, GND="GND")     # end launch: no pin stub (2026-11-26)
        if k == "TX":
            c.two("C%d" % b, C(JACKB), line, ant)
        else:
            c.two("C%d" % b, C(JACKB), ant, line)
        c.two("L%d" % b, L(CHOKE, "0402"), ant, rf)
        c.two("C%d" % (b + 1), C("100p"), rf, "GND")
        if k == "TX":
            c.two("R1306", R("100k"), rf, "GND")                       # the transmit antenna's centre: with L1301 off nothing else drains its charge
        # The transmit feed's 1 uH is not fitted (Jason, Prompt 108, 2026-12-16): through it the transmitter's
        # +20 dBm reached the feeds' copper at about -31 dB, and the two feeds join through their eFuses, a second
        # path into the receiver (DESIGN_NOTES 19.11, sim/bias_tee_leak.py). Fit a 1 uH 1008 to use that feed.
        c.two("L%d" % (b + 1), L("1u", "1008"), rf, feed, dnp=(k == "TX"))
        c.two("C%d" % (b + 2), C("1u", "0603"), feed, "GND")
        # A short plugged on to a live feed: the 1 uH pulls the feed below ground, where the switch's output may stand 0.3 V at the most. The diode at the coil's foot
        # takes that current (TI's sheet asks for it at an inductive output, SLVSFC9C 8.3.1; 2026-12-29, sim/circuit/mast_feed.py)
        c.two("D%d" % (b + 1), lib.D("SS34", lcsc="C8678"), feed, "GND")
        c.two("R%d" % b, R("10k"), feed, "GND")
        u = "U%d" % (b + 1)
        c.regulator(u, "OUT", feed, 12.0, 0.05, "12V_JACK", kind="switch", dropout=0.65,
                    note="the mast feed, from the jack only; 0.5 A")
        c.add(u, ef, IN="JACK_IN", OUT=feed, GND="GND", OVLO="OV_MAST", AUXOFF=None, FLT="FLT_N", DVDT="DVDT_M" + k,
              ILM="ILM_M" + k, ITIMER="ITIMER_M" + k, **{"EN/UVLO": "MAST_%s_EN" % k})
        c.two("R%d" % (b + 1), R("100k"), "MAST_%s_EN" % k, "GND")
        c.two("R%d" % (b + 2), R("6k49"), "ILM_M" + k, "GND")
        c.two("C%d" % (b + 3), C("10n"), "DVDT_M" + k, "GND")
        c.two("C%d" % (b + 4), C("2n2"), "ITIMER_M" + k, "GND")
        c.two("C%d" % (b + 5), C("1u", "0603"), "JACK_IN", "GND")
        c.must_rest_low("MAST_%s_EN" % k, "no DC on the antenna cable until software asks for it")
    # both feeds locked out above 16.7 to 17.9 V, as U350 is (R356, R357)
    c.two("R1390", R("402k"), "JACK_IN", "OV_MAST")
    c.two("R1391", R("30k1"), "OV_MAST", "GND")
    # the gain blocks' own feed: the 5.5 V bus through a bead (their supply range is 5.0 to 6.0 V, above the 5 V
    # LDOs' output)
    for k in ("TX", "RX"):
        c.filtered("5V5_GB_" + k, "5V5_SW", drop=0.05)
    c.two("FB1390", FB("600R"), "5V5_SW", "5V5_GB_TX")
    c.two("C1390", C("10u", "0805"), "5V5_GB_TX", "GND")
    c.two("FB1391", FB("600R"), "5V5_SW", "5V5_GB_RX")
    c.two("C1391", C("10u", "0805"), "5V5_GB_RX", "GND")


import blocks3                                                          # noqa: E402  (rev C: it uses the helpers above)

ALL = [synth, clocks, tx, rx, comparators, adc, dacs, inputs, outputs, housekeeping, antennas] + blocks3.ALL
