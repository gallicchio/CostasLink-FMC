"""The end-launch SMA's land and launch, in one place for the footprint (tools/make_endlaunch_fp.py), the copper
(gen/copper.launches) and the field solve (sim/launch/endlaunch.py).

Amphenol RF 132322 (LCSC C42394535; datasheets/rf/end_launch/amphenol_132322_C42394535.pdf, read 2026-11-26): an SMA
jack that clamps the board's edge, its 0.76 mm pin lying 3.81 mm onto a pad; 50 ohm, DC-18 GHz, VSWR 1.3 max; made for
a 1.57 mm board (slot 1.73: JLCPCB's 1.6 mm +-10 % reaches 1.76, so the board's thickness is a note on the order).

Frame: the board's edge on the y axis at x = 0, the board at x < 0, the connector's body at x > 0. Millimetres.
"""
# the maker's recommended layout
PAD_W, PAD_LEN = 1.50, 4.25            # the centre pad, from the edge
GPAD_W, GPAD_LEN, GPAD_X0 = 1.50, 3.95, 0.30    # the ground pads, top and bottom, from 0.30 mm in
PITCH = 2.77                           # centre to ground pad (5.54 between the bottom pair)
PIN_D, PIN_LEN = 0.76, 3.81
FLANGE = 6.35
BODY_LEN = 9.52                        # behind the flange's face

# the launch (sim/launch/endlaunch.py decides these)
GAP_PAD = PITCH - (PAD_W + GPAD_W) / 2  # 1.27 mm: the top pour's gap beside the centre pad (the layout's)
TAPER = 1.0                            # from the pad's 1.50 mm to the line's 0.30 mm, and from 1.27 to 0.25 mm of gap
VOID_LAYERS = ("In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu")   # voided under the pad: its reference is then B.Cu's pour
# (sim/launch/el_*.log, S11 at 5.8 GHz / worst at 4.9-6.0 GHz: In1-In2 -12.6 / -12.3 dB; In1-In3 -15.3 / -14.8;
# all four -15.6 / -15.1, the only one through 15 dB; In1-In3 with a 4 mm void -15.5 / -14.9)
VOID_W, VOID_LEN = 3.0, PAD_LEN
GND_VIAS_X = (0.9, 2.1, 3.3)           # down each ground pad, distance from the edge
STUB = 0.3                             # the 0.30 mm line's start beyond the taper, for the router to meet
