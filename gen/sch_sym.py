#!/usr/bin/env python3
"""How each chip's symbol is arranged: which pins on which side, in what order, with what gaps.

A symbol is drawn the way its sheet flows: what comes in on the left, what goes out on the right, supplies on
top, grounds below, and empty places (None) where a pin's line carries parts that need the room (a pull-down
hanging from it, a choke standing on it). Only pin NUMBERS are given here: names and electrical types come from
the part's definition (gen/parts/*.json, transcribed from the data sheet), and gen/sch.py define() stops if a pin
of the part is missing from its arrangement or is there twice.

A part type with no entry is arranged by the kinds of its pins.
"""
import sch

N = None


def gap(n):
    return [N] * n


A = sch.ARR

# SN74AXC8T245: the A port (the FPGA's side) on the left, the B port opposite it pin for pin, the direction and
# enable pins under the A port. Lines 6, 7 and 8 stand apart: each carries a resistor to ground.
A["SN74AXC8T245"] = dict(
    w=25.4,
    left=["3", "4", "5", "6", "7", "8"] + gap(6) + ["9"] + gap(6) + ["10"] + gap(7) + ["2", "11", "22"],
    right=["21", "20", "19", "18", "17", "16"] + gap(6) + ["15"] + gap(6) + ["14"],
    top=["1", "23", "24"], top_x=[-7.62, 5.08, 7.62], bottom=["12", "13"])
# SN74LVC138A: the address and the enables on the left, the eight selects on the right in pairs as they are used
A["SN74LVC138A"] = dict(
    w=20.32,
    left=["1", "2", "3", "6"] + gap(2) + ["4", "5"],
    right=["15", N, N, "14", N, N, "13", N, N, "12"] + gap(6) + ["11", N, N, "10"] + gap(2) + ["9"] + gap(9) + ["7"],
    top=["16"], bottom=["8"])
A["SN74LVC2G04"] = dict(w=15.24, left=["1", N, N, "3"], right=["6", N, N, "4"], top=["5"], bottom=["2"])
A["SN74LVC1G06"] = dict(w=15.24, left=["2"], right=["4", N, "1"], top=["5"], bottom=["3"])
A["SN74LVC1G17-Q1"] = dict(w=15.24, left=["2"], right=["4", N, "1"], top=["5"], bottom=["3"])
# SN74AXC1T45: A on the left, B on the right, each under its own supply; DIR under A
A["SN74AXC1T45"] = dict(w=17.78, left=["3", N, N, "5"], right=["4"], top=["1", "6"], top_x=[-5.08, 5.08], bottom=["2"])

# ---- the RF and baseband parts ---------------------------------------------------------------------------------------
# PE43711: RF1 in on the left, RF2 out on the right, the serial port under the input, the nine extra grounds down
# the right side (one bar joins them), the parallel control pins (grounded in serial mode) along the bottom
A["PE43711"] = dict(
    w=25.4, left=["5", N, N, "17", "18", "16"] + gap(6),
    right=["14", N, N, "6", "7", "8", "9", "10", "11", "12", "13", "15"],
    top=["2", "3"], top_x=[-5.08, 5.08], bottom=["1", "24", "23", "22", "21", "20", "19", "4", "25"])
# ADL5380: RF in at the top left, the LO below it, the I and Q outputs on the right (the lower output of each pair
# is the one that goes to its amplifier's non-inverting input)
A["ADL5380"] = dict(
    w=33.02, left=["22", N, "21"] + gap(8) + ["9", N, "10"] + gap(2) + ["19", "12"],
    right=["4", N, N, N, "3"] + gap(6) + ["15", N, N, N, "16"] + gap(2),
    top=["6", "13", "24"], top_pitch=7.62,
    bottom=["7", "1", "2", "5", "8", "11", "14", "17", "18", "20", "23", "25"])
# THS4541: a fully differential amplifier. IN- above OUT+ and IN+ below OUT-, so that each feedback resistor draws
# as an arc from an output back to the input beside it.
A["THS4541"] = dict(
    shape="amp", w=15.24, hh=7.62, hr=6.35, left=["3", "2"], left_y=[5.08, -5.08], right=["4", "10", "11", "1"], right_y=[5.08, 2.54, -2.54, -5.08],
    top=["5", "12"], top_x=[-2.54, 2.54], bottom=["13", "9"], bottom_x=[-2.54, 2.54], stack={"5": ["6", "7", "8"], "13": ["14", "15", "16", "17"]},
    texts=[(-6.1, 5.08, "-", 1.6), (-6.1, -5.08, "+", 1.6), (6.3, 2.54, "+", 1.2), (6.3, -2.54, "-", 1.2),
           (4.4, 5.4, "PD", 0.8), (4.8, -5.4, "Vocm", 0.8)])
# TLV3801: a comparator with an LVDS output pair
A["TLV3801"] = dict(
    shape="amp", w=15.24, hh=5.08, hr=2.54, left=["4", "5"], left_y=[2.54, -2.54], right=["8", "1"], right_y=[1.27, -1.27],
    top=["6", "7"], top_x=[-5.08, -2.54], bottom=["2", "3", "9"], bottom_x=[-5.08, -2.54, 0.0],
    texts=[(-6.1, 2.54, "-", 1.6), (-6.1, -2.54, "+", 1.6), (6.4, 1.27, "+", 1.0), (6.4, -1.27, "-", 1.0)])
# The gain blocks: a triangle, RF in, RF out (which is also where the supply comes in), ground. The pins the data
# sheet marks "not connected" and its test board grounds are hidden on the ground pin (rev B: grounded, as on the
# maker's board, where the S-parameters were measured); the two it leaves open (the LN+'s 11 and 12) are not drawn.
GB_GND = {"PMA3-83LN+": ["1", "3", "4", "5", "6", "7", "9", "10"], "PMA3-83MP+": ["1", "3", "4", "5", "6", "7", "9", "10", "11"]}
A["PMA3-83LN+"] = dict(shape="amp", w=12.7, hh=6.35, hr=0.0, left=["2"], left_y=[0.0], right=["8"], right_y=[0.0],
                      bottom=["13"], bottom_x=[-1.27], hide="nc", stack={"13": GB_GND["PMA3-83LN+"]})
# the PA: the same, with its bias-current pin (Iadj) reaching down beside its ground
A["PMA3-83MP+"] = dict(shape="amp", w=12.7, hh=6.35, hr=0.0, left=["2"], left_y=[0.0], right=["8"], right_y=[0.0],
                      bottom=["13", "12"], bottom_x=[-3.81, 1.27], hide="nc", stack={"13": GB_GND["PMA3-83MP+"]})
# ADL5375: the I pair, the Q pair and the LO on the left, each pair's lines far enough apart for a shunt to hang
# between them; the RF out on the right; the output disable (DSOP) at the bottom of the left side
A["ADL5375-05"] = dict(
    w=38.1, left=["21"] + gap(5) + ["22"] + gap(5) + ["10"] + gap(5) + ["9"] + gap(5) + ["3", N, "4"],
    right=gap(12) + ["16"], top=["18", "24"], top_x=[-5.08, 5.08],
    bottom=["2", "5", "8", "11", "12", "14", "17", "19", "20", "23", "25", N, N, "1"], hide="nc")
# SKY13370: an SPDT switch: the common port on the left, its two throws on the right, the controls underneath
A["SKY13370-374LF"] = dict(w=17.78, left=["2", N, N, N], right=["6", N, N, "4"], bottom=["1", "3", "5", "7"],
                           bottom_x=[-5.08, -2.54, 2.54, 5.08])
A["HHM1907B1"] = dict(w=12.7, left=[N, "1", N], right=["2", N, "3"], bottom=["4"])
A["AD8317"] = dict(w=17.78, left=["1", N, N, "8"] + gap(5) + ["6", N, N, "3"], right=["5", N, N, "4"], top=["7"], bottom=["2", "9"])
# MAX2871: reference and serial port on the left, the loop filter's pins under them, the RF outputs on the right
# (each line carries a choke standing up to the rail: the rows stand apart), the three filter pins under those
A["MAX2871"] = dict(
    w=40.64,
    left=["29", N, N, "1", "2", "3", N, "30", "25", N, N, "22"] + gap(4) + ["7", "5", N, "20"] + gap(2),
    right=[N, "13"] + gap(7) + ["12"] + gap(3) + ["14", "15"] + gap(4) + ["19", N, "23", N, "24"],
    top=["4", "6", "10", "28", "32", "17", "16", "26"], top_pitch=5.08,
    bottom=["8", "9", "27", "31", "21", "18", "11", "33"], bottom_pitch=3.81)
# The fan header (gen/lib.py fan_header): +12 V on top, the tachometer below it with room for its pull-up, PWM
# (open) under that, ground at the bottom
A["FAN 12V"] = dict(w=12.7, left=["2", N, N, "3", N, "4"], bottom=["1"])
# TPS259470A: an eFuse. The supply through it left to right, its three programming pins underneath.
A["TPS259470A"] = dict(w=40.64, left=["5", N, N, "1"] + gap(5) + ["2"], right=["6", N, N, "4", N, N, N, N, "3"],
                       bottom=["7", "9", "10", "8"], bottom_pitch=10.16)
# AD9251: the two analog inputs, the reference pins, the clock and the serial port on the left; port A's data on
# the right, port B's (not used here: both channels come out interleaved on port A) under them
A["AD9251-80"] = dict(
    w=38.1,
    left=["51", "52"] + gap(5) + ["62", "61"] + gap(5) + ["55", "56", "57", "58"] + gap(4) + ["1", "2", "3"] + gap(3)
    + ["44", "45", "46"] + gap(2) + ["47", "48"],
    right=[str(n) for n in (27, 29, 30, 31, 32, 33, 34, 35, 36, 38, 39, 40, 41, 42, 43, 24)] + gap(3)
    + [str(n) for n in (6, 7, 8, 9, 11, 12, 13, 14, 15, 16, 17, 18, 20, 21, 22, 23)],
    top=["49", "50", "53", "54", "59", "60", "63", "64", N, N, "10", "19", "28", "37"],
    bottom=["65"], hide=["4", "5", "25", "26"])

# OPA2388, a dual op-amp: (IN-, IN+, OUT) for A and B, then (V+, V-)
sch.DUAL["OPA2388"] = [("2", "3", "1"), ("6", "5", "7"), ("8", "4")]

# ---- the clocks ------------------------------------------------------------------------------------------------------
# SN74LVC1G3157, an SPDT analog switch: B1 and B2 on the left far apart (two sources), A on the right, S underneath
A["SN74LVC1G3157"] = dict(w=15.24, left=["3"] + gap(11) + ["1"], right=gap(6) + ["4"], top=["5"], bottom=["6", "2"],
                          bottom_x=[-2.54, 2.54])
# TS5A3159A, an SPDT analog switch: NO above NC on the left, COM on the right, IN and V+ on top
A["TS5A3159A"] = dict(w=15.24, left=["1", N, "3"], right=[N, "4"], top=["5", "6"], top_x=[-2.54, 2.54], bottom=["2"])
A["DAC8551"] = dict(w=20.32, left=["5", "6", "7", N, N, N, "2"], right=["4", N, "3"], top=["1"], bottom=["8"])
A["CDCLVD1204"] = dict(w=25.4, left=["6", "7"] + gap(10) + ["3", "4"] + gap(2) + ["8"],
                       right=["9", "10", N, "11", "12", N, "13", "14", N, "15", "16"], top=["5"],
                       bottom=["2", "1", "17"], bottom_x=[-7.62, 2.54, 5.08])

# ---- the fast ADC, the DACs ------------------------------------------------------------------------------------------
# AD9251: each input pair's two lines far apart (a shunt hangs from the upper one), the reference pins apart for the
# parts laid on their lines, the clock, the serial port; port A's data on the right (both channels interleaved on
# it), port B (unused) under it
A["AD9251-80"] = dict(
    w=38.1,
    left=["51"] + gap(6) + ["52"] + gap(7) + ["62"] + gap(6) + ["61"] + gap(4) + ["55", N, N, "56", N, N, "57", N, N, "58"]
    + gap(3) + ["1", N, N, N, "2", N, "3"] + gap(2) + ["44", "45", "46", N, "47", "48"],
    right=[str(n) for n in (24, 27, 29, 30, 31, 32, 33, 34, 35, 36, 38, 39, 40, 41, 42, 43)] + gap(3)
    + [str(n) for n in (23, 6, 7, 8, 9, 11, 12, 13, 14, 15, 16, 17, 18, 20, 21, 22)],
    top=["49", "50", "53", "54", "59", "60", "63", "64", N, N, "10", "19", "28", "37"],
    bottom=["65"], hide=["4", "5", "25", "26"])
# DAC60508: the serial port on the left, the reference under it, the eight outputs on the right, SDO at the bottom
A["DAC60508Z"] = dict(w=22.86, left=["12", "13", "14", N, "1"], right=["2", "3", "4", "5", "8", "9", "10", "11", N, N, "15"],
                      top=["7", "16"], top_x=[-7.62, 7.62], bottom=["6", "17"])

# ---- housekeeping --------------------------------------------------------------------------------------------------
# TCA4307, a hot-swap I2C buffer: the carrier's side on the left, the module's on the right
A["TCA4307"] = dict(w=20.32, left=["3", N, N, "6", N, N, N, "1"], right=["2", N, N, "7", N, N, N, "5"], top=["8"],
                    bottom=["4"])
# TCA6408A, an 8-bit I2C expander: the bus and the strap on the left, the eight lines on the right three rows apart
A["TCA6408A"] = dict(w=20.32, left=["13", "12", N, N, "1", N, N, "16", N, N, "11"],
                     right=["2", N, N, "3", N, N, "4", N, N, "5", N, N, "7", N, N, "8", N, N, "9", N, N, "10"],
                     top=["14", "15"], top_x=[-2.54, 2.54], bottom=["6", "17"])
# TCA9555, a 16-bit I2C expander (D+2): the bus, the address straps and the interrupt on the left; the sixteen
# lines on the right, port 0 above port 1
A["TCA9555"] = dict(w=20.32, left=["19", "20", N, N, "18", N, "23", N, "24", N, N, "22"],
                    right=[str(n) for n in range(1, 9)] + [N] + [str(n) for n in range(10, 18)],
                    top=["21"], bottom=["9", "25"], bottom_x=[-2.54, 2.54])
# SN65LVDT2, an LVDS receiver with its own termination (D+2, REF IN): the pair on the left, the output on the right
A["SN65LVDT2"] = dict(w=15.24, left=["3", N, "4"], right=[N, "5"], top=["1"], bottom=["2"])
# ADS7953, a 16-channel 12-bit ADC: the channels on the left five rows apart (each with its divider and filter
# hanging from its line), the multiplexer's output and input, the references and the serial port on the right
A["ADS7953"] = dict(
    w=25.4,
    left=sum([[str(20 - k)] + gap(4) for k in range(16)], [])[:-4],
    right=["2", N, N, "3", N, N, "4"] + gap(4) + ["31", N, N, "30"] + gap(4) + ["23", "24", "25", "26"] + gap(3) + ["29"],
    top=["21", "32", "28"], top_x=[-5.08, -2.54, 5.08], bottom=["1", "22", "27", "33"])

# ---- the power sheet ---------------------------------------------------------------------------------------------------
A["TPS62933F"] = dict(w=17.78, left=["3"], right=["6", N, N, "5", N, N, N, "8"], top=["2"],
                      bottom=["4", "1", "7"], bottom_x=[-7.62, 0.0, 7.62])
A["TPS7A4700"] = dict(w=20.32, left=["15", "16"] + gap(4) + ["13"] + gap(5) + ["14"],
                      right=["1", "20", "3", N, "5", "11", N, "4", "6", "8", "9", "10", "12"],
                      bottom=["7", "21"], bottom_x=[-2.54, 2.54], hide="nc")
A["TPS7A9401"] = dict(w=17.78, left=["1", "2", N, "3", N, N, "4"], right=["9", "10", "8", N, "5"],
                      bottom=["7", "6", "11"], bottom_x=[-5.08, 2.54, 5.08])
A["TPS7A2033"] = dict(w=15.24, left=["1", N, "3"], right=["5", N, "4"], bottom=["2"])
A["TPS7A2018"] = A["TPS7A2033"]
A["LM27761"] = dict(w=17.78, left=["1", N, "6", N, N, "8", N, N, "7"], right=["4", N, N, "5", N, N, "3"],
                    bottom=["2", "9"], bottom_x=[-2.54, 2.54])
A["M24C02-W"] = dict(w=17.78, left=["6", "5", N, N, "1", N, N, "2", N, N, "3", N, N, "7"], top=["8"], bottom=["4"])

# the three oscillators: one row more, so that the value under the body clears the left pin's number
for _v in ("25 MHz TCXO, TC32H4", "25 MHz VCXO, SX3V", "80 MHz 1.8 V"):
    A[_v] = dict(w=15.24, left=["1", N], right=["3", N], top=["4"], bottom=["2"])

# ---- rev C (gen/blocks3.py) ---------------------------------------------------------------------------------------------
A["SN74LVC1G34"] = dict(w=15.24, left=["2"], right=["4", N, "1"], top=["5"], bottom=["3"])
A["SN74LVC1G08"] = dict(w=15.24, left=["1", N, "2"], right=[N, "4"], top=["5"], bottom=["3"])
A["SN74LVC1G125"] = dict(w=15.24, left=["2", N, "1"], right=["4"], top=["5"], bottom=["3"])
A["SN74LVC1G66"] = dict(w=15.24, left=["1", N, "4"], right=["2"], top=["5"], bottom=["3"])
A["SN74LVC2G157"] = dict(w=17.78, left=["1", N, "2", N, "6", N, "7"], right=["5", N, "3"], top=["8"], bottom=["4"])
A["LMK1D1204"] = dict(w=25.4, left=["6", N, "7"] + gap(6) + ["3", N, "4", N, "8"] + gap(6) + ["2"],
                      right=["9"] + gap(4) + ["10"] + gap(4) + ["11"] + gap(4) + ["12"] + gap(3) + ["13", N, "14", N, "15", "16"], top=["5"],
                      bottom=["1", "17"], bottom_x=[-2.54, 2.54])
A["LMK00105"] = dict(w=30.48, left=["21"] + gap(1) + ["20"] + gap(2) + ["24", N, "22", N, "9", "10"], right=["3"] + gap(4) + ["5"] + gap(4) + ["13", N, "15", "17"],
                     top=["2", "6", "14", "18", "8", "23"], bottom=["1", "4", "7", "11", "12", "16", "19", "25"])
A["MC100EP52"] = dict(w=17.78, left=["1", N, "2"] + gap(2) + ["3", N, "4"], right=["7"] + gap(4) + ["6"], top=["8"], bottom=["5"])
A["NB7L1008"] = dict(w=25.4, left=["3"] + gap(4) + ["6"] + gap(4) + ["4", N, "5"], right=["31"] + gap(5) + ["30"] + gap(1) + [str(n) for n in (29, 28, 27, 26, 22, 21, 20, 19, 15, 14, 13, 12, 11, 10)],
                      top=["1", "8", "9", "16", "18", "23", "25", "32"], bottom=["2", "7", "17", "24", "33"])
A["Si549"] = dict(w=20.32, left=["8", N, "7", N, "2"], right=["4", N, "5", N, "1"], top=["6"], bottom=["3"])
A["PCA9306"] = dict(w=20.32, left=["3"] + gap(4) + ["4"] + gap(4) + ["2"], right=["6"] + gap(4) + ["5"] + gap(4) + ["7", "8"], bottom=["1"])
A["HMC8038"] = dict(w=22.86, left=["3"] + gap(3) + ["2", N, "5"], right=["9"] + gap(8) + ["12"], top=["1"],
                    bottom=["10", "11", "17"], bottom_x=[-5.08, 0.0, 5.08], hide="nc", stack={"10": ["4", "6", "7", "8", "13", "14", "15", "16"]})
# ADS1115: the pin nobody uses at the bottom, or its name runs into VDD's
A["ADS1115"] = dict(w=20.32, left=["1", "4", "5", "6", "7", "10"], right=["9", N, "2"], top=["8"], bottom=["3"])
A["TMP1075"] = dict(w=17.78, left=["1", "2"], right=["3", N, "7", "6", "5"], top=["8"], bottom=["4"])
