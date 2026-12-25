"""The board's copper layers and what each is for, in one place (the router, the copper, the board, the release).

Eight layers since 2026-11-26, on JLCPCB's JLC08161H-7628 (docs/research/JLC_8LAYER_STACK.md): the same 0.2104 mm of 7628
under the top copper as the six-layer board, so the 50 ohm lines' width, the relief windows and every model of the top
layer stand; 0.2 mm cores and 0.2104 mm prepregs between the rest.

    F.Cu    parts, the 50 ohm lines, short routes
    In1.Cu  ground (the 50 ohm lines' reference)
    In2.Cu  signals, a stripline between two grounds: the latency lines
    In3.Cu  ground
    In4.Cu  the supplies: the three switcher buses and every rail
    In5.Cu  signals, between the supplies and a ground
    In6.Cu  ground
    B.Cu    parts, short routes

Why eight (DESIGN_NOTES.md 17.3): on six, the two inner signal layers were 0.2 mm from each other and 0.4 mm from
their planes, and the rails shared them (27 % of the routed length, 35 % of its area). COSTASLINK_LAYERS=6 builds the
six-layer board as it was (F, In1 ground, In2 and In3 signals with the rails on In3, In4 ground, B).
"""
import os

N = int(os.environ.get("COSTASLINK_LAYERS", "8"))
if N == 8:
    NAME = "JLC08161H-7628"
    ROUTE = ["F.Cu", "In2.Cu", "B.Cu", "In5.Cu", "In4.Cu"]      # the router's layers, by its index
    GROUND = ["In1.Cu", "In3.Cu", "In6.Cu"]                      # solid ground planes
    POWER = 4                                                    # the router's index of the supplies' layer
    FILLS = ["F.Cu", "In2.Cu", "In5.Cu", "In4.Cu", "B.Cu"]       # ground fills where nothing else is
    # each routing layer's cost of a horizontal and of a vertical step: In2 along the board, In5 across it
    DIR_PENALTY = {0: (1.0, 1.0), 1: (1.0, 1.3), 2: (1.3, 1.0), 3: (1.3, 1.0), 4: (1.0, 1.0)}
    LINE_W = 0.15               # a 50 ohm stripline on In2 or In5: 0.2 mm of dielectric to a plane on each side
    # layer costs by what is being routed
    TOP = {0: 1.0, 1: 1.6, 2: 2.0, 3: 1.6, 4: 5.0}               # the 50 ohm fallbacks: the top first
    ANY = {0: 1.3, 1: 1.0, 2: 1.2, 3: 1.0, 4: 5.0}               # signals: off the supplies' layer unless nothing else serves
    # rails: on their own layer, and off it only to reach a pad. (At 2.5 for the two signal layers between planes,
    # the board routed by negotiation on 2026-11-27 had five rails with little or nothing on In4: the 3.3 V logic
    # rail 143 mm on In2 and In5 and 6 mm on In4, the transmit synthesizer's supply 0.52 ohm from its regulator.
    # tools/rail_pours.py widens a rail only where it is on In4.)
    RAILS = {0: 3.0, 1: 9.0, 2: 3.0, 3: 9.0, 4: 1.0}
    # The 50 ohm latency lines: the two striplines, In2 a little the cheaper. (In5 at 2.0, to keep it for the nets
    # that cross them, was tried on 2026-11-27 and was worse: In2 cannot take sixteen legs side by side, the second
    # legs went the long way round, and four pairs of eight came out 41 to 116 ps apart where they are within 28 ps
    # at 1.2: build/diagV21 against build/diagV20.)
    LINES = {0: 2.5, 1: 1.0, 2: 2.5, 3: 1.2, 4: 6.0}
    BUS = {0: 4.0, 1: 3.0, 2: 3.0, 3: 3.0, 4: 1.0}
else:
    NAME = "JLC06161H-7628"
    ROUTE = ["F.Cu", "In2.Cu", "B.Cu", "In3.Cu"]
    GROUND = ["In1.Cu", "In4.Cu"]
    POWER = 3
    FILLS = ["F.Cu", "In2.Cu", "In3.Cu", "B.Cu"]
    DIR_PENALTY = {0: (1.0, 1.0), 1: (1.0, 1.3), 2: (1.3, 1.0), 3: (1.3, 1.0)}
    LINE_W = 0.20               # about 50 ohm on In2: 0.2 mm above In3, 0.4 mm below In1
    TOP = {0: 1.0, 1: 1.6, 2: 2.0, 3: 1.6}
    ANY = {0: 1.3, 1: 1.0, 2: 1.2, 3: 2.0}
    RAILS = {0: 3.0, 1: 2.2, 2: 2.5, 3: 1.0}
    LINES = {0: 2.5, 1: 1.0, 2: 2.5, 3: 3.0}
    BUS = {0: 4.0, 1: 2.5, 2: 3.0, 3: 1.0}
INNER = ["In%d.Cu" % k for k in range(1, N - 1)]                 # every inner layer, top down
COPPER = ["F.Cu"] + INNER + ["B.Cu"]
# The stack-up as JLCPCB presses it, top to bottom: (KiCad's name, kind, mm); docs/research/JLC_8LAYER_STACK.md for eight
# layers, and for six JLCPCB's impedance page. tools/board_facts.py writes it into the board file, so that the Gerber
# job file says the same as the order (until 2026-12-24 it said eight equal dielectrics of 0.186 mm and no finish).
_IN, _OUT = 0.0152, 0.035
_D = ([("prepreg", 0.2104), ("core", 0.2)] * 4)[:7] if N == 8 else [
    ("prepreg", 0.2104), ("core", 0.4), ("prepreg", 0.2028), ("core", 0.4), ("prepreg", 0.2104)]
STACKUP = [(COPPER[0], "copper", _OUT)]
for _k, (_kind, _t) in enumerate(_D):
    STACKUP += [("dielectric %d" % (_k + 1), _kind, _t), (COPPER[_k + 1], "copper", _OUT if _k == len(_D) - 1 else _IN)]
THICKNESS = round(sum(t for _, _, t in STACKUP), 4)              # without the mask: 1.6028 mm on eight layers
ER = {"prepreg": 4.4, "core": 4.6}                               # JLCPCB's impedance page, 7628
FINISH = "ENIG"
