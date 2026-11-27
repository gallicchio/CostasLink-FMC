#!/usr/bin/env python3
"""The two legs of each differential pair on a routed board: copper length, vias and the difference between them.

    python3 tools/pair_skew.py [board.kicad_pcb]

The FPGA's eight transmit pairs (each leg a line of its own to its 68.1 ohm at the modulator), the comparators' LVDS
pairs, the demodulator's baseband pairs, the amplifiers' and the drive network's. Nothing in the FPGA can take out a
difference between the two legs of one pair (its delay taps move a pair whole), so this is a gate: exit status 1 if a
pair of two-pad nets differs by more than its limit (LIMIT_PS, LIMIT_LVDS_PS). 7.1 ps/mm (stripline, er 4.5). A net of more than two pads is
shown with its whole copper (a node's size, not a path's length) and not gated.
"""
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))

if "--inside" not in sys.argv:
    import subprocess
    import kienv
    r = subprocess.run(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:], cwd=ROOT, text=True,
                       capture_output=True)
    sys.stdout.write("\n".join(ln for ln in r.stdout.splitlines() if ln.strip() and "Font '" not in ln) + "\n")
    if r.returncode not in (0, 1):
        sys.stderr.write(r.stderr[-2000:])
    sys.exit(r.returncode)

import pcbnew                                                           # noqa: E402
import board_info as BI                                                 # noqa: E402

PS_MM = 7.1
# A tenth of the driver's 0.3 ns edge: the pair's crossing moves by half the difference, 15 ps, and the common mode
# steps by a tenth of the swing for that long. (Laid together and ending on resistors at the same place on opposite
# faces, the + leg still comes out 2 to 4 mm the longer on every pair: it is the second laid and takes the outside
# of each bend. Lengthening the - leg to match would add that to the path.)
LIMIT_PS = 30.0
# The comparators' pairs: the TLV3801 has OUT+ at the end of one side and OUT- at the end of the other, 2 mm apart
# across the package, and stands with one side toward the connector, so the far side's leg goes round the chip's end:
# 2 to 5 mm that the near leg does not have. Taking it out would mean lengthening the near leg, which is delay on the
# path the board exists to shorten; the difference moves the pair's crossing by half of itself and is a fixed offset
# of each comparator, calibrated with its threshold.
LIMIT_LVDS_PS = 40.0


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    board = pcbnew.LoadBoard(os.path.abspath(args[0]) if args else BI.PCB)
    to = pcbnew.ToMM
    L, V, pads = {}, {}, {}
    for t in board.GetTracks():
        n = t.GetNetname()
        if t.GetClass() == "PCB_VIA":
            V[n] = V.get(n, 0) + 1
        else:
            a, e = t.GetStart(), t.GetEnd()
            L[n] = L.get(n, 0.0) + math.hypot(to(e.x - a.x), to(e.y - a.y))
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname():
                pads[p.GetNetname()] = pads.get(p.GetNetname(), 0) + 1
    fams = [
        ("the FPGA's transmit pairs, connector to their 68.1 ohm", [("TX%s%d_P" % (a, k), "TX%s%d_N" % (a, k)) for a in "IQ" for k in range(4)], LIMIT_PS),
        ("the comparators' LVDS pairs to the connector", [(n, n[:-2] + "_N") for n in sorted(pads) if re.match(r"^([IQ]W\d|SGN_[IQ]|DET_[AB])_P$", n)], LIMIT_LVDS_PS),
        ("the demodulator's baseband pairs", [("DEM_IHI", "DEM_ILO"), ("DEM_QHI", "DEM_QLO")], LIMIT_PS),
        ("the amplifiers' outputs and their resistors' (nodes)", [("I_AMPP", "I_AMPN"), ("Q_AMPP", "Q_AMPN"), ("I_OUTP", "I_OUTN"), ("Q_OUTP", "Q_OUTN")], LIMIT_PS),
        ("the drive network's joined nodes and the modulator's pins (nodes)", [("TXI_JP", "TXI_JN"), ("TXQ_JP", "TXQ_JN"), ("BBIP", "BBIN"), ("BBQP", "BBQN")], LIMIT_PS),
    ]
    bad = 0
    for name, pairs, limit in fams:
        print("%s (limit %d ps)" % (name, limit))
        for p, n in pairs:
            if p not in L or n not in L:
                print("   %-8s / %-8s not both laid" % (p, n))
                continue
            d = (L[p] - L[n]) * PS_MM
            two = pads.get(p, 0) == 2 and pads.get(n, 0) == 2
            over = two and abs(d) > limit
            bad += over
            print("   %-8s %6.1f mm %d vias   %-8s %6.1f mm %d vias   %+6.1f mm  %+4.0f ps%s" % (
                p, L[p], V.get(p, 0), n, L[n], V.get(n, 0), L[p] - L[n], d,
                "   OVER %d ps" % limit if over else "" if two else "   (a node)"))
    print("pair_skew: %d pairs of two-pad nets over their limit" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
