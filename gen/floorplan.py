#!/usr/bin/env python3
"""Where the board's parts go: the outline, the mechanical features from the FMC standard, and an anchor for every
chip and connector. The passives are not listed: gen/board.py hangs each one off the pin it serves.

Frame (KiCad's, Y down), in mm: X from the module's rear edge (the connector end) toward the front; Y from the board's
pin-40 edge to its pin-1 edge. This follows the JLCPCB-built template (michael-betz/fmc_lpc_template, read
2026-11-25): its connector on the back face, pin 1 toward larger Y, rows C, D, G, H at increasing X.
The standard's 69 mm width is drawn as 68.5 (PLAN.md 3.2): every standard position keeps its u, and v loses 0.25.

Bands along the board: the receive chain on the pin-1 side (Y 47 to 68), the transmit chain on the pin-40 side (Y 0
to 22), the latency-critical comparators, detector inputs and trigger outputs beside the connector, the power stage
and the jacks of the far end in the part that overhangs the carrier (X beyond 76.5).
"""
import os
import launch_geom as LG
L0 = 120.0                  # the length the anchors below were drawn for
L = float(os.environ.get("COSTASLINK_L", "168"))   # the board's length: 76.5 of the standard and the rest over the carrier's
                            # edge (D+2, Prompt 83: 168; rev B was 120)
# D+2 (Prompt 83): the board grows by a band BAND mm wide inserted at x = CUT. Everything drawn below at x >= CUT for
# the 120 mm board (the synthesizers, the modulator and demodulator, the RF chains, the power stage, the front edge)
# moves east by BAND as one block, so that no RF line changes; what is west of the cut (the connector, the comparators,
# the receive baseband, the transmit bus's arrays) stays. The baseband between the two (the transmit pairs' joined
# nodes, the demodulator's I and Q) is BAND longer: 2 x 0.32 ns of latency for 48 mm (DESIGN_NOTES.md 8).
# The anchors below are written for the 120 mm board (L0); the block at the end of the anchors moves them.
BAND = L - L0
CUT = 64.0


def bx(x):
    """An x of the 120 mm board on this one."""
    return x + BAND if x >= CUT else x
W = 68.5
V0 = 0.25                   # the standard's v of this board's Y = 0 edge... measured from the other side: Y = 69 - v - V0


def std(u, v):
    """A point given in the standard's frame (u from the rear edge, v from the pin-1 edge) in this board's frame."""
    return (u, 69.0 - v - V0)


CONN = std(8.9, 34.5)                                   # the FMC connector's centre (on the back face)
HOLES_STD = [std(10.9, 3.0), std(10.9, 66.0), std(65.5, 5.5), std(65.5, 62.05)]   # 2.7 mm, grounded
HOLES_OVER = [(L - 3.5, 13.0), (L - 3.5, 55.5)]        # the overhang's own standoffs, between the edge jacks (PLAN.md 3.2)
HOLE_D = 2.7
FIDUCIALS = [(3.0, 3.0), (3.0, W - 3.0), (L - 12.0, 27.0)]
# the back's own three (rev B: 345 parts are assembled there): the same two at the connector's end, and the third
# where the back is clear (on the back, (108, 27) is crowded by the self-test switch's parts)
FIDUCIALS_B = [(3.0, 3.0), (3.0, W - 3.0), (111.5, 12.0)]
# Pins given a via in their pad by gen/fastpath.py ties(): each was boxed in by its neighbours' fan-out and ended a
# whole route in pieces (build/routeB4): the threshold DAC's MOSI, between SCLK's and its data out's escapes with the
# demodulator's Q pair under them; the expander's MAST_TX_EN, its west pins facing the reference switch on the back;
# the transmit reference at its 33 ohm, in a pocket of the clock switch's parts on the back; and the expander's 3.3 V
# (pins 14 to 16 had no via: with MAST_TX_EN's via in place the rail's way to them was walled in, build/resumeB4b).
# (2026-12-02: C524.2, the ground pad of a capacitor on the back stacked under C528 on the top: no via and no track
# reached it, the fills did not either, and DRC found both pads unconnected on build/routeB8)
# (and U638.6, the integrator switch's IN: walled in on the top by its neighbours' fan-out on build/routeB9)
# (and the expander's three signal-bar pins: SIG_BAR1 was walled in at its pin on the top on build/routeB12)
PAD_VIAS = [("U930", "14"), ("U1201", "2"), ("R661", "2"), ("U1201", "15"), ("C524", "2"), ("U638", "6"),
            ("U1201", "8"), ("U1201", "9"), ("U1201", "10"),
            ("U932", "3")]    # the DAC's TRIM_IN, walled in by its neighbours' planned fan-out (build/routeB13, B14)
# pads of one net on opposite faces joined by one via between them (gen/fastpath.py ties()): the 1.8 V regulator's
# output and its output capacitor on the back, whose escape lanes lay one over the other and were never joined
# Pads of two-pad passives given a via of their own before the routing, crowded or not (gen/copper.py
# crowded_pad_vias): each was walled in on its face by other nets' tracks in build/d2r2 and its net left in pieces
OWN_VIA = [("C1005", "1"), ("R651", "2"), ("R781", "1"), ("R1235", "1"), ("R639", "2"), ("C637", "2")]
PAD_PAIRS = []          # (U310.5 and C312.1 were the first; C312 now stands beside its pin on the top: CELLS)
EDGE_KEEP = 0.6                                         # no courtyard nearer the edge than this (the jacks' barrels
                                                        # and the connector excepted)
SMA_PIN_IN = 7.0                                        # an edge SMA's centre pin this far inside the edge (rev A)
# the antenna jacks are end-launch (gen/launch_geom.py): their 50 ohm line starts this far inside the edge, past the
# pad, the taper and the stub
EL_START = None                                         # set below, once L is known
# How far apart two SMA jacks stand (Jason, Prompt 12: room for a torque wrench). A 5/16 in SMA torque wrench's head
# reaches about 7.5 mm from the nut's axis on each side; the neighbour's cable nut is 8 mm across flats, 4.6 mm to a
# corner: 12.1 mm at the least, so 16 mm between vertical jacks (whose cables stand up together) and 14 mm along the
# front edge (whose nuts are past the edge, in free air, with the DC plug's 5 mm body among them)
JACK_PITCH = 16.0
# The vertical jacks' grid (2026-11-26, the top-to-bottom review): its first column 24.5 mm from the connector's pads and
# its rows at 22.5 and 38.5, where they had been at 33.6 and 26.5 / 42.5. The 19 mm between the connector and the first
# column is where the receive baseband must be (the comparators at their pads, the amplifiers and the ADC beside
# them); with the jacks there, the comparators scattered over 30 mm and the amplifiers' outputs ran 44 to 81 mm.
# It costs the detector and trigger lines 4.4 mm (30 ps); the rows moved 4 mm so the third column clears the receive
# synthesizer.
JX0 = 38.0
JY0, JY1 = 22.5, 38.5
EDGE_PITCH = 14.25

# The connector's pad field, on the top face as well: kept for the vias that take each line down to its pad
CONN_CLEAR_X = 13.9
# and the connector's two unplated locating holes (FMC_FACTS.md 4: u, v = 8.9, 7.31 and 11.95, 61.69)
KEEP = [(3.2, 8.3, CONN_CLEAR_X, 60.3)] + [(x - 1.7, y - 1.7, x + 1.7, y + 1.7) for x, y in (std(8.9, 7.31), std(11.95, 61.69))]
# two labels' places, kept from parts (Prompt 54: REF IN's had been under a chip, and the parts that left the space
# under the DC jack for its label were replaced by others drifting in): REF IN's three lines beside its jack, where
# the identity EEPROM stood before it went to the back. (DC IN's two under its jack, where its diode stood, went to the
# fan's header in Prompt 63: the one place on the board's edge 6 mm wide between two jacks' bodies.)
KEEP += [(103.2, 9.0, 113.4, 13.7)]
# (the transmit bus's lane is added to it below, once the bus is defined)

# The receive baseband, placed by hand and fixed (the latency path and the board's most sensitive nets).
# One column of comparators 8.4 mm east of the connector's last pad row, 3.0 mm apart, turned so that every signal
# pin (IN+, the supply, OUT+) faces east and every quiet one (IN-, ground, OUT-) west: no pin faces a neighbour, and
# nothing has to be placed between two of them. From the pin-40 end: the detectors' four, then the Q windows, the
# sign comparator and the I windows, each arm output's comparators next to each other and in the order of their pads.
# (2026-11-27, Prompt 41, DESIGN_NOTES.md 18.3) Each comparator turned a quarter (rotation 90): OUT+ and OUT- are the two
# corners of its west end, IN+ and IN- of its east end, and its LVDS pair leaves west, both legs alike, runs over the
# connector on the top and drops through a pair of vias beside its pads. The nine of the windows in one column, 3 mm
# apart, in the order of their pads (gen/fmc_pins.py) and centred on them (y 46.95): no pair crosses another and
# none runs more than 7.3 mm along the connector (3.1 mm apart: at rotation 90 a courtyard is 3.0 mm that way). The detectors' four in a second column north-east of it, clear of
# the transmit bus's lane on the back (they stood in it).
CMP_X = 19.5
CMP_Y = {"U907": 34.55, "U906": 37.65, "U905": 40.75, "U904": 43.85,
         "U908": 46.95, "U903": 50.05, "U902": 53.15, "U901": 56.25, "U900": 59.35}
# Each one's supply pin 7 down through a via in its pad (d2r3, 2026-12-16): 3.1 mm apart, the 1.2 mm between two
# chips holds one's ground pins and the next one's supply pins, and no supply pin found a via. 3V3_CMP then ran chip
# to chip on the top and round through four layers: 275 mOhm and 50 mV from the regulator to U907, over the rails
# gate's 250 mOhm and 40 mV. Pin 7 stands 1.0 mm from the threshold's via in pin 5; pin 6, 0.5 mm from it, has no room.
PAD_VIAS += [(_u, "7") for _u in sorted(CMP_Y)]
DET_X = 24.5
# D+2: IN0 and IN1 (LA17, LA18: the detectors' timing pairs, DET_A and DET_B, until Prompt 83) in the detectors' two
# timing places, their fast paths as those were; the qualifying comparators' two places (22.3, 25.4) are free
DET_Y = {"U1010": 27.0, "U1000": 31.6}      # (4.6 mm apart, not 3.1: each has its 3k3 on the top north of it)
ARM_X = 27.9                # the amplifiers east of the column, outputs toward it. Each stands level with the gap
                            # between the signal pins (IN-, the south-east corner) of the comparators on its + output
                            # and of those on its - output (Q: 38.6 and 41.7; I: 54.1 and 57.2), so the + output's
                            # track goes north along the column and the - output's south and neither crosses the other
                            # (gen/fastpath.py arms()).
ARM_TRUNK_X = 21.2          # where those two tracks run along the column, on the top, east of the comparators' ends

# The transmit bus (2026-11-27, Prompt 41; DESIGN_NOTES.md 18.3; laid by gen/fastpath.py): eight pairs on the back from
# the connector's pads to four 0402 x 4 resistor arrays in a column west of the standard's mounting hole at
# (65.5, 6.7), no via. Each array ends two neighbouring pairs of one axis: (array, its two pairs north to south).
TX_ARRAYS = [("RN720", ("TXQ2", "TXQ3")), ("RN700", ("TXI2", "TXI3")), ("RN721", ("TXQ0", "TXQ1")), ("RN701", ("TXI0", "TXI1"))]
# An array is four of the model's 68 ohm resistors in one package (gen/board.py packs them when it hands the model
# to the board): array -> its four resistors north to south, each as (resistor, the array's pin on the pair's leg,
# the pin on the node). On the back at rotation 0 pin 4 is the north-west pad and pin 5 the north-east.
ARRAYS = {"RN720": ("R725", "R724", "R727", "R726"), "RN700": ("R705", "R704", "R707", "R706"),
          "RN721": ("R721", "R720", "R723", "R722"), "RN701": ("R701", "R700", "R703", "R702")}
ARRAY_PINS = ((4, 5), (3, 6), (2, 7), (1, 8))
ARRAY_PART = dict(fp="Resistor_SMD:R_Array_Convex_4x0402", value="68R x4", lcsc="C728752", mpn="YC124-FR-0768RL")
TXBUS = dict(
    x_wide=13.0,            # east of the connector's last row the pairs are at their full width
    x_bump=8.05,            # where row C's pair makes up its legs' difference, in the connector's empty columns
    S0=36.3,                # the first pair's diagonal: x + y; the next ones 0.75 mm further south-east
    pitch=0.75,             # pair to pair along the bus (0.45 mm of pair, 0.30 mm between pairs)
    y_band=6.5,             # the bus's middle on its run east, the modulator's axis
    x_fan=54.0,             # where the pairs open to the arrays' pitch
    x_flare=56.9,
    x_arr=58.0, x_arr_east=58.5,
    # each pair's middle at its array: the arrays 2.6 mm apart (their courtyards are 2.5), a pair 1.0 mm from its neighbour
    y_head=[2.1, 3.1, 4.7, 5.7, 7.3, 8.3, 9.9, 10.9],
    # past each resistor a stub to its node's column of vias; the I nodes' bars on In2, the Q nodes' on In5
    x_col={"TXQ_JP": 59.25, "TXQ_JN": 59.9, "TXI_JN": 60.55, "TXI_JP": 61.2},
    node_layer={"TXI": "In2.Cu", "TXQ": "In5.Cu"},
    # from each bar's south end (so the pairs that left the connector last reach the node first: their arrays are
    # the southern ones) to the divider's pad at the modulator: the I nodes back north past the hole's west side
    # and round its north, the Q nodes south of the I nodes' turn and east
    node_width=0.30,        # 35 ohm on In2 or In5 (sim/pair_xsec.py): the node's line matched to its source
    node_path={"TXI_JP": [(61.55, 11.15), (61.85, 10.85), (61.85, 1.8), (62.15, 1.5), (75.21, 1.5)],
               "TXI_JN": [(60.55, 11.4), (60.85, 11.7), (62.05, 11.7), (62.45, 11.3), (62.45, 2.37), (62.75, 2.07)],
               "TXQ_JN": [(59.9, 11.5), (60.2, 11.8), (73.31, 11.8)],
               "TXQ_JP": [(59.25, 12.05), (59.55, 12.35), (73.86, 12.35)]},
    node_pad={"TXI_JP": ("R708", "1"), "TXI_JN": ("R710", "1"), "TXQ_JP": ("R728", "1"), "TXQ_JN": ("R730", "1")},
)
# The comparators' LVDS pairs (gen/fastpath.py lvds()): each leaves its comparator's west end on the top, runs west
# to x_turn, then at 45 degrees to its pads' height, then west over the connector to a pair of vias in the
# connector's empty columns (between rows D and G) and on the back to its pads. A pair whose pads are in row G or H
# has its vias where its whole length equals the longest row-D pair's (a row-D pair's length does not depend on
# where its vias are).
LVDS = dict(x_turn=17.3, x_via=(7.75, 10.1), x_via_d={"QW4": 8.6, "QW1": 9.4, "IW3": 9.4, "IN0": 8.6, "IN1": 8.3},
            via_pitch=0.70,
            # the detectors' qualifying pairs go north-west over the transmit bus (which is on the back) to pads
            # north of it: where each turns, and where its vias are
            x_turn_of={"IN0": 17.6, "IN1": 17.6},
            # (rev B) the sign comparator's pair is not padded out to the window pairs' length: its vias as far
            # east as the pads let them stand, which makes it the shortest of the nine
            x_via_of={"SGN_I": 10.1})
CMP_PAIR = {"U907": "QW4", "U906": "QW3", "U905": "QW2", "U904": "QW1", "U908": "SGN_I", "U903": "IW4", "U902": "IW3",
            "U901": "IW2", "U900": "IW1", "U1010": "IN1", "U1000": "IN0"}

# the bus's lane: no part on either face (a part's vias would stand in it)
_S0, _S1 = TXBUS["S0"] - 0.8, TXBUS["S0"] + 7 * TXBUS["pitch"] * 2 ** 0.5 + 0.8
TX_LANE = [(13.9, 19.5, 16.4, 31.2), (32.0, 3.2, 54.0, 9.8), (54.0, 1.1, 62.7, 12.5)]
_x = 13.0
while _x < 35.0:
    _y0, _y1 = max(3.2, _S0 - (_x + 0.5)), min(31.2, _S1 - _x)
    if _y1 > _y0:
        TX_LANE.append((_x, _y0, _x + 0.5, _y1))
    _x += 0.5

# The demodulator's two pairs (gen/fastpath.py dem()): 22 ohm at each output pin, a pair of vias, In2 west. The I
# pair leaves the chip's east side and comes back west under it, between its paddle's vias, then steps south of the
# Q pair's vias; the two run west 1.2 mm apart, the I pair to its amplifier, the Q pair on north-west to its own.
DEM = dict(y={"I": 57.7, "Q": 56.5}, x_via={"I": 78.75, "Q": 69.25}, x_jog=(71.6, 70.4), x_amp_via=32.3,
           q_path=[(46.9, 56.5), (33.4, 43.0)], via_pitch=0.70,     # then north to 0.7 mm short of the amplifier's axis
           # (at x 33.9 the run north touched a ground leg of the trigger jack J1100, whose pad reaches x 34.16)
           via_pitch_amp=0.96, cap={"I": "C862", "Q": "C872"},      # the amplifier's vias one 0402 apart: see _arm()
           res={"I": ("R867", "R868"), "Q": ("R877", "R878")}, amp={"I": ("U860", "R861", "R860"), "Q": ("U870", "R871", "R870")})
# The reference clock to the carrier (gen/fastpath.py refclk()): the clock buffer on the back, south of the
# comparators' column, its output pins toward the connector. On the back a chip is mirrored, and its + pin is then
# the southern of the two, as the connector's is: the pair runs from pins to pads on the back, no via (on the top
# the buffer's + pin was the northern one whichever way it was turned).
# The ADC's two inputs as pairs on In5 (gen/fastpath.py adc()): each from x_start, east of its amplifier and of the
# demodulator pair's vias there, along y_run (clear of the DAC's and the translator's rows of vias), stepping at
# x_step to the level of its 1.5 pF at the converter, to a via pair at x_via (west of the oscillator's pads on the
# back).
ADC_PAIRS = dict(x_start=33.2, x_step=45.6, x_via=47.75,
                 pairs={"ADC_A": dict(cap="C963", y_run=46.2), "ADC_B": dict(cap="C964", y_run=53.3)})
# The transmit LO from its two series capacitors to the modulator's pins (gen/fastpath.py lo()): net, its capacitor's
# pad, the modulator's pin. The outer leg of the quarter turn and the inner one; the inner comes up to its pin along
# x_turn, 0.3 mm clear of the modulator's west pins' pads (the 50 ohm class asks 0.2 mm).
LO_TX = dict(outer=("LO_TX_P", ("C536", "2"), ("U740", "3")), inner=("LO_TX_N", ("C535", "2"), ("U740", "4")),
             width=0.20, x_turn=72.45)
REFCLK = dict(x_north=13.45, diag=2.0)
REFCLK_LANE = [(13.0, 60.9, 18.0, 65.6)]
DEM_LANE = [(32.0, 55.8, 69.7, 58.5), (78.0, 55.4, 79.3, 57.6), (32.6, 40.4, 34.4, 44.2)]
_x = 34.0
while _x < 47.5:
    DEM_LANE.append((_x - 0.4, 43.5 + (_x - 33.9) - 1.2, _x + 0.9, 43.5 + (_x - 33.9) + 1.2))
    _x += 0.5
KEEP += TX_LANE + DEM_LANE + REFCLK_LANE
# where the ADC's two input pairs come up through their vias beside the converter (x 47.75): no part on the back
# there (the placer stood a supply capacitor on each in turn)
KEEP += [(47.05, 46.55, 48.45, 48.95), (47.05, 51.75, 48.45, 54.15)]
# ... and where the comparators' pairs run on the top, between the connector and the two columns
KEEP += [(13.9, 15.3, 19.9, 19.6), (13.9, 31.2, 18.1, 61.0), (17.4, 27.2, 23.1, 33.0)]

# anchors: ref -> (x, y, rotation in degrees, side). Rotation is KiCad's (counter-clockwise on screen).
A = {
    # ---- the connector ----
    "J101": (CONN[0], CONN[1], 0, "B"),
    # ---- the transmit bus's four arrays ----
    "RN720": (TXBUS["x_arr"], 2.6, 0, "B"), "RN700": (TXBUS["x_arr"], 5.2, 0, "B"),
    "RN721": (TXBUS["x_arr"], 7.8, 0, "B"), "RN701": (TXBUS["x_arr"], 10.4, 0, "B"),
    # ---- the receive baseband ----
    "U870": (ARM_X, 40.15, 180, "F"), "U860": (ARM_X, 55.65, 180, "F"),
    # the ADC beside the amplifiers and south of the line from the demodulator to them (at 57.5 the I pair ran under
    # it), turned so that its analog pins face that line and its data pins face the board's edge and the far side:
    # its divider is on the amplifiers' own pins, and its twelve lines run 40 to 60 mm along the edge, not 70 to 130
    # across the board. Its oscillator on the side away from the amplifiers' inputs.
    "U910": (56.0, 50.3, 90, "F"), "Y690": (49.8, 53.45, 0, "B"), "U310": (63.3, 53.6, 0, "F"), "U407": (40.9, 44.8, 0, "F"),
    # the window thresholds' DAC 6 mm east of the amplifiers' column, level with the gap between them (between the
    # two amplifiers, 1 mm from each one's feedback parts and 3.6 mm from the comparators' pads, ten of its pins found
    # no place for a via: build/fastV5; its outputs are levels, and 15 mm to the comparators costs them nothing);
    # the comparators' and the amplifiers' regulators beside them
    "U930": (36.8, 49.8, 0, "F"), "U300": (21.9, 65.9, 0, "F"), "U240": (30.6, 65.6, 0, "F"),
    # ---- the detectors: their comparators continue the column; clamps and dividers east of them, toward the jacks ----
    "U931": (36.5, 14.0, 0, "F"),
    "U250": (56.2, 62.0, 0, "F"), "U340": (30.4, 18.2, 0, "F"),      # +2.5 V and the -2.5 V charge pump: by the detectors,
                                                                    # 40 mm from the demodulator the annealer had put it beside
    # ---- the transmit chain (gen CHAINS below lays it from the jack back to the modulator) ----
    "U740": (23.0, 16.0, 0, "F"), "U750": (34.0, 16.0, 0, "F"), "U760": (44.0, 16.0, 0, "F"),
    "U770": (96.0, 6.0, 0, "F"),
    # the transmit synthesizer above the modulator, output A facing down: the pair runs north of the FMC hole at
    # (65.5, 6.7) and turns east into the LO pins (swapped in the circuit: no crossing)
    "U520": (70.5, 14.0, 180, "F"),
    "C536": (69.7, 8.4, 90, "F"), "C535": (70.84, 8.4, 90, "F"), "L522": (68.9, 10.2, 0, "F"), "L521": (72.0, 10.2, 180, "F"),
    # its reference: the TCXO, the switch that chooses it or REF IN, its regulator; the carrier's clock buffer with them,
    # so the long run to the connector is its LVDS pair and no single-ended clock crosses the board
    # (2026-12-09: the TCXO 1.4 mm and its switch 0.6 mm west, for the expander U1201 beside them: below)
    "Y600": (54.0, 14.3, 0, "F"), "U660": (56.2, 16.3, 0, "B"), "U270": (79.1, 12.6, 90, "F"), "U640": (19.6, 64.4, 180, "B"),
    # the two clock drivers (2026-11-27), each beside its source with its output toward the clock buffer: the
    # VCXO's below the VCXO; the transmit reference's on the back, west of its switch (under the TCXO's edge). On the
    # top below the switch, where it first stood, it was in the I2C expander's fan-out rows and four of that chip's
    # pins got no via (build/diagY1).
    "U665": (52.6, 15.2, 180, "B"), "U615": (84.0, 50.3, 180, "F"),
    # the modulator's regulator, its trims' DAC and its inhibit beside it
    "U230": (85.65, 13.3, 0, "F"), "U932": (48.4, 14.2, 0, "F"), "U795": (66.5, 2.45, 0, "F"),
    "U210": (97.2, 13.8, 0, "F"),
    "U780": (107.5, 23.2, 0, "F"), "U790": (101.8, 24.9, 0, "F"),
    "J1300": (L0, 6.0, 0, "F"), "U1301": (L0 - 26.0, 19.6, 0, "F"),
    # ---- the receive chain, from the far end back to the demodulator ----
    "J1350": (L0, 62.5, 0, "F"), "U1351": (L0 - 27.0, 49.5, 0, "F"),
    "U810": (104.0, 58.0, 180, "F"), "U820": (97.0, 58.0, 180, "F"), "U830": (90.0, 58.0, 180, "F"),
    # the demodulator where the RF chain ends, and the balun and its two blocks in the chain's line (2026-11-26: with
    # them at x 46-52 the 25 mm of RX_DEM could not be laid on the top and the fallback took it 30 mm round at 67 ohm,
    # through two vias: 5.4 dB at 5.8 GHz in sim/aslaid/chains.py. A millimetre of 5.8 GHz line costs about 0.045 dB
    # here; a millimetre of baseband costs nothing, so the 25 mm go to the I and Q lines instead)
    # The FMC standard's hole at (65.5, 63.25) is in the way west of the chain's end, and the ADL5380's RF and LO pins
    # are on opposite sides: so the demodulator stands north of the end, RF pins down to the balun, LO pins up to the
    # receive synthesizer straight above it (output A facing down; the pair swapped in the circuit, no crossing)
    # (one x for the three: the balun's input pad on the line at y 62.5, its balanced pads up; the blocks 1.14 mm apart;
    # the demodulator's RF pins at y 58.2, its LO pins at 54.8; every courtyard 0.25 mm or more from the next)
    "T850": (74.0, 62.25, 90, "F"), "C850": (74.57, 60.3, 90, "F"), "C851": (73.43, 60.3, 90, "F"),
    "U850": (74.0, 56.5, 180, "F"),
    # the receive mast feed's second choke at its node (rev B: the 1 PPS jack's termination grew to a 1206 and pushed
    # it 2 mm off, 5.9 mm across the node against pin_distance's 5)
    "L1351": (111.3, 57.15, 180, "F"),
    # the detector tap on the free side of the line, toward the edge: resistor, block, the detector
    "C835": (81.26, 66.0, 90, "F"), "U840": (77.5, 66.0, 0, "F"),
    # the receive detector's 51 ohm termination at its load: west of the detector's input capacitor C840, pad 1 beside
    # C840's line pad, ground outward (build/routeB7: placed 2 mm east of the DC block, past a gap the 50 ohm class
    # could not take, its line ran 24 mm along the board's edge for 11; build/routeB10: anchored north-west of the
    # block, its ground pad stood against RX_DEM's 50 ohm line, which was then laid at 0.1 mm round it, and the
    # receive chain lost 1.3 dB)
    "R840": (71.25, 65.65, 180, "F"),
    # the receive synthesizer beside the demodulator, its output A facing the LO pins (the pair swapped in the circuit,
    # gen/blocks2.synth: no crossing); its pull-ups at the pins and its blocks in the two lines
    "U500": (74.0, 47.25, 0, "F"), "U260": (64.7, 49.4, 0, "F"),
    "L501": (72.2, 51.0, 0, "F"), "L502": (75.8, 51.0, 180, "F"),
    "C515": (73.43, 52.7, 270, "F"), "C516": (74.57, 52.7, 270, "F"),
    # the VCXO beside the synthesizer it is the reference of, and its control with it (the DAC, the two switches, the
    # fallback integrator and the mid-point buffer): the annealer had the VCXO 18 mm from its synthesizer and its
    # control line 70 mm long, across the logic. The telemetry ADC with them, in the middle of what it reads.
    # (U620, the DAC, 0.3 mm south of where it was until 2026-12-09: the 3.8 V switcher's 10 uF input capacitor now
    # stands on end north-west of the switcher's 100 nF, beside the DAC's north-east corner; Prompt 69)
    "Y610": (82.8, 46.8, 0, "F"), "U630": (81.0, 41.5, 0, "F"), "U620": (88.6, 45.0, 0, "F"),
    "U638": (86.5, 39.6, 0, "F"), "U635": (87.0, 33.2, 90, "F"), "U1220": (79.0, 35.0, 0, "F"),
    "U280": (92.5, 35.0, 0, "F"), "U220": (84.2, 54.9, 0, "F"),
    # ---- the slow lines' translators and decoder, the identity EEPROM, the expanders: the pin-40 end ----
    "U400": (21.5, 6.0, 0, "F"), "U402": (42.3, 13.9, 0, "F"), "U403": (47.8, 26.5, 0, "F"), "U401": (31.5, 1.9, 0, "F"),
    "U405": (27.6, 2.8, 0, "F"),
    # the identity EEPROM stood up on end east of the PA's regulator (rev B: the regulators' row took its old place;
    # left unanchored the placer put it on a trigger translator's place and four chips were pushed off theirs)
    # U101 on the back (Prompt 54): the top beside REF IN is its label's. (Written first with this comment at the end
    # of the line, it took U1205's and U200's anchors with it: build/fp10 to routeB3 had U932 12.6 mm off its place
    # and MISO_M in pieces.)
    # Since 2026-12-09 (the bucks' route, Prompt 69) it stands on the back about 20 mm from the FMC pins it hangs on
    # (GA0, GA1 at y 16 to 17, 3P3VAUX at 19.6, SDA and SCL at 21 to 22), in the patch between the board's edge and the
    # transmit pairs' diagonal run on the back. Out on the overhang at (105.8, 13.2) it was 100 mm from them: 3P3VAUX
    # read 0.70 to 0.82 ohm to pin 8 on every route (the 250 mOhm gate held only while a pour beside the track
    # survived), and FMC_SCL and FMC_SDA crossed the transmit detector's corner to reach it (build/capF1: an FMC_SCL via
    # beside U790). First tried 12 mm east of the pins (19.8, 19.5): the eight transmit pairs, laid first, ran between
    # its two rows of pins there and walled three of its nets in (build/capF2). The back toward the carrier allows
    # 4.7 mm; the SOIC-8 is 1.75 (DESIGN_NOTES.md 19.2).
    "U101": (22.0, 4.4, 270, "B"), "U1205": (45.7, 39.6, 90, "F"), "U200": (15.7, 12.3, 0, "F"),
    # U1201, the expander, 1.5 mm further west and 0.35 mm north, clear of J1050 (2026-12-09). At (61.2, 15.8) its
    # east pins (two signal bars, HK_SCL) stood 1.25 mm from the transmit loop filter's charge-pump pads, and nothing
    # of theirs could leave east and keep LOOP_FROM_LOGIC from them; on build/capF5 HK_SCL ran 0.17 mm along them
    # and CP_TX was left in pieces.
    "U290": (46.0, 22.5, 0, "F"), "U1200": (62.0, 21.4, 0, "F"), "U1201": (59.7, 15.45, 0, "F"),
    # the LEDs' switch on the back under the row's west end, making room on the top for seven LEDs (2026-12-02)
    "U1210": (52.8, 66.4, 0, "B"),
    # the four status LEDs in a row at the long edge, west of the mounting hole at (65.5, 63.25), whose courtyard
    # reaches x 62.5 to 68.5 and y 66.2 (2026-11-27: the row stood at x 60 to 66, its last LED's pad on the hole's
    # grounded pad and the one before it 0.05 mm from it; the placer had been moving them off for that reason, and
    # fixing them in place on the same day put them back on the hole. gen/board.py now stops at such a part.)
    # 2026-12-02 (Prompt 56, rev A's REVB U1): seven at a 1.65 mm pitch (courtyards 1.46 mm wide), read in the order
    # of bring-up: power, the receive LO's lock, the transmit LO's, the carrier link (the status line), then the
    # signal bar's three steps growing toward the hole. The first's courtyard clears the op-amp U1002's at x 51.1.
    "D1211": (52.0, 66.5, 90, "F"), "D1212": (53.65, 66.5, 90, "F"), "D1213": (55.3, 66.5, 90, "F"),
    "D1214": (56.95, 66.5, 90, "F"), "D1215": (58.6, 66.5, 90, "F"), "D1216": (60.25, 66.5, 90, "F"),
    "D1217": (61.9, 66.5, 90, "F"),
    # the five LED resistors whose source is far (the two synthesizers' lock lines, the signal bar's three expander
    # lines) in a row on the back, in the clear patch 8 mm north of the LEDs (build/routeB6, 2026-12-02: left to the
    # placer they gathered at the expander's crowded back, and one LED's anode was walled in there)
    "R1212": (59.2, 56.5, 90, "B"), "R1213": (60.35, 56.5, 90, "B"), "R1215": (61.5, 56.5, 90, "B"),
    "R1216": (62.65, 56.5, 90, "B"), "R1217": (63.8, 56.5, 90, "B"),
    # ---- REF IN's comparator (D+2: where its squarer stood), REF OUT's buffer (where the 1 pps's stood, by its
    # jack's new place) ----
    "U650": (107.2, 19.5, 90, "F"), "U670": (107.2, 48.5, 0, "F"),
    # ---- power over the carrier's edge ----
    # (U350 0.85 mm west of where it stood until Prompt 63: the 2.7 mm between it and the jack carries the jack's
    # label on end, its old place under the jack being the fan header's)
    "J350": (L0 - 6.5, 34.25, 180, "F"), "U350": (105.15, 34.0, 0, "F"),
    # the jack's diode on the back, on end just west of the fan header's pins, its anode (12V_JACK) north toward the
    # jack's centre pin (it lay east-west under the gap that is now the header's)
    "D350": (106.1, 41.0, 270, "B"),
    # the fan's header (Prompt 63) on the top, between the DC jack's body and the 1 pps jack's, its four pins along the
    # edge, pin 1 (ground) west: a fan's plug stands in the 6.2 mm between the two bodies with 0.6 mm each side
    "J1400": (110.0, 42.42, 90, "F"),
    # its eFuse on the back just west of the jack's diode and TVS, beside the 12 V bus and the header
    "U1400": (104.0, 46.6, 0, "B"),
    "U320": (96.0, 28.0, 0, "F"), "U330": (96.0, 42.0, 0, "F"),
}
for _r, _y in CMP_Y.items():
    A[_r] = (CMP_X, _y, 90, "F")
for _r, _y in DET_Y.items():
    A[_r] = (DET_X, _y, 90, "F")
# the parts that stay where their anchor puts them
# Room for the fan-out (2026-11-27, build/fastV5: 85 chip pins found no place for a via, most of them because another
# chip's pads stood 1 to 2.5 mm in front of them; a pin's two rows of vias need 1.8 mm, and the chip facing it as
# much). Where two chips' pins faced each other across less than that, one was turned or moved:
#   U250 (the +2.5 V regulator) turned 90: its pins face the board's edge and the gap between the two rows of chips,
#        not the detector's amplifier 1.0 mm west of it and the clock buffer 2.4 mm east;
#   U635 (the VCXO loop's amplifier, SOIC) turned 90: its pads no longer face the telemetry ADC's 1.6 mm away;
#   U406 (a translator) 4 mm east, clear of the detector comparator it stood 0.9 mm from;
#   Y610 (the VCXO) 0.5 mm east: the receive synthesizer's second row of vias clears its pads' lanes;
#   U930 (the thresholds' DAC) out from between the two amplifiers; U1201 (an expander) 2.3 mm from the transmit
#        synthesizer (both above);
#   U860 (the I amplifier) 1.1 mm south, level with the gap between two comparators' bypass capacitors on the back:
#        its supply pin's via fell on one of them;
#   U1052 (detector B's amplifier, SOIC) turned 90, away from a trim DAC's pins 2.3 mm east; U270 (a regulator)
#        1.5 mm east of the decoder it stood 0.9 mm from; U1200 (the other expander) 1.4 mm south of U1201;
#   U1205 (the FMC's I2C buffer) to open board at (45.7, 39.6), turned 90, between the trigger lines (y 32 to 34)
#        and the Q demodulator lines (y 44): its anchor between two jacks never fitted (5.9 mm of pads in a 6.4 mm
#        gap), the placer dropped it 3.8 mm south into the trigger drivers' row, and a trigger line ran under its
#        body between its two rows of pads; FMC_SCL and FMC_SDA failed on every board routed that way.
FIXED = {"U310", "U101", "L1351", "J101", "J1350", "J1300", "J350", "J650", "J670", "J1400", "U1400",
         # D+2's thirteen vertical jacks
         "J1000", "J1010", "J1020", "J1030", "J1040", "J1050", "J1060",
         "J1100", "J1110", "J1120", "J1130", "J1140", "J1150",
         # the receive end and its LO, placed part by part (an anchored passive is otherwise only a first guess, and the
         # legalizer moved these out of the chips' fan-out bands, stranding the 50 ohm lines: 2026-11-26)
         "U500", "U850", "T850", "C850", "C851", "C515", "C516", "L501", "L502", "U520", "C535", "C536", "L521", "L522", "U840", "C835",
         # the receive baseband, with its DAC and regulators
         "U860", "U870", "U910", "U930", "U300", "U240",
         # the detectors' clamps on their lines; the carrier's clock buffer away from the comparators' inputs
         "D1000", "D1010", "D350", "U615",
         # the VCXO and its control: away from the two switchers, where the annealer put the integrator's switch
         "Y610", "U630", "U620", "U638", "U635",
         # the input protection and the two switchers on their hand anchors (the annealer does not move them, and must
         # not move another chip onto them: the translator took the FMC eFuse's place, 18 mm from its 12 V pins)
         "U200", "U320", "U330", "U350",
         # the four status LEDs in their row at the edge (2026-11-27: left to the placer, which pulls a two-pin part
         # toward the pin it serves, three of the four had left the row, one 3 mm up the board and one 6 mm along it)
         "D1211", "D1212", "D1213", "D1214", "D1215", "D1216", "D1217", "U1210",
         "R1212", "R1213", "R1215", "R1216", "R1217", "R840",
         # chips whose own parts are placed by hand round them (CELLS): the chip stays where its cell is
         "U340", "U931", "U1201", "U210", "U220", "U230", "U250", "U260", "U270", "U280", "U290",
         "Y690"} | set(CMP_Y) | set(DET_Y) | {a for a, _ in TX_ARRAYS}

# The cells placed by hand (gen/board.py cells): chip -> {ref: (the pad that faces what it serves, the direction the
# part's other pad points, the part's centre from the chip's in mm, its face)}.
# A baseband amplifier (THS4541, outputs west on pins 9 and 1, inputs east on 6 and 4, pins 9 and 6 on the pin-40
# side): on the top, the outputs' 22 ohm at the west end, the inputs' 200 ohm at the east end, a feedback resistor
# along each long side with its unfitted capacitor's place beyond it, the taps beside the output pins; on the back,
# under the chip, the two bypass capacitors at the supply pin's via and the common-mode pin's 100 ohm and 100 nF.
def _arm(b, taps_n, taps_s):
    # The 3 x 3 mm THS4541 (2026-12-24), turned round so that its outputs look at the comparators: its feedback pins stand beside its inputs, so each feedback
    # resistor and its capacitor stand above and below the chip's input side, and the supply's two capacitors at the supply pins on the top.
    cell = {
        "R%d" % (b + 5): ("1", -1, 0, -3.1, -1.0),       # OUT+ through 22 ohm, toward the comparators
        "R%d" % (b + 6): ("1", -1, 0, -3.1, +1.0),       # OUT-
        "R%d" % b: ("2", +1, 0, +3.1, -1.0),             # the demodulator's + leg into IN-
        "R%d" % (b + 1): ("2", +1, 0, +3.1, +1.0),       # its - leg into IN+
        "R%d" % (b + 2): ("2", +1, 0, +2.1, -2.25),      # feedback: this pad at the chip's FB+ (OUT+ inside), the other over IN-'s resistor
        "R%d" % (b + 3): ("2", +1, 0, +2.1, +2.25),      # feedback, FB- to IN+
        "C%d" % b: ("2", +1, 0, +2.1, -3.22),            # the narrow setting's places, unfitted
        "C%d" % (b + 1): ("2", +1, 0, +2.1, +3.22),
        "C%d" % (b + 4): ("1", +1, 0, 0.0, -2.62),       # 100 nF at the Vs+ pins
        "C%d" % (b + 5): ("1", +1, 0, 0.0, -3.58),       # 10 nF beside it
        "C%d" % (b + 3): ("1", +1, 0, -0.85, 0.0, "B"),  # 100 nF at Vocm
        "R%d" % (b + 4): ("2", +1, 0, -0.85, +1.15, "B"),  # 1 kohm from the mid-point into Vocm
    }
    # the unfitted capacitor across the demodulator's pair (a place for a low-pass): on the back, its two pads on the
    # pair's two vias 4.4 mm east of the chip (DEM["x_amp_via"]), its HI pad south
    cell["C%d" % (b + 2)] = ("1", 0, -1, +4.4, 0.0, "B")
    # PD through 10 kohm from the comparators' rail: on the back under the row
    cell["R%d" % (b + 9)] = ("1", 0, -1, +0.65, +2.5, "B")
    for k, ref in enumerate(taps_n):
        cell[ref] = ("1", 0, -1, -1.6 - 1.15 * k, -2.75)
    for k, ref in enumerate(taps_s):
        cell[ref] = ("1", 0, +1, -1.6 - 1.15 * k, +2.75)
    return cell


# A comparator (TLV3801, IN+ / VCC / VCC / OUT+ down its east side, OUT- / GND / VEE / IN- down its west): the bypass
# capacitor on the back 3 mm east of the supply pins, past their via; the threshold's 100 ohm on the top 3 mm west of
# IN-, and its capacitor on the back under that resistor, one via between them. A detector's comparator has a second
# bypass capacitor, for its -2.5 V, on the back beside the threshold's.
def _cmp(r_th, c_th, c_vcc, c_vee=None):
    # Turned a quarter (2026-11-27): the output end west, IN+ (the threshold) and IN- (the signal) at the east end,
    # the supply's two pins in the middle of the north side, ground's in the middle of the south. Everything of
    # the threshold and the supply is on the back, so that the top east of the chip is the signal's alone (the
    # amplifier's output runs along the column there, gen/fastpath.py arms()): the bypass capacitor under the chip,
    # its supply pad under the supply pins (a via on those two pads); the threshold's 100 ohm and its capacitor
    # under and just east of IN+, which has a via in its pad. A detector's comparator has its -2.5 V capacitor on
    # the back west of the first.
    # (2026-11-27: as first placed the capacitor's ground pad was under the supply's via, 21 shorts on
    # build/routeP1: the placer turned a back-side part's y direction over. That is mended in gen/board.py cells().)
    cell = {c_vcc: ("1", 0, +1, 0.0, -0.45, "B"), r_th: ("2", +1, 0, +2.0, -1.1, "B"), c_th: ("1", +1, 0, +2.0, -0.05, "B")}
    if c_vee:
        cell[c_vee] = ("1", 0, +1, -1.1, +0.45, "B")
    return cell


# A switcher (TPS62933F, RT / EN / VIN / GND down its west side, FB / SS / BST / SW down its east): the 100 nF input
# capacitor at VIN and GND, the 10 uF west of it; the bootstrap capacitor across BST and SW at the pins; the
# inductor 2 mm east of SW; the two output capacitors below the inductor, their ground pads back toward the chip's
# ground pin; the feedback divider and the frequency resistor above the chip, the soft-start capacitor beside them.
# (2026-11-26: placed by the generic rule, the inductor was 11 to 13 mm from the switch pin and the input capacitor
# 7 to 10 mm from VIN on every board routed until then.)
# (U330's 10 uF stands the other way up, its ground pad north: the DAC U620 is south-west of it. Its supply pad is
# still level with VIN.)
# The 100 nF is TI's (data sheet 12.1 and 12.2: "as close as possible to VIN and GND pins, which is key to EMI
# reduction"; their layout stands it on end against the chip's west side): on end, its supply pad level with VIN (pin
# 3, 0.25 mm below the chip's centre), its ground pad below, past GND (pin 4), its courtyard against the chip's (0.50
# mm of board between its pad and the pins' ends). The 10 uF on end west of it, its supply pad level with VIN, the
# courtyards touching. (Until 2026-12-09 the 100 nF stood above the 10 uF, its supply pad 2.7 mm from VIN and its
# ground pad 3.7 mm from GND, and the 10 uF stood where the 100 nF is now: Prompt 69.)
# (the courtyards' boxes as the placer reads them, their outlines' width included: the chip's 1.365 mm, the 0402's
# on end 0.505, the 1206's on end 1.195)
BUCK_HF_X = -(1.365 + 0.505 + 0.01)
BUCK_BULK_X = BUCK_HF_X - 0.505 - 1.195 - 0.01


def _buck(n, bulk_up=False):
    u = -1 if bulk_up else +1
    return {
        "C3%d1" % n: ("1", 0, +1, BUCK_HF_X, +0.25 + 0.48),     # 100 nF on end: VIN pad level with pin 3, GND pad down
        "C3%d0" % n: ("1", 0, u, BUCK_BULK_X, +0.25 + u * 1.475),  # 10 uF on end west of it, VIN pad level with pin 3
        "C3%d2" % n: ("1", 0, +1, +1.95, +0.28),         # bootstrap: BST pad up, SW pad down, both at their pins
        "L3%d0" % n: ("1", +1, 0, +4.9, +1.9),
        "C3%d3" % n: ("1", -1, 0, +4.9, +5.6),           # the output capacitors, rail pads east under the inductor's
        "C3%d4" % n: ("1", -1, 0, +4.9, +8.1),
        "R3%d1" % n: ("1", 0, -1, +0.75, -2.5),          # FB to ground, straight up from pin 8
        "R3%d0" % n: ("2", 0, -1, -0.35, -2.5),           # the output to FB
        "R3%d4" % n: ("1", 0, -1, -1.5, -2.6),          # RT
        "C3%d5" % n: ("1", 0, -1, +1.95, -1.9),          # soft start
    }


CELLS = {"U320": _buck(2), "U330": _buck(3, bulk_up=True),
         # The transmit synthesizer (MAX2871, turned 180: NF, TUNE, RSET, BF and REG down its west side). Their parts in
         # one column just past its fan-out's vias, the tune line's capacitor and the loop filter's last resistor on
         # the top level with the TUNE pin (the high-impedance end stays 2.6 mm long; the charge pump's low-impedance
         # end runs round the chip from its east side), the three others on the back under them. (2026-11-27: placed
         # by the generic rule they stood 6 to 8 mm out, past the expander that then stood 2.9 mm from this chip.)
         "U520": {"C528": ("1", -1, 0, -5.4, -1.6), "C533": ("1", -1, 0, -5.4, -0.55), "R525": ("2", -1, 0, -5.4, +0.5),
                  # the loop filter's 820 ohm and 6.8 nF in the same column, below the 2 kohm, their pads on the
                  # charge pump's net and on the filter's node in line with it (2026-11-27: left to the placer, the
                  # 6.8 nF stood 7 mm from the 820 ohm among other parts' ground vias, and its node was the one
                  # net of build/trialY2 that no rip-up could join)
                  "R524": ("2", -1, 0, -5.4, +1.55), "C532": ("1", -1, 0, -5.4, +2.6),
                  "R523": ("1", -1, 0, -5.4, +0.5, "B"), "C529": ("1", -1, 0, -5.4, +1.55, "B"),
                  "C530": ("1", -1, 0, -5.4, +2.6, "B"),
                  # two of its 100 nF, for the supply pins at its north-west corner (17, and 14 to 16 round it), above
                  # those on the back (one had been pushed off to the reference switch, 9 mm away)
                  "C523": ("1", -1, 0, -5.4, -0.55, "B"), "C524": ("1", -1, 0, -5.4, -1.6, "B"),
                  # the RF output stage's 100 nF (pin 10) on the back at that pin and at the chokes' supply via
                  # (rev B: left to the placer it stood 6 mm off under the modulator's baseband resistors, its
                  # supply pad walled in by their ground vias: build/diagB1)
                  "C522": ("1", 0, +1, +2.4, -3.0, "B"),
                  # ... and the VCO's and output stage's pins 14 to 16 (left to the placer one of their 100 nF took the
                  # walled-in place C522 had left, build/diagB2): on the back just north of those pins
                  "C525": ("1", +1, 0, -1.25, -3.0, "B"),
                  # pin 17's 100 nF where the generic rule used to put it, beside the column on the back
                  "C526": ("1", -1, 0, -5.72, -2.94, "B"),
                  # the reference's coupling capacitor on the back just south of the REF_IN pin (29), its far pad
                  # toward the reference switch (6.0 mm away when the placer chose)
                  "C534": ("2", -1, 0, 0.0, +3.1, "B")},
         # The receive synthesizer: the same cell turned half round with the chip (rotation 0: NF, TUNE, RSET, BF and
         # REG up its east side). (2026-11-27, Prompt 41: the VCXO stood there, the loop filter's 2 kohm was by the
         # charge pump's pin and the tuning node ran 17 mm under the chip, its 160 pF 5.3 mm from the pin; the VCXO
         # is 1.3 mm further east now.)
         "U500": {"C508": ("1", +1, 0, +5.4, +1.6), "C513": ("1", +1, 0, +5.4, +0.55), "R505": ("2", +1, 0, +5.4, -0.5),
                  "R504": ("2", +1, 0, +5.4, -1.55), "C512": ("1", +1, 0, +5.4, -2.6),
                  "R503": ("1", +1, 0, +5.4, -0.5, "B"), "C509": ("1", +1, 0, +5.4, -1.55, "B"),
                  "C510": ("1", +1, 0, +5.4, -2.6, "B"),
                  "C503": ("1", +1, 0, +5.4, +0.55, "B"), "C504": ("1", +1, 0, +5.4, +1.6, "B")},
         # The modulator's baseband pins (ADL5375: BBIP 21 and BBIN 22 in the middle of its north side, BBQP 10 and
         # BBQN 9 of its south, 0.5 mm apart, ground pins either side), each with its divider's 174 ohm, its 124 ohm
         # to ground and the trim's 909 ohm. Mirror images about the chip's centre line, the + pin's parts east and
         # the - pin's west, so each pin's node is the same on both polarities:
         #   north (I): the three in one row on the top, 1.05 mm apart, their pads on the pin's node toward the chip:
         #     the node is the pin, 0.7 mm of track and a row of three pads;
         #   south (Q): the 174 ohm on the top at the pin; the 124 and the 909 on the back under the row's end, one
         #     via from the node for both. (The row's second place on the - side falls 0.02 mm inside the transmit
         #     synthesizer's courtyard and its third on that chip's output inductor.)
         # (2026-11-27: hung at the pins and left to the placer, R731, BBQN's 124 ohm, stood 5 mm from its pin and
         # R730 4.3 mm; BBIN's node was 11.2 mm of copper and BBIP's 4.3, BBQN's 10.9 and BBQP's 2.8.) The supply
         # pin beside BBIN (24, the north row's west end) leaves by the chip's corner to a via in the pocket there,
         # and its 100 pF is on the back at that via, under the chip's corner.
         "U740": {"R708": ("2", 0, -1, +0.55, -3.67), "R709": ("1", 0, -1, +1.60, -3.67), "R712": ("2", 0, -1, +2.65, -3.67),
                  "R710": ("2", 0, -1, -0.55, -3.67), "R711": ("1", 0, -1, -1.60, -3.67), "R713": ("2", 0, -1, -2.65, -3.67),
                  "R728": ("2", 0, +1, +0.55, +3.67), "R730": ("2", 0, +1, -0.55, +3.67),
                  # (1.2 and not 1.5 mm out: at 1.5 the - side's pad stood where the synthesizer's output inductor's
                  # supply pad has its only place for a via, and that pad and pin 10 were cut off: build/diagV13)
                  "R729": ("1", 0, +1, +1.2, +4.38, "B"), "R731": ("1", 0, +1, -1.2, +4.38, "B"),
                  "R732": ("2", +1, 0, +2.68, +2.85, "B"), "R733": ("2", -1, 0, -2.68, +2.85, "B"),
                  "C742": ("1", +1, 0, -1.355, -2.05, "B")},
         # the receive detector's 100 pF on the back just past its supply pin's vias (it stood 6 mm away on two
         # placements running: the board's edge is 3 mm south of this chip and its RF parts are on the other sides)
         "U840": {"C843": ("1", +1, 0, +4.15, -0.25, "B")},
         # the DC jack's input capacitor between its diode and its fuse, on the top (on the back under the jack it was
         # walled in by the jack's own slots)
         "U350": {"C350": ("1", 0, +1, -0.35, +5.2),
                  # (Prompt 63) its limit resistor and dV/dt capacitor on the back east of it, under the strip
                  # that carries the jack's label
                  "R352": ("1", 0, -1, +3.25, -1.4, "B"), "C353": ("1", 0, +1, +3.25, +1.2, "B")},
         # the jack's TVS on the back, under and just south of the series diode, its cathode (JACK_IN) west toward
         # the diode's own JACK_IN pad and the eFuse
         # rev B, Prompt 54: the jack's diode and its TVS both on the back under the jack, so that the top below the
         # jack is clear for its label (11-15 V, 3 A, needed only for the antennas' DC); the TVS just south of the
         # diode, its cathode (JACK_IN) west as the diode's is
         # (Prompt 63: south-west of the diode, which stands on end now west of the fan header's pins)
         "D350": {"D351": ("1", -1, 0, -4.4, +2.4, "B")},
         # the fan's eFuse (Prompt 63), all on the back with it: DVDT's, ILM's and ITIMER's parts in a column east of
         # its east pins (7, 9, 10 north to south on the back), the enable's pull-up west at pin 1, and south of the
         # IN and OUT bars their 1 uF and the Schottky, the OUT loop short as the sheet asks (tps25947.txt L3914).
         # (Left to the placer, the small parts went to the top and the Schottky 9 mm away: build/fanP1.)
         "U1400": {"C1400": ("1", +1, 0, +2.7, -1.25, "B"), "R1401": ("1", +1, 0, +2.7, 0.0, "B"),
                   "C1401": ("1", +1, 0, +2.7, +1.25, "B"), "R1400": ("2", -1, 0, -2.7, +0.7, "B"),
                   # the tachometer's pull-up south of the enable's, both from 3V3_D (no room by the header: its
                   # pins' and the DC jack's leave 1.3 mm between them); west of pins 2 and 3 is the OVLO pin's
                   # ground via (build/fanR3: with the pull-up there, the fills could not reach that pin)
                   "R1402": ("2", -1, 0, -2.8, +2.0, "B"),
                   "C1402": ("1", 0, +1, -0.8, +3.5, "B"), "C1403": ("1", 0, +1, +1.0, +3.5, "B"),
                   "D1400": ("1", 0, +1, +3.2, +4.6, "B")},
         # the identity EEPROM on the back (Prompt 54) with its own four parts beside its pins, also on the back: 3P3VAUX's
         # 100 nF at pin 8, the write-protect pull-down at pin 7, the address resistors at pins 1 and 2
         # the self-test switch's V2 pull-down on the top just south-west of pin 3, where it stood on the clean boards
         # (build/fp11: placed on the back, it took the RF fan-out via's room, 0.17 mm from it)
         "U780": {"R781": ("1", 0, +1, -1.5, +2.2)},
         # (since 2026-12-09, by the board's edge: pins 5 to 8 south at +2.48, pin 8 at x -1.9, pin 7 at -0.64; pins 1 and
         # 2 north at -1.9 and -0.64. No room north of the chip, so the address resistors and the 100 nF stand in a
         # column west of it, each turned to face its pin, and the write-protect pull-down south of pin 7)
         # (the SOIC-8's box is +-2.745 x +-3.745 turned, an 0402's +-0.955 x +-0.505: 0.05 mm between)
         "U101": {"R102": ("2", -1, 0, -3.75, -2.5, "B"), "R103": ("2", -1, 0, -3.75, -1.1, "B"),
                  "C101": ("1", -1, 0, -3.75, +2.1, "B"), "R104": ("1", +1, 0, +1.2, +4.3, "B")},
         # the demodulator's four 22 ohm, each 0.56 mm off its pair's axis and 1.7 mm past its pin
         "U850": {"R867": ("1", +1, 0, +3.38, +0.56), "R868": ("1", +1, 0, +3.38, -0.56),
                  "R877": ("1", -1, 0, -3.38, +0.56), "R878": ("1", -1, 0, -3.38, -0.56),
                  # rev A's REVB R2 (2026-12-02): the 100 pF of supply pins 13 and 24 on the top beside them, 1.4 and
                  # 1.4 mm (on the back past the paddle's vias they were 2.9 and 3.3 mm): pin 13's north-west of it
                  # between the chip and the Q resistors, pin 24's south-east of it beside the RF input's 1.5 pF
                  "C854": ("1", 0, -1, -3.1, -2.1), "C856": ("1", 0, +1, +1.8, +3.5)},
         # the transmit detector's 100 pF on the top east of its supply pin 7, 1.3 mm (it stood 3.9 mm away on the
         # back; R2)
         "U790": {"C793": ("1", 0, +1, +2.2, +0.4)},
         "U860": _arm(860, ["R951"], ["R953"]),
         "U870": _arm(870, ["R955", "R635"], ["R957", "R636"])}
for _i in range(9):
    CELLS["U%d" % (900 + _i)] = _cmp("R%d" % (900 + 2 * _i), "C%d" % (900 + 2 * _i), "C%d" % (901 + 2 * _i))
# D+2's comparators (gen/blocks2.py front_end, refs from b), turned 90 as the window comparators: OUT- and OUT+ at
# the west end (pins 1 and 8), IN- and IN+ at the east end (4 and 5), the supply pins 6 and 7 between OUT+ and IN+ on
# the north side. On the back as _cmp: the two bypass capacitors; then a column just east of the chip, from IN+'s
# via south: the hysteresis's 100 ohm (b+7, IN+ at its west pad), the threshold's 100 nF (b+2) and its 100 ohm
# (b+3), their three threshold pads together at the column's east side. On the top just north of the chip, the
# hysteresis's 3k3 (b+8) from OUT+ (its west pad) to IN+ (its east pad).
def _cmp2(b):
    return {"C%d" % b: ("1", 0, +1, 0.0, -0.45, "B"), "C%d" % (b + 1): ("1", 0, +1, -1.1, +0.45, "B"),
            "R%d" % (b + 7): ("2", +1, 0, +2.0, -1.1, "B"),
            "C%d" % (b + 2): ("1", -1, 0, +2.0, -0.05, "B"),
            "R%d" % (b + 3): ("2", -1, 0, +2.0, +1.0, "B"),
            "R%d" % (b + 8): ("2", -1, 0, 0.0, -2.35, "F")}      # (0.29 mm clear of the chip's courtyard)


CMP2 = ["U%d" % _b for _b in [1000 + 10 * _k for _k in range(7)] + [650]]       # (gen/fastpath.py arms(), ties())
for _u in CMP2:
    CELLS[_u] = _cmp2(int(_u[1:]))

# Two-pin parts that stand at a named chip pin whatever the model's order says (gen/board.py place_two):
# ref -> (chip, pin, the part's pad that faces the chip).
#  - The transmit drive's sixteen 68 ohm resistors at the modulator's baseband pins, with the dividers: each of the
#    FPGA's eight LVDS pairs then runs the board as a pair and ends in its own resistors, and the joined nodes are a
#    few millimetres long. At the connector, as first placed, the joined nodes ran 64 to 104 mm from a 27 ohm source
#    into the divider's 300 ohm: an unterminated line that rings (sim/tx_line.py).
HANG = {}
# (rev B) each output driver's 2 ohm at its output pins (left to the placer two of the four stood at their jacks,
# 14 mm of thin track from the driver). (D+2: six; their rail has its own regulator, U1160, and its parts)
for _k in range(6):
    HANG["R%d" % (1102 + 10 * _k)] = ("U%d" % (1101 + 10 * _k), "5", "1", 0.0)
# (Nothing hangs now: the modulator's 28 resistors are all placed by hand, in CELLS["U740"].)

# The sixteen 68.1 ohm of the transmit drive, in CELLS["U740"]: each FPGA pair's + leg's resistor on the top and its
# - leg's on the back at the same place, so the pair's two legs, laid side by side (gen/copper.py, partner()), end
# together; four pairs in a column 1.5 mm apart, the pads on the joined nodes toward the modulator. The I pairs'
# column 5.3 mm west of the chip, where the lines arrive from the connector (the inverter U795 that stood there is
# 3 mm south); the Q pairs' column 4.8 mm east, past the south row and its two back parts (west of the chip on that
# side are the LO's parts and the synthesizer). Each joined node is then a bus down its column's inner side and
# 4 to 6 mm to its 174 ohm: short against a 300 ps edge (40 ps). (Until 2026-11-27 these hung at the pins and the
# placer put them where it could: a pair's two resistors 2.5 to 5.6 mm apart, the - legs' on the far side of the
# chip from their own 174 ohm.)
# 1.5 mm from pair to pair down a column (at 1.05 mm, pad against pad, a pair's two vias and the track round the
# first of them had 0.5 mm: one leg's pad of sixteen was walled in by its neighbours' on build/diagV17).
# The pairs down a column in the order their pins have along the connector (COSTASLINK_SPLIT=1, an experiment of
# Prompt 39): pairs 2, 3, 0, 1 from the pin-1 edge, on both axes (the connector has I2 at H28/H29, I3 at G27/G28, I0 at
# G24/G25, I1 at D23/D24; Q2 at H31/H32, Q3 at G30/G31, Q0 at D26/D27, Q1 at C26/C27). All four pairs of an axis join
# one node through equal resistors, so their order is free; in the order 0, 1, 2, 3 the outer two lines of each axis
# cross the inner two on their way.
# (2026-11-27, Prompt 41: the sixteen are four arrays at the end of the transmit bus, ARRAYS above; the dividers stay
# here, and the joined nodes reach their 174 ohm through a via in its pad.)


# The RF chains, laid in a straight line in signal order (CLAUDE_PCB.md section 5: "run each signal path through its
# chips in the order the schematic draws it"; rev A's lesson that a part placed by a generic rule strands its line).
# Each chain: a start point, a direction (+1 along +X, -1 along -X), and its items in order:
#   ("s", ref, pin_in, pin_out)   in the line: pin_in at the cursor, the cursor moves past pin_out
#   ("p", ref, pin_on_line, side)  a shunt at the node: standing off the line, its pad at the line, side +1 = +Y
#   ("g", mm)                      a gap of line before the next item
CHAINS = {
    "rx": dict(start=(L0 - (LG.PAD_LEN + LG.TAPER + LG.STUB) - 0.3, 62.5), dir=-1, items=[
        ("p", "L1350", "1", -1), ("s", "C1350", "1", "2"), ("p", "R801", "2", -1), ("p", "L811", "1", -1),
        ("g", 0.4), ("s", "U810", "2", "8"), ("p", "L810", "1", -1),
        ("c", "C810", "1", "L810", "2"), ("g", 0.3), ("s", "C813", "1", "2"), ("g", 0.4),
        ("s", "U820", "5", "14"), ("g", 0.4), ("s", "C822", "1", "2"), ("p", "L831", "1", -1), ("g", 0.4),
        ("s", "U830", "2", "8"), ("p", "L830", "1", -1),
        ("c", "C830", "1", "L830", "2"), ("g", 0.3), ("s", "C833", "1", "2"), ("p", "R835", "1", +1)]),
    # one transmit chain, from the jack back to the modulator (2026-11-26: it had been two, the modulator by the
    # connector and the power amplifier by the jack, 45 mm of 5.8 GHz line between them, 2.3 dB in
    # sim/aslaid/chains.py); the baseband runs the distance instead
    "tx": dict(start=(L0 - (LG.PAD_LEN + LG.TAPER + LG.STUB) - 0.3, 6.0), dir=-1, items=[
        ("p", "L1300", "1", -1), ("s", "C1300", "2", "1"), ("g", 0.6), ("p", "R775", "1", +1),
        ("s", "C773", "2", "1"), ("g", 0.3), ("p", "L770", "1", -1), ("c", "C770", "1", "L770", "2"),
        ("p", "C775", "1", +1), ("s", "U770", "RF-OUT & VDD", "RF-IN"), ("p", "C774", "1", +1), ("g", 0.3),
        ("s", "C763", "2", "1"), ("g", 0.3), ("p", "L760", "1", -1), ("c", "C760", "1", "L760", "2"),
        ("s", "U760", "8", "2"), ("p", "L761", "1", +1), ("g", 0.4), ("s", "C752", "2", "1"), ("g", 0.4),
        ("s", "U750", "14", "5"), ("g", 0.4), ("s", "C745", "2", "1"), ("g", 0.4), ("s", "U740", "16", "3")]),
}


# ---- D+2 (Prompt 83): the band. Everything above east of CUT moves east by BAND as one block ----
def _box(r):
    x0, y0, x1, y1 = r
    if x0 >= CUT:
        return (x0 + BAND, y0, x1 + BAND, y1)
    if x1 >= CUT:                                       # a lane across the cut stretches with the board
        return (x0, y0, x1 + BAND, y1)
    return r


if BAND:
    for _r, (_x, _y, _rot, _side) in list(A.items()):
        A[_r] = (bx(_x), _y, _rot, _side)
    for _ch in CHAINS.values():
        _ch["start"] = (bx(_ch["start"][0]), _ch["start"][1])
    KEEP[:] = [_box(_k) for _k in KEEP]
    TX_LANE[:] = [_box(_k) for _k in TX_LANE]
    DEM_LANE[:] = [_box(_k) for _k in DEM_LANE]
    FIDUCIALS_B[:] = [(bx(_x), _y) for _x, _y in FIDUCIALS_B]
    for _n, _pts in TXBUS["node_path"].items():
        TXBUS["node_path"][_n] = [(bx(_x), _y) for _x, _y in _pts]
    DEM["x_via"] = {_k: bx(_v) for _k, _v in DEM["x_via"].items()}
    DEM["x_jog"] = tuple(bx(_v) for _v in DEM["x_jog"])
    LO_TX["x_turn"] = bx(LO_TX["x_turn"])
    # the transmit nodes' lines run the band's length on In2 and In5, 1.5 to 2.4 mm and 11.8 to 12.35 mm from the
    # edge: no part's via there (the arrays' lane, TX_LANE, ended at the cut)
    KEEP += [(62.7, 0.9, CUT + BAND + 12.0, 2.9), (62.7, 11.2, CUT + BAND + 10.0, 12.9)]

# ---- D+2's jacks and circuits (final coordinates) ----
# Thirteen vertical jacks, JACK_PITCH apart in the two rows (Prompt 12's torque wrench; DESIGN_NOTES.md 8, 9):
# the inputs on the pin-40 row, the outputs on the pin-1 row. The latency path's four outputs (OUT0 to OUT3, LA06 and
# LA10) and two inputs (IN0, IN1, LA17 and LA18, the detectors' places and fast paths) nearest the connector; the
# 1 pps (IN2) and IN3 in the old third column's place and REF OUT's vertical place, east of the band.
JX = [JX0 + k * JACK_PITCH for k in range(7)]                  # 38 ... 134
# IN2 (the 1 pps) and IN3 in a third row, along the receive side's edge south of the demodulator's lines (build/d2r2,
# the first full route of D+2: placed east of the band, in the old third column's place and in the 6.7 mm gap beside
# it, their parts crowded the telemetry ADC U1220; three of their 24.9 ohm resistors were spilled 15 to 124 mm from
# their pins, one of IN3's link FETs stood under U1220's north pins, and eight nets came out in pieces round them).
# Between the outputs' row and the lines (In2, y 55.5 to 57.9) a jack is under 16 mm from an output's; here the
# jacks' courtyards fit between the lines' lane (to y 58.5) and the edge, and each front end stands west of its jack,
# the signal running east to west: the 24.9 ohm pair and the termination's FET by the jack, then the clamp, then the
# comparator, whose pair leaves west for the connector.
JX2, JY2 = [87.0, 110.0], 63.6
JACK_AT = {"J1000": (JX[0], JY0), "J1010": (JX[1], JY0), "J1040": (JX[2], JY0), "J1050": (JX[3], JY0),
           "J1060": (JX[4], JY0), "J1020": (JX2[0], JY2), "J1030": (JX2[1], JY2),
           "J1100": (JX[0], JY1), "J1110": (JX[1], JY1), "J1120": (JX[2], JY1), "J1130": (JX[3], JY1),
           "J1140": (JX[4], JY1), "J1150": (JX[5], JY1)}
for _r, (_x, _y) in JACK_AT.items():
    A[_r] = (_x, _y, 0, "F")
A["J650"] = (L - SMA_PIN_IN, 20.0, 0, "F")
A["J670"] = (L - SMA_PIN_IN, 48.5, 0, "F")
# each output's translator and driver in the row between the jacks' rows (rev B's places for OUT0 and OUT1; the old
# third column's, moved with the block, for OUT5; under their jacks for OUT2 to OUT4, in the band)
OUT_AT = {0: (35.6, 39.6, 30.7), 1: (44.5, 48.4, 30.5), 2: (66.4, 70.3, 30.5), 3: (82.4, 86.3, 30.5),
          4: (98.4, 102.3, 30.5), 5: (61.0 + BAND, 64.9 + BAND, 30.5)}
for _k, (_xt, _xd, _y) in OUT_AT.items():
    A["U%d" % (1100 + 10 * _k)] = (_xt, _y, 0, "F")
    A["U%d" % (1101 + 10 * _k)] = (_xd, _y, 0, "F")
# A third standoff for the overhang (Prompt 85: 91.5 mm of board past the carrier's edge was held only at the far
# end). H7, in the one place on the placed and planned board (build/d2f1) where its keep-out fits with no part to
# move and no planned line within 3.2 mm: south of OUT4's and OUT5's jacks, 39 mm east of the FMC's holes and 60 mm
# west of the far pair. Its free patch was x 102.75 to 106.0, y 48.5 to 52.5; the hole is at its middle.
HOLES_OVER.append((104.5, 50.5))
# the outputs' 5 V regulator in the band's open strip on the receive side
A["U1160"] = (92.0, 47.0, 0, "F")
# IN0 and IN1: the comparators in DET_Y's places (above); their clamps by them, rev B's U406 gone from (28.6, 34)
A["D1000"] = (30.4, 32.6, 0, "F")
A["D1010"] = (30.4, 27.4, 0, "F")
A["U1001"] = (47.4, 64.2, 0, "F")                     # their thresholds' op-amp, where detector A's stood
# IN2 to IN6: each comparator near its own jack; the 50 ohm line is the short run, the LVDS pair the long one
# Each tile (gen/blocks2.py front_end) north of its jack (a jack's courtyard is 9.6 mm square: the gaps between
# them are 6.4 mm): the comparator turned so that its pair leaves west toward the connector and its inputs face east;
# the clamp at IN-, east of it; the termination's FET in the gap east of the jack, at the second 24.9 ohm's foot; the
# links' two FETs on the back of the gap between the pair's jacks.
for _k, _x in ((4, JX[2]), (5, JX[3]), (6, JX[4])):
    A["U%d" % (1000 + 10 * _k)] = (_x, 15.6, 90, "F")
    A["D%d" % (1000 + 10 * _k)] = (_x + 3.6, 15.6, 90, "F")
    A["Q%d" % (1000 + 10 * _k)] = (_x + 7.8, 19.8, 0, "F")
A["Q1041"] = (JX[2] + 7.8, 19.8, 0, "B")
A["Q1042"] = (JX[2] + 7.8, 23.6, 0, "B")
# IN2 and IN3 (the third row): from the jack west, its 24.9 ohm to the TAP on the jack's line (the 50 ohm run
# straight) with the termination's FET above it, then the clamp, then the comparator (its 3k3 above it and its
# threshold's parts under it on the back); the links' two FETs on the back under IN2's FET and 24.9 ohm. West of
# IN2's comparator is H3's keep-out (to x 68.47); east of IN3's jack the receive LO's parts begin at x 118.
for _r, _xj in (("1020", JX2[0]), ("1030", JX2[1])):
    A["U" + _r] = (_xj - 16.6, JY2, 90, "F")
    A["D" + _r] = (_xj - 13.0, JY2, 90, "F")
    A["Q" + _r] = (_xj - 7.1, JY2 - 3.1, 0, "F")
    A["R" + _r] = (_xj - 6.8, JY2, 0, "F")
# (IN2's comparator 0.3 mm east of the rule, 2026-12-16: its pair's two vias stand 1.0 mm west of its output pins
# (gen/fastpath.py inputs()), and at the rule's place they fell in H3's standoff foot. At 0.5 mm the placer set the
# chip back 0.2 mm, under the 0.3 mm it reports, while its cell kept the anchor, and the threshold's via in the chip's
# pad met C1020's pad on the back.)
A["U1020"] = (JX2[0] - 16.3, JY2, 90, "F")
A["Q1021"] = (JX2[0] - 7.1, JY2 - 3.1, 0, "B")
A["Q1022"] = (JX2[0] - 7.1, JY2 + 0.8, 0, "B")
# their thresholds' op-amp between the third expander and the outputs' regulator, north of the demodulator's lines
A["U1021"] = (84.2, 47.0, 0, "F")
# IN2 to IN6's LVDS pairs, laid as pairs by gen/fastpath.py inputs() after the 50 ohm lines and before any fan-out
# (2026-12-16: left to the router, their twenty legs ran apart, 0 % coupled and up to 9 mm different, one 31 mm beside
# SCLK at 0.10 mm). Each from a pair of vias 1.0 mm west of its comparator's pins 1 and 8 to a via in each of its FMC
# pads; the comparator, its FMC pads P and N. The centre lines are planned by tools/plan_input_pairs.py on the board as
# it stands when they are laid (gen/input_pairs.json).
INPUT_PAIRS = {2: ("U1020", "H19", "H20"), 3: ("U1030", "G18", "G19"), 4: ("U1040", "G33", "G34"),
               5: ("U1050", "H34", "H35"), 6: ("U1060", "H37", "H38")}
# Each on In2 (between ground planes In1 and In3) but IN5, on In5: the stack's mirror of In2 (the same 0.12 mm legs
# 0.20 mm apart are 100 ohm there, between In4's supplies and ground In6). IN4, IN5 and IN6 must all pass x 60 mm,
# where TXI_J comes down In2 from the north edge to y 12.3 and the I/O expander U1201 and the jacks stand below it: two
# pairs fit on In2 there (IN6 under TXI_J, IN4 between U1201 and the jacks), and IN5, which must lie between them,
# went 17 mm round. On In5 TXQ_J runs east at y 12, north of the comparators, and leaves the way free.
INPUT_PAIR_LAYER = {2: "In2.Cu", 3: "In2.Cu", 4: "In2.Cu", 5: "In5.Cu", 6: "In2.Cu"}
# IN0's and IN1's feet: by their 24.9 ohm pairs (the cells of D1000 and D1010, below); the links' two in the gap
# between their jacks, on the back
A["Q1010"] = (28.25, 22.0, 0, "B")       # (on the top it stood in IN1's corridor from its jack: gen/board.py rf_corridors)
A["Q1000"] = (34.5, 29.25, 0, "B")
A["Q1001"] = (45.6, 18.2, 0, "B")
A["Q1002"] = (46.4, 25.8, 0, "B")
# the thresholds' op-amps of IN0, IN1 and IN4 to IN6 in the band's strip between the transmit nodes' two lanes (their
# lines are levels; IN2's and IN3's, U1021, by their jacks: above)
A["U1041"] = (JX[2] + 8.0, 7.0, 0, "F")
A["U1061"] = (JX[4] - 8.0, 7.0, 0, "F")
# the third expander (the select address, the terminations, the links) in the band, toward the jacks' feet
A["U1202"] = (76.5, 47.0, 0, "F")
# REF IN: the comparator in its squarer's place (moved with the block, above), the clamp on its line west of it, the
# termination's FET and the threshold's op-amp on the back under it; the receiver on the back by the reference
# switch it feeds (the long run is the LVDS pair)
# (3.3 mm west of the squarer's place: the placer's box of the edge jack begins at 157.25, and the clamp and the
# comparator stand west of it with 0.25 mm between courtyards)
A["U650"] = (bx(103.9), 19.5, 90, "F")
A["D650"] = (bx(107.2), 19.5, 90, "F")
A["Q650"] = (bx(108.0), 24.0, 0, "B")
A["U652"] = (bx(99.4), 16.0, 0, "B")
A["U651"] = (61.0, 19.5, 0, "B")

# The clock buffer (CDCLVD1204, turned half round on 2026-11-27: its two inputs then face the free strip along the
# board's edge and the corner beside it, its outputs the connector, and nothing of it faces the 2.5 V regulator, under
# whose thermal vias the placer had put its input capacitors). In the strip, two rows: at the pins the two 100 ohm ends
# of the lines, each across its input and the VAC_REF pin beside it; beyond them the two 10 nF the lines arrive at and
# VAC_REF's 100 nF. The supply pin between the two groups keeps its via (x 46.35, 0.4 mm from either pad).
# (2026-11-27, Prompt 41: the buffer is on the back by the connector now; its five parts are left to the placer, which
# hangs each at the pin it serves, until this cell is drawn again for that face.)
# each clock driver's 68.1 ohm at its output pin, the line leaving west
CELLS["U665"] = {"R6400": ("1", -1, 0, -2.48, +0.65, "B")}
CELLS["U615"] = {"R6410": ("1", -1, 0, -2.48, -0.65)}
# The converter's analog side (AD9251, turned 90: its analog pins 49 to 64 down its west side, the clock pins at the
# west end of its south row). West of the pins on the top: the reference's 100 nF, the common-mode pin's 100 nF and the
# bias pin's 10 kohm in one column 1 mm from the pins, each in line with its pin; the reference's 1 uF on the back
# under its 100 nF, one via for both. The oscillator is on the back under the chip's south-west corner, at the clock
# pins, so the clock keeps to the back and the two inputs to the top; the chip select's translator is 12 mm away.
# (2026-11-27: the translator and the oscillator were anchored against the west row, and the three reference parts
# stood 6.3 to 6.5 mm out beyond them: tools/pin_distance.py.) The south row's supply pin's 100 nF is on the back
# under the chip, between that row and the paddle.
# Each input's 1.5 pF across its two pins, in the same column. The clock: the oscillator's output pad is under the
# chip's corner; its series capacitor stands on the top beside that pad (one via) with its other pad 1.9 mm from CLK+;
# CLK-'s capacitor to ground is on the back under the pin. The output driver's four supply pins (10, 19, 28, 37) each
# have their 100 nF on the back under the chip, between the pin's row and the paddle.
CELLS["U910"] = {"C961": ("1", -1, 0, -6.7, -1.0), "C962": ("1", -1, 0, -6.7, +0.05), "R950": ("1", -1, 0, -6.7, +1.1),
                 "C959": ("1", -1, 0, -6.7, -1.0, "B"),
                 "C963": ("1", 0, +1, -6.7, -2.55), "C964": ("1", 0, -1, -6.7, +2.65),
                 "C691": ("2", -1, 0, -6.25, +4.6), "C692": ("1", 0, -1, -3.25, +4.45, "B"),
                 # each input leg's 124 ohm to ground west of its pair's via, on the top, its input pad at the via
                 "R956": ("1", -1, 0, -8.8, -3.45), "R958": ("1", -1, 0, -8.8, -1.65),
                 "R952": ("1", -1, 0, -8.8, +1.75), "R954": ("1", -1, 0, -8.8, +3.55),
                 # the analog supply's 100 nF for pins 49, 50 and 53, 54 on the back under the top column (left to
                 # the placer one of them stood where an input pair's via comes down)
                 "C950": ("1", -1, 0, -6.7, -3.75, "B"), "C951": ("1", -1, 0, -6.7, -2.1, "B"),
                 "C954": ("1", +1, 0, +0.75, +3.6, "B"), "C955": ("1", 0, +1, +3.6, +2.75, "B"),
                 "C956": ("1", 0, +1, +3.6, -1.75, "B"), "C957": ("1", +1, 0, +1.75, -3.6, "B")}
# The -2.5 V charge pump (LM27761, 2 MHz: VIN, GND, CPOUT, VOUT down its west side; FB, EN, C1-, C1+ up its east). The
# transmit bus passes to its north-west on the back, so nothing of it stands on that side. The flying capacitor across
# pins 8 and 7, east; the pump's output capacitor south of the chip, its ground pad at the paddle's edge; the divider's
# lower resistor at pin 5. On the back, under the chip: the input capacitor under pin 1, the output capacitor under pin
# 4, the divider's upper resistor under pin 5. (2026-11-27: left to the placer, the flying capacitor stood 3.7 mm from
# the chip and the pump's output capacitor 6.8 mm, under the threshold DAC, whose own reference capacitor stood here.)
CELLS["U340"] = {"C341": ("1", 0, +1, +2.1, -0.5), "R341": ("1", 0, +1, +2.1, +1.5), "C342": ("1", +1, 0, -0.55, +2.25),
                 "C343": ("1", +1, 0, -0.9, +1.0, "B"), "R340": ("1", +1, 0, +1.65, +1.0, "B"),
                 "C340": ("1", +1, 0, -0.2, -0.75, "B")}
# the second threshold DAC's reference capacitor at its pin (1, the west side's top)
CELLS["U931"] = {"C935": ("1", -1, 0, -3.3, -0.75)}
# the port expander's bypass capacitor and its reset's pull-up in the strip north of it, at its supply pins (14 to 16)
# and beside its reset pin (1)
CELLS["U1201"] = {"C1203": ("1", +1, 0, -0.25, -2.7), "R1200": ("2", -1, 0, -2.3, -2.7)}
# ---- the regulators, each with its own parts tight round it (rev B, DESIGN_NOTES.md 19) ----
# Left to the placer, which keeps a two-pin part out of every chip's fan-out band, the regulators' own parts stood
# 4 to 9 mm from them: an output capacitor 9.2 mm from a 1 A regulator, a feedback divider spread over 10 mm.
#
# A TPS7A94 (WSON-10, turned 0: IN, IN, EN, PG, FB down its west side; OUT, OUT, SNS, NR, GND up its east):
#   top:  the input's 10 uF west of the input pins, its input pad in line with them and its ground pad north of
#         that (the enable, power-good and feedback pins below keep their vias' places: with the ground pad west of
#         pin 3 the enable was walled in, build/diagP3); the enable's pull-up under it; an output 10 uF east of the
#         output pins; the noise-reduction capacitor east of its pin;
#   back: the bead under the input capacitor (one via between their pads); the second output 10 uF under the
#         first; the noise-reduction resistor under its capacitor; the feedback divider under the chip's south edge.
def _ldo94(n, enable=True):
    cell = {"C2%d0" % n: ("1", 0, -1, -3.75, -1.7), "C2%d5" % n: ("1", 0, -1, +3.3, -1.6),
            "C2%d2" % n: ("1", +1, 0, +4.0, +1.2),
            "FB2%d" % n: ("2", 0, -1, -3.75, -1.4, "B"), "C2%d6" % n: ("1", 0, -1, +3.3, -1.6, "B"),
            "R2%d2" % n: ("1", +1, 0, +3.7, +1.2, "B"),
            "R2%d4" % n: ("1", -1, 0, -2.3, +1.9, "B"), "R2%d3" % n: ("2", +1, 0, -0.3, +1.9, "B")}
    if enable:
        # the enable's pull-up on the back: on the top it stood in front of the power-good pin (4, between the
        # enable and the feedback pins), which then had no way out (build/diagB1)
        cell["R2%d1" % n] = ("2", -1, 0, -3.75, +0.75, "B")
    return cell


# A TPS7A20 (SOT-23-5, turned 0: IN, GND, EN down its west side; OUT at its north-east): both capacitors on the back
# under the chip, the input's under the input pin and the output's under the output pin. turned=True is the same
# cell for the chip turned a quarter (OUT at its north-west, IN at its south-west).
def _ldo20(n, turned=False):
    if turned:
        return {"C2%d0" % n: ("1", +1, 0, -0.5, +1.6, "B"), "C2%d1" % n: ("1", +1, 0, -0.4, -1.2, "B")}
    return {"C2%d0" % n: ("1", 0, +1, -1.6, -0.5, "B"), "C2%d1" % n: ("1", 0, +1, +1.2, -0.4, "B")}


for _n in (2, 3, 4):
    CELLS["U2%d0" % _n] = _ldo94(_n)
CELLS["U250"] = _ldo94(5, enable=False)          # its enable is the carrier's VADJ (gen/blocks.py), no pull-up
for _n in (6, 8, 9):
    CELLS["U2%d0" % _n] = _ldo20(_n)
CELLS["U270"] = _ldo20(7, turned=True)
# The ADC's 1.8 V regulator (TPS7A2018, SOT-23-5; OUT is pin 5, its north-east corner): its 2.2 uF output capacitor on
# the top just east of that pin (north is the 3.3 V regulator U260), the rail's pad toward it. Left to the generic rule it went on the back, and the two
# pads' escape lanes, one over the other, were taken by the router for a join that no via made (build/routeB4: the
# capacitor was off the rail and only KiCad's DRC saw it).
CELLS["U310"] = {"C312": ("1", +1, 0, +3.65, -0.95)}
# The PA's 8 V regulator (TPS7A4700, VQFN-20: OUT at its north-west corner, pins 1, 3 and 20; IN at its north-east,
# 15 and 16; NR and EN down its east side): an output 22 uF west of pins 1 and 3 and one north of pin 20; the
# input's 10 uF north of pin 16 with its bead under it on the back; the noise-reduction capacitor and the enable's
# pull-down at their pins.
CELLS["U210"] = {"C212": ("1", 0, +1, -4.75, -0.4), "C213": ("1", -1, 0, -2.6, -4.4),
                 "C210": ("1", +1, 0, +2.5, -4.3), "FB21": ("2", +1, 0, +2.5, -4.3, "B"),
                 "C211": ("1", +1, 0, +4.3, -0.65), "R211": ("1", +1, 0, +4.3, +0.45)}
# A detector input's end: the jack's 50 ohm line runs the board and ends here, at the comparators, in its two
# 24.9 ohm (0805, 0.4 W) on the back under the clamp diode; the 100 ohm to the comparators beside them. (Left to the
# placer the first 24.9 ohm stood at the jack and the divider's node ran 13 to 19 mm unterminated to the rest.)
#   the two 24.9 ohm side by side under the diode, the jack's pad of the first and the ground pad of the second
#   north, their divider pads south; the 100 ohm to the comparators just south of those, its other pad west.
for _d, _b in (("D1000", 1000), ("D1010", 1010)):
    CELLS[_d] = {"R%d" % _b: ("1", 0, +1, +1.05, -1.4, "B"), "R%d" % (_b + 1): ("1", 0, -1, -1.05, -1.4, "B"),
                 "R%d" % (_b + 2): ("1", -1, 0, 0.0, +1.05, "B")}
# The reference switch's output resistor (on the back with it), its switch-side pad toward the switch: the switch's
# output then reaches it on the back without crossing the line that leaves the resistor's other pad. (2026-11-27: the
# placer had it the other way up, and the switch's output pin was walled in on the back by that line: build/routeP3.)
CELLS["U660"] = {"R661": ("1", 0, -1, +1.85, -2.61, "B"),
                 # the select's pull-down where gen/fastpath.py ties() lays its line (left to the placer it was pushed
                 # 2 mm south when another part took its place: build/fp2, rev B)
                 "R660": ("1", +1, 0, +3.63, +0.85, "B")}
# the chip-select decoder's bypass capacitor on the back just north of its supply pin (16, the east column's top): the
# place under the pin is the transmit regulator's input capacitor's, and left to the placer it went 6 mm away
CELLS["U402"] = {"C403": ("1", 0, -1, +3.1, -3.5, "B")}


# ---------------------------------------------------------------------------------------------------------------
# Rev C (docs/REVC_PLAN.md section 7): rev B's board is kept, and a tongue grows from its front edge between the two
# antenna jacks. tools/revc_eco.py and tools/revc_place.py read what follows; gen/board.py does not.
TONGUE_X = L + 45.0                                     # the tongue's end
TONGUE_Y = (13.5, 55.0)                                 # clear of a torque wrench (7.5 mm) at J1300, y 6, and J1350, y 62.5
OUTLINE = [(0.0, 0.0), (L, 0.0), (L, TONGUE_Y[0]), (TONGUE_X, TONGUE_Y[0]), (TONGUE_X, TONGUE_Y[1]), (L, TONGUE_Y[1]),
           (L, W), (0.0, W)]
VOIDS = [(L, 0.0, TONGUE_X, TONGUE_Y[0]), (L, TONGUE_Y[1], TONGUE_X, W)]      # inside the outline's box, but no board
HOLES_TONGUE = [(TONGUE_X - 20.0, 17.0), (TONGUE_X - 20.0, 51.5)]     # for two feet: a cable's pull stays off the FMC connector
REVC_RIP = {"TX_INH", "REF_RX", "ADC_DCO_N", "REF_TX_SRC", "TCXO_OUT", "REFIN_SQ", "REF_SEL",
             "CS_SYN_RX_N", "CS_SYN_TX_N", "CS_VCXO_N", "CS_DAC_N", "MISO_M", "CS_A0", "CMP_EN"}      # slow lines whose old vias shut in the select decoder's pins; CMP_EN runs under the clock pair's end                                   # nets laid again whole
REVC_GND_CUT = (132.4, 44.9, 133.7, 47.7)               # two stitching vias beside R611, whose pads both need a way out now; C1224 and C1225 keep their own via
REVC_INJ_CUT = (156.0, 30.0, 157.5, 37.6)               # ST_LINE's copper where the injection switch goes
# where the transmit/receive switch's 50 ohm lines run on the tongue's top: no part there but their own
REVC_KEEP = [(TONGUE_X - 14.7, 19.3, TONGUE_X - 4.0, 21.2), (TONGUE_X - 14.7, 47.3, TONGUE_X - 4.0, 49.2),
             (TONGUE_X - 14.7, 19.3, TONGUE_X - 12.8, 49.2)]
# the station rail's pour under the tongue, on the supplies' layer
REVC_POURS = [("rail pour 3V3_ST", "3V3_ST", "In4.Cu", [(168.6, 29.6), (174.6, 29.6), (174.6, 25.2), (183.5, 25.2), (183.5, 20.6),
               (193.0, 20.6), (193.0, 32.0), (186.0, 32.0), (186.0, 37.0), (193.0, 37.0), (193.0, 54.0), (183.0, 54.0), (183.0, 43.0),
               (168.6, 43.0)], 1600),
              ("rail pour 3V3_TONE", "3V3_TONE", "In4.Cu", [(195.0, 22.0), (211.5, 22.0), (211.5, 47.0), (195.0, 47.0)], 1601)]
# the long pair to GBTCLK0: where its centre line begins under the blocks C1524, C1525 and ends beside the connector's D04, D05
REVC_PAIR_ENDS = ((179.3, 40.3), (8.4, 54.55))
