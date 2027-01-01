#!/usr/bin/env python3
"""The station clock (rev C), signal left to right: the Si549 and its bus, the buffer that makes four copies of it, and one
row for each flip-flop with what it makes: 125 MHz, CLK OUT, 1 PPS OUT. The flip-flops' clock is the pair that runs down
the sheet; its termination is at the pair's end. On the right the two supplies, and how the whole is started."""
from sch import *      # noqa: F401,F403
import sch
from sch_cells import run

PAPER = (749.3, 586.74)
TITLE = "the station clock"
G = 2.54

XN, XP = 134 * G, 136 * G               # the flip-flops' clock on the sheet: its two wires, side by side
XV = 131 * G                            # the reference of the flip-flops' data, beside it
XFF = 144 * G                           # the flip-flops' left pins
XLM = 185 * G                           # their buffers' left pins


# ---- the cells ---------------------------------------------------------------------------------------------------------------
def regulator(n, x, y, bead):
    """A TPS7A94 with its input pin at (x, y): the bead from the switcher's rail, the noise filter, the power-good divider, the
    output's capacitors. The enable and power-good pins are left to the caller. Returns the handle."""
    u = chip("U%s0" % n, x, y, pin="1", ref_at=(x + 2 * G, y - 3.2), val_at=(x + 22.2, y + 26.0))
    i1, i2 = xy(u, "1"), xy(u, "2")
    W(i1, (x - 4 * G, y))
    W(i2, (x - G, i2[1]), (x - G, y))
    J(x - G, y)
    e = ser(bead, x - 4 * G, y, dx=-1, lead=4 * G)
    W(e, (e[0] - G, y), (e[0] - G, y - G))
    flag(far_net(bead, netof(u.ref, "1")), e[0] - G, y - G)
    down("C%s0" % n, x - 6 * G, y, text="left")
    tag(x - 4 * G, y, netof(u.ref, "1"), size=0.7)
    o1, o2, sn, fb = xy(u, "9"), xy(u, "10"), xy(u, "8"), xy(u, "FB_PG")
    xb, xf = o1[0] + G, o1[0] + 4 * G
    W(o2, (xb, o2[1]))
    W(sn, (xb, sn[1]), (xb, o2[1]), (xb, o1[1]))
    J(xb, o2[1])
    W(o1, (xf + 10 * G, o1[1]))
    J(xb, o1[1])
    t, b = V("R%s3" % n, xf, (o1[1] + fb[1]) / 2.0)
    W(t, (xf, o1[1]))
    J(xf, o1[1])
    W(b, (xf, fb[1]))
    W(fb, (xf, fb[1]))
    down("R%s4" % n, xf, fb[1])
    tag(fb[0] + G, fb[1], netof(u.ref, "FB_PG"), up=False, size=0.7)
    down("C%s5" % n, xf + 4 * G, o1[1])
    down("C%s6" % n, xf + 8 * G, o1[1])
    W((xf + 10 * G, o1[1]), (xf + 10 * G, o1[1] - G))
    flag(netof(u.ref, "9"), xf + 10 * G, o1[1] - G)
    nr = xy(u, "NR/SS")
    yn = nr[1] + 3 * G
    W(nr, (nr[0], yn), (nr[0] + 5 * G, yn))
    J(nr[0], yn)
    down("C%s2" % n, nr[0], yn, drop=0.0)
    down("R%s2" % n, nr[0] + 5 * G, yn, drop=0.0)
    tag(nr[0] + G, yn, netof(u.ref, "NR/SS"), size=0.7)
    return u


def gate(ref, x, y, cap_side=-1):
    """A 74LVC1G34 with its output pin at (x, y)."""
    xc = x - 4 * G
    u = chip(ref, x, y, pin="Y", ref_at=(xc + 1.0, y - 3.3), val_at=(xc + 1.0, y + 8.2))
    decouple(u, ["VCC"], ["C" + ref[1:]], side=cap_side)
    return u


def enable(ref, x, y, line):
    """An expander's line through its gate, output pin at (x, y): the line's name, the resistor that holds it low, the gate."""
    u = gate(ref, x, y)
    a = xy(u, "A")
    W(a, (a[0] - 7 * G, a[1]))
    down("R" + ref[1:], a[0] - 3 * G, a[1], text="left")
    port(a[0] - 7 * G, a[1], line, face="left", shape="input", size=1.0)
    finish(u, skip=("Y",))
    return u


def flipflop(b, y):
    """An MC100EP52 at the clock pair, its D+ pin's row at y, with its LVPECL loads on the two lines to its buffer's inputs."""
    u = chip("U%d" % b, XFF, y, pin="D+")
    decouple(u, ["VCC"], ["C%d" % b], side=+1)
    for pin, x in (("CLK+", XP), ("CLK-", XN)):
        p = xy(u, pin)
        W((x, p[1]), p)
        J(x, p[1])
    return u


def loads(u, b, lm):
    """The pair from the flip-flop to its buffer: 150 ohm a leg to ground, 100 ohm across, and in."""
    q, n, i, k = xy(u, "Q+"), xy(u, "Q-"), xy(lm, "CLKin"), xy(lm, "CLKin*")
    x = q[0]
    W(q, (x + 21.5 * G, q[1]), (x + 21.5 * G, k[1]), k)          # the two change places: Q- carries the data (gen/blocks3.py)
    W(n, (x + 23 * G, n[1]), (x + 23 * G, i[1]), i)
    down("R%d" % (b + 1), x + 10 * G, n[1])                 # the lower leg's (Q-)
    down("R%d" % b, x + 14 * G, q[1], drop=n[1] - q[1] + G)  # the upper leg's, over the lower line
    t, e = V("R%d" % (b + 2), x + 17.5 * G, (q[1] + n[1]) / 2.0)
    W(t, (x + 17.5 * G, q[1]))
    W(e, (x + 17.5 * G, n[1]))
    J(x + 17.5 * G, q[1])
    J(x + 17.5 * G, n[1])
    tag(x + G, q[1], netof(u.ref, "Q+"), size=0.8)
    tag(x + G, n[1], netof(u.ref, "Q-"), size=0.8)


def to_logic(ref, y, caps, en, line):
    """An LMK00105 with its input pair's upper pin at y, and the gate that enables it below its inputs."""
    u = chip(ref, XLM, y, pin="CLKin")
    decouple(u, ["2", "6", "14", "18", "8", "23"], caps, side=-1, first=5 * G)
    oe = xy(u, "OE")
    g = enable(en, XLM - 7 * G, y + 19 * G, line)
    W(xy(g, "Y"), (XLM - 4 * G, y + 19 * G), (XLM - 4 * G, oe[1]), oe)
    tag(XLM - 7 * G, y + 19 * G, netof(ref, "OE"), size=0.7)
    return u


def data_line(n, b, y, src):
    """The FPGA's pattern to the flip-flop's D- : 33 ohm, a gate that may stand without a supply, the level network."""
    yg = y + 10 * G
    g = gate("U%d" % (b + 1), 111 * G, yg)
    run(g, "A", "s:R%d" % (b + 3), lead=G)
    p = xy(g, "Y")
    e = ser("R%d" % (b + 4), p[0] + 6 * G, yg)
    W(p, (p[0] + 6 * G, yg))
    tag(p[0] + G, yg, netof("U%d" % (b + 1), "Y"), size=0.8)
    xn = 124 * G
    W(e, (xn, yg))
    up("R%d" % (b + 5), xn, yg, text="left")
    down("R%d" % (b + 6), xn, yg, text="left")
    yd = y + 2 * G
    W((xn, yg), (xn + 4 * G, yg), (xn + 4 * G, yd), (XFF, yd))
    J(xn, yg)
    tag(xn + 4 * G, yd, n + "_D", right=False, size=0.8)
    finish(g)
    return g, (xn, yg)


# ---- the sheet -----------------------------------------------------------------------------------------------------------------
def draw(c):
    title(25.4, 27.94, "The station clock: one 250 MHz oscillator, steered by the FPGA, and all that is made from it",
          sub="Two stations compare their clocks over the radio link. This is the clock that is compared: the carrier, the FPGA's time stamps and the "
              "two jacks all come from it.")
    x0, top = 9 * G, 19 * G
    y_div, y_clk, y_pps, y_end = 80 * G, 121 * G, 161 * G, 201 * G
    section(x0, top, 64 * G, 60 * G, "THE OSCILLATOR", "FPGA's bus -> level shifter -> Si549")
    section(74 * G, top, 126 * G, 60 * G, "FOUR COPIES OF ONE CLOCK", "Si549 or VCXO -> LVDS buffer -> FPGA, flip-flops, calibration tone")
    section(201 * G, top, 85 * G, 60 * G, "ITS OWN SUPPLIES", "3.8 V switcher -> bead -> regulator")
    section(x0, y_div, 277 * G, 40 * G, "DIVIDE BY TWO", "250 MHz -> flip-flop -> 125 MHz -> three outputs")
    section(x0, y_clk, 277 * G, 39 * G, "CLK OUT", "FPGA's pattern -> three resistors -> flip-flop at 250 MHz -> buffer -> jack")
    section(x0, y_pps, 277 * G, 39 * G, "1 PPS OUT", "the same way, and three outputs joined")
    section(x0, y_end, 64 * G, 24 * G, "HOW IT IS STARTED")
    section(74 * G, y_end, 84 * G, 24 * G, "THE CLOCK LINE'S END", "50 ohm a wire")
    section(159 * G, y_end, 83 * G, 24 * G, "HOW GOOD IT IS")
    oscillator(37 * G)
    buffer(37 * G)
    supplies(201 * G, top)
    divide(y_div + 13 * G)
    clk_out(y_clk + 11 * G)
    pps_out(y_pps + 11 * G)
    line_end(y_end)
    say_buffer(top)
    say_rows(y_div, y_clk, y_pps, y_end)


def say_buffer(top):
    x1, x2, y = 139 * G, 170 * G, top + 8 * G
    note(x1, y, "U1520, an LMK1D1204: one clock in, four copies out, LVDS, equal to 20 ps. It adds 0.05 ps of jitter.\n"
         "- ST_SEL picks the input. Low, as at rest: the Si549.\n- Output 0: the FPGA. Output 1: the three flip-flops. Output 2: the calibration tone. "
         "Output 3 is not used and has its 100 ohm.", cols=38)
    why(x1, y + 17 * G, "WHY A BUFFER, NOT ONE WIRE TO ALL\nAt every branch of a wire a part of the wave turns back and spoils the edges. Here each output has one line with one end. "
        "The three flip-flops sit along theirs, one after the other (one side branch of 4 mm is too short to matter).", cols=38)
    why(x1, y + 30 * G, "WHY THE TRANSCEIVERS' CLOCK PINS\nOutput 0 goes to GBTCLK0 on the connector. All 68 general pins are taken; this pair was free, and it is made for a clean clock.", cols=38)
    why(x2, y, "WHY 100 nF IN THE WAY\nLVDS stands at 1.2 V. The receivers want other levels. A capacitor lets the edges through and leaves the level to the receiver.", cols=36)
    why(x2, y + 12 * G, "WHY A VCXO AS SECOND INPUT\nA card built without the Si549 still gives the FPGA a second clock: 25 MHz, the one that follows the received carrier (clocks sheet).", cols=36)
    why(x2, y + 24 * G, "WHY TWO WIRES CHANGE PLACES\nThe oscillator's pins stand mirrored to the buffer's. To cross them on the board takes four vias. Changed names take none, and "
        "turn all four copies alike.", cols=36)
    why(x2, y + 36 * G, "WHY A TONE FROM HERE\n5.25 and 5.75 GHz are 21 and 23 times 250 MHz. Sharp edges hold both: a known signal to measure the receiver's own delay with (radio sheet).", cols=36)
    u = sch.PLACED["U1520"][0]
    a = xy(u, "IN0_P")
    sig(77 * G, a[1] - 10 * G, "250 MHz, LVDS: each wire 1.2 V +- 0.17 V", at=(83 * G, a[1]), cols=16)
    b = xy(u, "OUT1_N")
    sig(121 * G, b[1] + 13 * G, "Each wire +-0.17 V about 2.48 V", at=(XN, b[1] + 15 * G), cols=12)


def say_rows(yd, yc, yp, ye):
    x1, x2, x3 = 11 * G, 43 * G, 87 * G                      # left of the clock pair
    z1, z2 = 219 * G, 252 * G                                # right of the outputs
    # ---- divide by two
    y = yd + 8 * G
    note(x1, y, "U1530, an MC100EP52, a D flip-flop in the fast LVPECL family. At every rising edge of its clock it takes over what is at D. Here D is its own output "
         "upside down: it turns over once a period, and 250 MHz becomes 125.", cols=72)
    why(x1, y + 13 * G, "WHY 125 MHz AND NOT 250\nThe synthesizers take 210 MHz at most as their reference. They divide the 125 by five and compare at 25 MHz, as with the "
        "card's own two oscillators.", cols=72)
    why(x1 + 62 * G, y, "WHY IT MAY START ON EITHER EDGE\nA divider wakes in one of two states: its output may be early or late by one period of 250 MHz, 4 ns. At 5.25 and 5.75 GHz "
        "that is exactly 21 and 23 turns of the carrier, so the carrier's phase is the same after every start. At 5.8 GHz it would be 23.2 turns, and each start could be off "
        "by a fifth of a turn: 34 ps.", cols=60)
    why(x1 + 62 * G, y + 16 * G, "WHY 150 ohm TO GROUND, 100 ohm ACROSS\nAn LVPECL output can only pull up: 150 ohm carries its current down. 100 ohm ends the pair at the buffer.", cols=60)
    note(z1, y - 5 * G, "U1535, an LMK00105: a pair in, 3.3 V logic out, 50 ohm. Three copies for three selectors on the radio sheet: the transmit synthesizer's, REF OUT's, "
         "the receive synthesizer's.", cols=40)
    why(z2, y - 5 * G, "WHY IT CAN BE STOPPED\nA clock that leaks into a synthesizer's reference is made 210 to 232 times as strong there, 47 dB. What nobody uses is stopped here, "
        "at its source.", cols=40)
    why(z1, y + 12 * G, "WHY 10 kohm AT THE OUTPUTS\nWith the supply off they would float. The selectors behind them are always on and want a level.", cols=40)
    why(z2, y + 12 * G, "WHY A GATE FOR EVERY ENABLE\nThe buffer calls 0.4 V low, the expander that drives the line does not promise so little. The gate does, and may be driven "
        "while this supply is off.", cols=40)
    # ---- CLK OUT
    y = yc + 8 * G
    note(x1, y, "A clean clock for other instruments: 10 MHz, 125 MHz or any pattern the FPGA sends on its line OUT4. The FPGA says what comes out, "
         "the 250 MHz says when.", cols=40)
    why(x1, y + 11 * G, "WHY A FLIP-FLOP AFTER THE FPGA\nAn edge that leaves an FPGA trembles by some 5 to 10 ps (estimated) and drifts with heat and load. The flip-flop only looks which level is "
        "there and sends it on at its own clock's edge. 0.2 ps are left at the jack (computed).", cols=40)
    why(x2, y, "WHY A GATE FIRST (U1541)\nThe FPGA may send while the station clock has no supply. This gate's input may be driven then, the flip-flop's may not.", cols=40)
    why(x2, y + 13 * G, "WHY THREE RESISTORS (R1544 to R1546)\nThe flip-flop wants the higher of its two data pins at 2.0 V or more. The three bring 0 and 3.3 V to 1.83 and "
        "2.57 V, on either side of the 2.20 V at the other pin.", cols=40)
    note(z1, y - 5 * G, "U1545: the same buffer, one output of 50 ohm. 3.3 V into an open input, 1.6 V into 50 ohm, up to 125 MHz.", cols=40)
    why(z1, y + 12 * G, "WHY THE DATA GO TO D-\nIt is the upside-down input. The two outputs change names as well, so all comes out the right way up. On the board the pins then "
        "face the buffer's, and no pair has to cross.", cols=40)
    warn(z2, y - 5 * G, "TWO EDGES MAY NOT MEET\nIf the FPGA's edge falls on the clock's, the flip-flop takes the old level or the new one, by chance: 4 ns of doubt. The pattern has "
         "to change well between two edges of the 250 MHz.", cols=40)
    warn(z2, y + 12 * G, "OUT4 IS SHARED\nThe same line drives the 5 V jack OUT4. Leave that jack off meanwhile: at 125 MHz its driver would make 0.8 W of heat.", cols=40)
    d = xy(sch.PLACED["U1540"][0], "D-")
    sig(116 * G, d[1] - 10 * G, "2.20 V, for both flip-flops", at=(126 * G, d[1] - 2 * G), cols=15)
    # ---- 1 PPS OUT
    y = yp + 8 * G
    note(x1, y, "One pulse a second, whose edge says where the second begins. The FPGA sends it on its line OUT5; the rest is as above.", cols=40)
    note(x1, y + 12 * G, "THE FIRST PULSE COMES LATE\nThe buffer lets its own input clock take over the enable, so that no pulse is ever cut short. With one pulse a second the "
         "first one comes 2 to 3 seconds later.", cols=40)
    note(x2, y, "A SWITCH AT EACH JACK\nEither can bring its jack back to input IN4 (radio sheet). The FPGA then stamps what really left the card.", cols=40)
    warn(x2, y + 12 * G, "NOT ON EVERY CONNECTOR\nThe ZCU102's second connector, J4, has no wires for OUT4 and OUT5: a card there has no CLK OUT and no 1 PPS OUT.", cols=40)
    why(z1, y - 5 * G, "WHY THREE OUTPUTS JOINED\nOne output of 50 ohm puts 1.6 V into a 50 ohm input, too little for many. Three side by side are 20 ohm with their resistors: 2.4 V.", cols=40)
    why(z2, y - 5 * G, "WHY 10 ohm IN EACH\nThe three do not switch at quite the same moment. The resistors limit what one then drives into the others.", cols=40)
    # ---- the bottom row
    y = ye + 5 * G
    note(x1, y, "1. ST_EN high: both supplies come up, PG_ST says so.\n2. Find the Si549 on its bus: the maker prints no address.\n3. Set 250 MHz. The stocked part wakes at "
         "125 MHz, and forgets the setting when its supply goes. It takes 40 ms.\n4. Only now use GBTCLK0 in the FPGA.\n5. DIV125_OE, CLK_OE, PPS_OE as they are wanted.", cols=72)
    note(x1, y + 11 * G, "At rest all of this is off, and the card is a plain fast radio.", cols=72)
    why(76 * G, y, "WHY HERE AND NOWHERE ELSE\nWhat reaches the open end of a line comes back. 50 ohm, the line's own, takes it in: once, after the last of the three.", cols=30)
    why(101 * G, y, "WHY 2.48 V\nThe flip-flops want the higher wire of a pair at 2.0 V or more; LVDS has 1.2 V. Behind its 100 nF the pair may stand where we like.", cols=30)
    note(161 * G, y, "JITTER, modelled from typical figures, no limits\n- the 250 MHz at the FPGA: 0.11 ps rms (12 kHz to 20 MHz)\n- CLK OUT: 0.17 ps, 0.6 in our worst case\n"
         "- a time stamp in the FPGA: 5 ps (measured on a bare ZCU102)\nThe clock is not what limits a time stamp.", cols=40)
    why(195 * G, y, "WHY ONE OSCILLATOR FOR ALL\nOscillators wander against each other. Carrier, time stamps and jacks from one source wander together: what the link "
        "measures at the antenna then holds at the jack.", cols=40)


def oscillator(y):
    u = chip("U1501", 36 * G, y, pin="SCL2")
    # the FPGA's side
    a = xy(u, "SCL1")
    run(u, "SCL1", "s:R1510", lead=G)
    run(u, "SDA1", "_ _ _ _", shape="bidirectional", lead=2 * G)
    run(u, "VREF1", "d:C1508", end="flag")
    # the module's side: two pull-ups on one bar
    s, d = xy(u, "SCL2"), xy(u, "SDA2")
    yb = y - 5 * G
    for p, x, r in ((s, 42 * G, "R1511"), (d, 46 * G, "R1512")):
        J(x, p[1])
        t, b = V(r, x, y - G - 3.81)
        W((x, p[1]), b)
        W(t, (x, yb))
    W((42 * G, yb), (46 * G, yb))
    W((42 * G, yb), (42 * G, yb - G))
    flag("3V3_ST", 42 * G, yb - G)
    tag(s[0] + G, y, "ST_SCL_B", size=0.7)
    tag(d[0] + G, d[1], "ST_SDA_B", size=0.7)
    e1 = ser("R1513", 49 * G, y)
    e2 = ser("R1514", 49 * G, d[1])
    W(s, (49 * G, y))
    W(d, (49 * G, d[1]))
    osc = chip("Y1510", 60 * G, y, pin="SCL")
    W(e1, xy(osc, "SCL"))
    q = xy(osc, "SDA")
    W(e2, (55 * G, d[1]), (55 * G, q[1]), q)
    tag(e1[0] + G, y, "SI_SCL", size=0.7)
    tag(e2[0], d[1], "SI_SDA", up=False, size=0.7)
    v, en = xy(u, "VREF2"), xy(u, "EN")
    W(en, (en[0] + G, en[1]), (en[0] + G, v[1]))
    run(u, "VREF2", "_ d:C1507 _ s:R1507", end="flag", name=False, lead=G)
    J(v[0] + G, v[1])
    tag(v[0] + G, v[1], "ST_BUS_EN", size=0.7)
    finish(u)
    # the oscillator's supply behind its own bead; its enable pin on the same node
    vd, oe = xy(osc, "VDD"), xy(osc, "2")
    ys = y - 9 * G
    W(vd, (vd[0], ys))
    e = ser("FB1510", vd[0] - 7 * G, ys, dx=-1, lead=2 * G)
    W((vd[0] - 7 * G, ys), (vd[0] + 3 * G, ys))
    J(vd[0], ys)
    W(e, (e[0] - G, ys), (e[0] - G, ys - G))
    flag("3V3_ST", e[0] - G, ys - G)
    down("C1511", vd[0] + 3 * G, ys)
    down("C1510", vd[0] - 4 * G, ys)
    tag(vd[0] - 3 * G, ys, "3V3_SI", size=0.8)
    xo = oe[0] - 2 * G
    W(oe, (xo, oe[1]), (xo, ys))
    J(xo, ys)
    finish(osc, skip=("CLK+", "CLK-"))
    note(11 * G, y + 15 * G, "Y1510, an Si549: a crystal and a synthesizer in one case, 250 MHz, LVDS. This is the station's time.\n"
         "- The FPGA steers it over two wires (I2C), by a part in 10^10 a step, +-950 parts in a million at most.\n"
         "- OE is high and pad 1 open: that holds both kinds of this part on, for one has its enable on pad 1 and the other on pad 2.", cols=40)
    why(11 * G, y + 31 * G, "WHY 100 ohm (R1510)\nIt damps the ringing at the far end of a wire some 180 mm long. The FPGA must send slow edges: at the connector this pin is beside the fast ADC's clock.", cols=40)
    note(42 * G, y + 15 * G, "U1501, a PCA9306, joins the FPGA's bus (VADJ, 1.8 to 2.5 V) to the oscillator's (3.3 V). With 3V3_ST off it is open.", cols=40)
    why(42 * G, y + 25 * G, "WHY TWO FPGA PINS JUST FOR THIS\nThe card's other bus, for lamps and switches, goes through a processor and is late by a different time at each use. "
        "A clock is steered well only if its steps come on time.", cols=40)


def buffer(y):
    osc = sch.PLACED["Y1510"][0]
    p, n = xy(osc, "CLK+"), xy(osc, "CLK-")
    u = chip("U1520", 104 * G, y, pin="IN0_P", ref_at=(106 * G, y - 3.2), val_at=(104 * G + 22.0, y + 64.1))
    decouple(u, ["VDD"], ["C1520", "C1521"], side=+1)
    ip, i_n = xy(u, "IN0_P"), xy(u, "IN0_N")
    # the oscillator's pair: 100 ohm at its end, and there the two wires change places
    xr, xa, xb = 94 * G, 98 * G, 100 * G
    yl = y + 3 * G
    W(p, (xr, y), (xa, y), (xa, i_n[1]), i_n)
    W(n, (n[0] + 4 * G, n[1]), (n[0] + 4 * G, yl), (xr, yl), (xb, yl), (xb, y), ip)
    t, b = V("R1515", xr, y + 1.5 * G, text="left")
    J(*t)
    J(*b)
    tag(78 * G, y, "SI_P", size=0.8)
    tag(78 * G, yl, "SI_N", up=False, size=0.8)
    # the VCXO on the other input
    q = xy(u, "IN1_P")
    port(84 * G, q[1], "VCXO_B", face="left", shape="input", size=1.0)
    e = ser("R1522", 84 * G, q[1])
    W(e, (e[0] + 5 * G, q[1]))
    tag(e[0], q[1], "ST_VCXO_L", size=0.8)
    e = ser("C1523", e[0] + 5 * G, q[1])
    W(e, q)
    tag(e[0] + G, q[1], "ST_IN1", size=0.8)
    vn, vr = xy(u, "IN1_N"), xy(u, "VAC_REF")
    xv = q[0] - 2 * G
    W(vn, (xv, vn[1]), (xv, vr[1]))
    W(vr, (q[0] - 8 * G, vr[1]))
    J(xv, vr[1])
    xt = q[0] - 4 * G
    t, b = V("R1523", xt, (q[1] + vr[1]) / 2.0, text="left")
    J(xt, q[1])
    W((xt, q[1]), t)
    W(b, (xt, vr[1]))
    J(xt, vr[1])
    down("C1522", q[0] - 8 * G, vr[1], drop=0.0, text="left")
    tag(q[0] - 7 * G, vr[1], "ST_VREF", up=False, size=0.8)
    s = xy(u, "IN_SEL")
    g = enable("U1529", 100 * G, s[1] + 6 * G, "ST_SEL")
    W(xy(g, "Y"), (102 * G, s[1] + 6 * G), (102 * G, s[1]), s)
    tag(102 * G, s[1], "ST_SEL_B", right=False, size=0.8)
    # output 0: the FPGA; output 1: the pair down the sheet
    for pin, cap in (("OUT0_P", "C1524"), ("OUT0_N", "C1525")):
        run(u, pin, "s:" + cap, lead=G)
    for pin, cap, x in (("OUT1_P", "C1526", XP), ("OUT1_N", "C1527", XN)):
        o = xy(u, pin)
        W(o, (o[0] + 5 * G, o[1]))
        tag(o[0] + G, o[1], netof("U1520", pin), size=0.8)
        k = ser(cap, o[0] + 5 * G, o[1])
        W(k, (x, o[1]))
        tag(k[0] + G, o[1], far_net(cap, netof("U1520", pin)), size=0.8)
    for pin in ("OUT2_P", "OUT2_N"):
        run(u, pin, lead=2 * G)
    # output 3 is not used: 100 ohm across it
    a, b = xy(u, "OUT3_P"), xy(u, "OUT3_N")
    xq = a[0] + 6 * G
    t, f = V("R1528", xq, a[1] + 3.81)
    W(a, t)
    W(b, (b[0] + 2 * G, b[1]), (b[0] + 2 * G, f[1]), f)
    tag(a[0] + 3 * G, a[1], "STX_P", up=False, size=0.6)
    tag(a[0] + 3 * G, f[1], "STX_N", up=False, size=0.8)
    finish(u)


def bus(y0a, y0b, y1):
    """The flip-flops' clock: two wires from the buffer's output 1 down to the line's end."""
    W((XP, y0a), (XP, y1))
    W((XN, y0b), (XN, y1))


def divide(y):
    u = flipflop(1530, y)
    lm = to_logic("U1535", y, ["C1535", "C1536", "C1537"], "U1538", "DIV125_OE")
    loads(u, 1530, lm)
    # its own outputs back to its data pins, over the top
    qp, qn, dp, dn = xy(u, "Q+"), xy(u, "Q-"), xy(u, "D+"), xy(u, "D-")
    for q, d, kx, kl, h in ((qp, dn, 5, 1, 9.5), (qn, dp, 7, 3, 11.5)):
        W((q[0] + kx * G, q[1]), (q[0] + kx * G, y - h * G), (d[0] - kl * G, y - h * G), (d[0] - kl * G, d[1]), d)
        J(q[0] + kx * G, q[1])
    finish(u)
    for pin, r in (("CLKout0", "R1580"), ("CLKout1", "R1581"), ("CLKout2", "R1582")):
        o = xy(lm, pin)
        W(o, (o[0] + 6 * G, o[1]))
        down(r, o[0] + 2 * G, o[1], drop=0.0)
        port(o[0] + 6 * G, o[1], netof("U1535", pin), face="right", shape="output", size=1.0)
    finish(lm)


def clk_out(y):
    u = flipflop(1540, y)
    g, node = data_line("CLK", 1540, y, "OUT4_3V3")
    # the reference of both flip-flops' data
    xd = 112 * G
    W((xd, y), (XFF, y))
    up("R1560", xd, y, text="left")
    down("R1561", xd, y, text="left")
    down("C1560", xd + 5 * G, y)
    tag(xd + 9 * G, y, "FF_VB", size=0.8)
    J(XV, y)
    lm = to_logic("U1545", y, ["C1565", "C1566", "C1567"], "U1568", "CLK_OE")
    loads(u, 1540, lm)
    finish(u)
    o = xy(lm, "CLKout0")
    pj = jack("J1540", o[0] + 10 * G, o[1], face="left")
    W(o, pj)
    tag(o[0] + 2 * G, o[1], "CLK_JACK", size=1.0)
    finish(lm)


def pps_out(y):
    u = flipflop(1550, y)
    g, node = data_line("PPS", 1550, y, "OUT5_3V3")
    W((XV, y), (XFF, y))
    lm = to_logic("U1555", y, ["C1570", "C1571", "C1572"], "U1573", "PPS_OE")
    loads(u, 1550, lm)
    finish(u)
    ends = []
    for pin, r in (("CLKout0", "R1576"), ("CLKout1", "R1577"), ("CLKout2", "R1578")):
        o = xy(lm, pin)
        W(o, (o[0] + 5 * G, o[1]))
        tag(o[0] + G, o[1], netof("U1555", pin), size=0.8)
        ends.append(ser(r, o[0] + 5 * G, o[1], lead=0.0))
    xj = ends[0][0] + G
    for e in ends:
        W(e, (xj, e[1]))
    W((xj, ends[0][1]), (xj, ends[1][1]), (xj, ends[2][1]))
    J(xj, ends[1][1])
    pj = jack("J1550", xj + 7 * G, ends[1][1], face="left")
    W((xj, ends[1][1]), pj)
    tag(xj + G, ends[1][1], "PPS_JACK", size=1.0)
    finish(lm)


def line_end(top):
    y = top + 6 * G
    o = xy(sch.PLACED["U1520"][0], "OUT1_P")[1], xy(sch.PLACED["U1520"][0], "OUT1_N")[1]
    bus(o[0], o[1], y)
    W((XV, xy(sch.PLACED["U1540"][0], "D+")[1]), (XV, xy(sch.PLACED["U1550"][0], "D+")[1]))
    xa, xb = XN - 3 * G, XP + 3 * G
    W((XN, y), (xa, y))
    W((XP, y), (xb, y))
    t, a = V("R1525", xa, y + G + 3.81, text="left")
    W((xa, y), t)
    t, b = V("R1524", xb, y + G + 3.81)
    W((xb, y), t)
    yb = y + 6 * G
    xr = xb + 8 * G
    W(a, (xa, yb), (xb, yb), (xr, yb), (xr + 6 * G, yb))
    W(b, (xb, yb))
    J(xb, yb)
    up("R1526", xr, yb)
    down("R1527", xr, yb)
    J(xr, yb)
    down("C1528", xr + 6 * G, yb)
    tag(xb + 2 * G, yb, "ECK_VB", up=False, size=0.8)


def supplies(x, top):
    y = top + 12 * G
    a = regulator("150", x + 14 * G, y, "FB1500")
    b = regulator("159", x + 56 * G, y, "FB1590")
    ye, yp = y + 20 * G, y + 23 * G
    xe = x + 9 * G
    W((xe, ye), (xe + 3 * G, ye))
    port(xe, ye, "ST_EN", face="left", shape="input", size=1.0)
    down("R1501", xe + 3 * G, ye, text="left")
    prev = xe + 3 * G
    for u in (a, b):
        e, p = xy(u, "EN_UV"), xy(u, "PG")
        W(e, (e[0] - 2 * G, e[1]), (e[0] - 2 * G, ye))
        W((prev, ye), (e[0] - 2 * G, ye))
        prev = e[0] - 2 * G
        W(p, (p[0] - G, p[1]), (p[0] - G, yp))
        if u is a:
            J(prev, ye)
    xa, xb = xy(a, "PG")[0] - G, xy(b, "PG")[0] - G
    xr = xb + 14 * G
    W((xa, yp), (xb, yp), (xr, yp), (xr + 5 * G, yp))
    J(xb, yp)
    up("R1505", xr, yp)
    port(xr + 5 * G, yp, "PG_ST", face="right", shape="output", size=1.0)
    finish(a)
    finish(b)
    y = yp + 5 * G
    note(x + 14 * G, y, "Two TPS7A94: 3.30 V, 1 A, noise of one microvolt.\n- R1502 sets the voltage (150 uA x 22 kohm), C1502 keeps its noise out. Not more than 1.5 uF: the buffer wants its supply up in 20 ms.\n"
         "- ST_EN turns both on; PG_ST is high when both are up.", cols=46)
    why(x + 14 * G, y + 11 * G, "WHY A SUPPLY OF ITS OWN\nAn edge moves when its chip's supply moves. The switcher's ripple and the other chips' currents stay outside.", cols=40)
    why(x + 49 * G, y, "WHY A SECOND ONE FOR THE JACKS\n125 MHz into 50 ohm is 33 mA on and off. The flip-flops, which make the edges, should not feel it.", cols=40)
    warn(x + 49 * G, y + 11 * G, "3.57 V OR MORE AT C1500\nthe regulator's input: to be checked with everything on (computed: 3.66 V or more). Below 3.54 V it may let the switcher's ripple through.", cols=40)
