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
L = float(os.environ.get("COSTASLINK_L", "120"))   # the board's length: 76.5 of the standard and 43.5 over the carrier's edge (provisional:
                            # TO_FETCH 1, the ZCU102's clearances)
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
JX0 = 33.6                                  # the vertical jacks' first column
EDGE_PITCH = 14.25

# The connector's pad field, on the top face as well: kept for the vias that take each line down to its pad
CONN_CLEAR_X = 13.9
# and the connector's two unplated locating holes (FMC_FACTS.md 4: u, v = 8.9, 7.31 and 11.95, 61.69)
KEEP = [(3.2, 8.3, CONN_CLEAR_X, 60.3)] + [(x - 1.7, y - 1.7, x + 1.7, y + 1.7) for x, y in (std(8.9, 7.31), std(11.95, 61.69))]

# anchors: ref -> (x, y, rotation in degrees, side). Rotation is KiCad's (counter-clockwise on screen).
A = {
    # ---- the connector ----
    "J101": (CONN[0], CONN[1], 0, "B"),
    # ---- the challenge leg: nine comparators east of their LA pairs (LA00-LA08, Y 42-53) ----
    "U900": (16.5, 54.5, 0, "F"), "U901": (16.5, 50.5, 0, "F"), "U902": (21.0, 52.5, 0, "F"),
    "U903": (21.0, 48.5, 0, "F"), "U904": (16.5, 46.5, 0, "F"), "U905": (21.0, 44.5, 0, "F"),
    "U906": (25.5, 46.5, 0, "F"), "U907": (16.5, 42.5, 0, "F"), "U908": (25.5, 50.5, 0, "F"),
    "U930": (30.0, 49.0, 0, "F"), "U300": (25.5, 57.5, 0, "F"),
    "U640": (17.0, 61.0, 0, "F"),                       # the carrier's clock buffer, at CLK0 (Y 54-55)
    # ---- the triggers, east of LA09/LA10 (Y 41-42.5) ----
    "U1100": (16.0, 38.5, 0, "F"), "U1101": (20.0, 38.5, 0, "F"),
    "U1110": (16.0, 35.5, 0, "F"), "U1111": (20.0, 35.5, 0, "F"),
    "U1120": (25.0, 41.0, 0, "F"), "U1121": (29.0, 41.0, 0, "F"),
    "U1130": (25.0, 38.0, 0, "F"), "U1131": (29.0, 38.0, 0, "F"),
    # ---- the detectors, east of LA17/LA18 (Y 31-35) ----
    "U1000": (17.0, 31.5, 0, "F"), "U1001": (17.0, 28.0, 0, "F"), "D1000": (21.5, 30.0, 0, "F"),
    "U1050": (25.0, 32.0, 0, "F"), "U1051": (25.0, 28.5, 0, "F"), "D1050": (29.0, 30.5, 0, "F"),
    "U1002": (22.0, 24.0, 0, "F"), "U1052": (30.0, 24.0, 0, "F"), "U931": (34.0, 30.0, 0, "F"),
    "U340": (36.0, 24.0, 0, "F"),
    # The vertical jacks, JACK_PITCH apart so that a torque wrench fits between two cables, in two rows so that every
    # one has an open side and can be reached without taking a neighbour off (Jason, Prompt 12). The detectors and
    # triggers as near the connector as that allows; REF OUT beyond them. REF IN and 1 PPS are on the front edge
    # (Prompt 10: they have no latency to save).
    # (x0 34.2: 0.8 mm west of the first plan, so the receive synthesizer above the demodulator clears J1120's 9.2 mm
    # courtyard; J670 stays at x 83, 16.8 mm on)
    "J1000": (JX0, 26.5, 0, "F"), "J1050": (JX0 + JACK_PITCH, 26.5, 0, "F"), "J1130": (JX0 + 2 * JACK_PITCH, 26.5, 0, "F"),
    "J1100": (JX0, 26.5 + JACK_PITCH, 0, "F"), "J1110": (JX0 + JACK_PITCH, 26.5 + JACK_PITCH, 0, "F"),
    "J1120": (JX0 + 2 * JACK_PITCH, 26.5 + JACK_PITCH, 0, "F"),
    "J670": (83.0, 24.0, 0, "F"),
    # the front edge, EDGE_PITCH apart: TX ANT, REF IN, the DC jack, 1 PPS IN, RX ANT
    "J650": (L - SMA_PIN_IN, 20.0, 0, "F"), "J680": (L - SMA_PIN_IN, 48.5, 0, "F"),
    # ---- the transmit chain: the drive network east of LA22-LA29 (Y 19-31), the modulator, out to the far end ----
    "U740": (23.0, 16.0, 0, "F"), "U932": (18.0, 21.0, 0, "F"), "U795": (30.0, 20.0, 0, "F"),
    # the transmit synthesizer above the modulator, output A facing down: the pair runs north of the FMC hole at
    # (65.5, 6.7) and turns east into the LO pins (swapped in the circuit: no crossing)
    "U520": (70.5, 14.0, 180, "F"),
    "C536": (69.7, 8.4, 90, "F"), "C535": (70.84, 8.4, 90, "F"), "L522": (68.9, 10.2, 0, "F"), "L521": (72.0, 10.2, 180, "F"), "U270": (40.0, 3.0, 0, "F"),
    "Y600": (45.0, 9.0, 0, "F"),
    "U750": (34.0, 16.0, 0, "F"), "U760": (44.0, 16.0, 0, "F"),
    "U770": (96.0, 6.0, 0, "F"), "U210": (82.0, 14.0, 0, "F"),
    "U780": (106.0, 18.0, 0, "F"), "U790": (106.0, 24.0, 0, "F"),
    "J1300": (L, 6.0, 0, "F"), "U1301": (L - 16.0, 14.0, 0, "F"),
    # ---- the receive chain, from the far end back to the arms beside the comparators ----
    "J1350": (L, 62.5, 0, "F"), "U1351": (L - 16.0, 54.0, 0, "F"),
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
    # the detector tap on the free side of the line, toward the edge: resistor, block, the detector
    "C835": (81.26, 66.0, 90, "F"), "U840": (77.5, 66.0, 0, "F"),
    "U860": (37.0, 62.0, 0, "F"), "U870": (37.0, 52.0, 0, "F"),
    # the receive synthesizer beside the demodulator, its output A facing the LO pins (the pair swapped in the circuit,
    # gen/blocks2.synth: no crossing); its pull-ups at the pins and its blocks in the two lines
    "U500": (74.0, 47.25, 0, "F"), "U260": (64.0, 47.5, 0, "F"),
    "L501": (72.2, 51.0, 0, "F"), "L502": (75.8, 51.0, 180, "F"),
    "C515": (73.43, 52.7, 270, "F"), "C516": (74.57, 52.7, 270, "F"),
    # the VCXO's control (DAC, op-amp, the two switches) and the open-drain buffer where the demodulator was: all slow
    "Y610": (66.0, 57.6, 0, "F"), "U620": (48.0, 60.0, 0, "F"), "U630": (54.0, 56.5, 0, "F"),
    "U635": (57.5, 61.5, 0, "F"), "U638": (59.5, 55.5, 0, "F"),
    # ---- the slow lines' translators and decoder, the identity EEPROM, the expanders: the pin-40 end ----
    "U400": (30.0, 60.0, 0, "F"), "U401": (35.0, 45.0, 0, "F"), "U402": (34.0, 36.0, 90, "F"),
    "U403": (36.0, 18.0, 0, "F"), "U405": (31.0, 44.5, 0, "F"), "U406": (31.0, 34.0, 0, "F"),
    "U407": (60.0, 45.0, 0, "F"),
    "U101": (17.0, 6.0, 90, "F"), "U1205": (22.0, 6.0, 0, "F"), "U1200": (26.0, 3.0, 0, "F"),
    "U1201": (26.0, 9.0, 0, "F"), "U200": (16.0, 13.0, 0, "F"),
    "U1210": (53.0, 64.0, 0, "F"),
    "D1211": (60.0, 66.5, 90, "F"), "D1212": (62.0, 66.5, 90, "F"), "D1213": (64.0, 66.5, 90, "F"),
    "D1214": (66.0, 66.5, 90, "F"),
    # ---- the fast ADC, its clock; telemetry ----
    "U910": (78.0, 36.0, 0, "F"), "Y690": (84.0, 42.0, 0, "F"), "U310": (84.0, 30.0, 0, "F"),
    "U1220": (81.5, 45.5, 0, "F"), "U280": (84.0, 48.0, 0, "F"), "U290": (43.0, 34.5, 0, "F"),
    # ---- REF IN's squarer, the reference switch, REF OUT's buffer, 1 pps in ----
    "U650": (104.0, 24.0, 0, "F"), "U660": (58.0, 16.0, 0, "F"), "U670": (76.0, 26.0, 0, "F"), "U680": (104.0, 46.0, 0, "F"),
    # ---- power over the carrier's edge ----
    "J350": (L - 6.5, 34.25, 180, "F"), "U350": (106.0, 34.0, 0, "F"), "D350": (110.0, 42.0, 0, "F"),
    "U320": (96.0, 28.0, 0, "F"), "U330": (96.0, 42.0, 0, "F"),
    # the low-noise LDOs beside their loads (point of load): only the switchers' buses cross the board
    "U220": (81.0, 53.5, 0, "F"),      # 5V0_RX: its loads are the demodulator and the receive chain, x 72-100 "U230": (40.0, 21.5, 0, "F"), "U240": (44.0, 51.0, 0, "F"),
    "U250": (28.0, 20.5, 0, "F"),
}
# the parts that stay where their anchor puts them
FIXED = {"J101", "J1350", "J1300", "J350", "J1000", "J1050", "J1100", "J1110", "J1120", "J1130", "J650", "J670",
         "J680",
         # the receive end and its LO, placed part by part (an anchored passive is otherwise only a first guess, and the
         # legalizer moved these out of the chips' fan-out bands, stranding the 50 ohm lines: 2026-11-26)
         "U500", "U850", "T850", "C850", "C851", "C515", "C516", "L501", "L502", "U520", "C535", "C536", "L521", "L522", "U840", "C835"}

# The RF chains, laid in a straight line in signal order (CLAUDE_PCB.md section 5: "run each signal path through its
# chips in the order the schematic draws it"; rev A's lesson that a part placed by a generic rule strands its line).
# Each chain: a start point, a direction (+1 along +X, -1 along -X), and its items in order:
#   ("s", ref, pin_in, pin_out)   in the line: pin_in at the cursor, the cursor moves past pin_out
#   ("p", ref, pin_on_line, side)  a shunt at the node: standing off the line, its pad at the line, side +1 = +Y
#   ("g", mm)                      a gap of line before the next item
CHAINS = {
    "rx": dict(start=(L - (LG.PAD_LEN + LG.TAPER + LG.STUB) - 0.3, 62.5), dir=-1, items=[
        ("p", "L1350", "1", -1), ("s", "C1350", "1", "2"), ("p", "R801", "2", -1), ("p", "L811", "1", -1),
        ("g", 0.4), ("s", "U810", "2", "8"), ("p", "L810", "1", -1),
        ("c", "C810", "1", "L810", "2"), ("g", 0.3), ("s", "C813", "1", "2"), ("g", 0.4),
        ("s", "U820", "5", "14"), ("g", 0.4), ("s", "C822", "1", "2"), ("p", "L831", "1", -1), ("g", 0.4),
        ("s", "U830", "2", "8"), ("p", "L830", "1", -1),
        ("c", "C830", "1", "L830", "2"), ("g", 0.3), ("s", "C833", "1", "2"), ("p", "R835", "1", +1)]),
    # one transmit chain, from the jack back to the modulator (2026-11-26: it had been two, the modulator by the
    # connector and the power amplifier by the jack, 45 mm of 5.8 GHz line between them, 2.3 dB in
    # sim/aslaid/chains.py); the baseband runs the distance instead
    "tx": dict(start=(L - (LG.PAD_LEN + LG.TAPER + LG.STUB) - 0.3, 6.0), dir=-1, items=[
        ("p", "L1300", "1", -1), ("s", "C1300", "2", "1"), ("g", 0.6), ("p", "R775", "1", +1),
        ("s", "C773", "2", "1"), ("g", 0.3), ("p", "L770", "1", -1), ("c", "C770", "1", "L770", "2"),
        ("p", "C775", "1", +1), ("s", "U770", "RF-OUT & VDD", "RF-IN"), ("p", "C774", "1", +1), ("g", 0.3),
        ("s", "C763", "2", "1"), ("g", 0.3), ("p", "L760", "1", -1), ("c", "C760", "1", "L760", "2"),
        ("s", "U760", "8", "2"), ("p", "L761", "1", +1), ("g", 0.4), ("s", "C752", "2", "1"), ("g", 0.4),
        ("s", "U750", "14", "5"), ("g", 0.4), ("s", "C745", "2", "1"), ("g", 0.4), ("s", "U740", "16", "3")]),
}


# A longer board (COSTASLINK_L): everything east of the connector strip stretches in proportion; what is placed from
# the front edge (the jacks at L - ...) moves with L already
STRETCH_FROM = 28.0
if L != L0:
    k = (L - STRETCH_FROM - 15.0) / (L0 - STRETCH_FROM - 15.0)

    def _sx(x):
        if x <= STRETCH_FROM or x >= L - 15.0:
            return x
        return STRETCH_FROM + (x - STRETCH_FROM) * k
    for _r, (_x, _y, _rot, _side) in list(A.items()):
        if _x < L0 - 15.0:
            A[_r] = (_sx(_x), _y, _rot, _side)
    for _ch in CHAINS.values():
        if _ch.get("start") and _ch["start"][0] < L0 - 15.0:
            _ch["start"] = (_sx(_ch["start"][0]), _ch["start"][1])
