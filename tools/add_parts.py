#!/usr/bin/env python3
"""Six small parts put onto the routed board after its routing, with the copper that joins them (2026-12-24):

    python3 tools/add_parts.py [board.kicad_pcb]      default hardware/CostasLink-FMC.kicad_pcb, in place, in the
                                                      generator's frame (tools/page_fit.py --undo); says so and changes
                                                      nothing when the parts are there already

R632, R633   the zero of the analog carrier loop, in series with C636 and C637 (gen/blocks2.py; sim/lock/analog_loop.py),
             on the back beside those two
             (and three joints of the 3.8 V supplies made whole)
R405, R406   330 ohm in the serial clock and data as they leave the translator U400 (gen/blocks.py io(); sim/slow_lines.py), on the
             back beside it
C208, C207   0.1 uF at the IN pin and 1 uF at the OUT pin of the FMC's eFuse U200 (gen/blocks.py), on the top
Each is a copy of a part of the same size on the same side, with the reference, value and nets the model gives it. The new
copper is data below, at positions read off build/'s picture of the four places; DRC, the parity check and the gates of
tools/final_checks.py judge it. A new route of the board has the parts from the model and does not need this file.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))

if __name__ == "__main__" and "--inside" not in sys.argv:
    import subprocess
    import kienv
    sys.exit(subprocess.call(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:]))

import pcbnew                                                           # noqa: E402
import board_info as BI                                                 # noqa: E402

# reference: (its side, its place, where pad 1 is to lie)
PARTS = {"R632": ("B.Cu", (133.38, 39.25), (133.38, 38.74)),
         "R633": ("B.Cu", (134.80, 35.90), (134.80, 36.41)),
         "R405": ("B.Cu", (26.30, 4.60), (26.30, 4.09)),
         "R406": ("B.Cu", (25.10, 9.20), (25.10, 8.69)),
         "C208": ("F.Cu", (18.18, 10.45), (17.70, 10.45)),
         "C207": ("F.Cu", (17.40, 14.65), (16.625, 14.65))}
PAD_NETS = [("C636", "2", "INT_Z"), ("C637", "2", "INT_ZR"), ("U400", "21", "SCLK_D"), ("U400", "20", "MOSI_D")]
TAKE_UP = [("VC_ANA", "B.Cu", (134.568, 38.312), (134.568, 38.997)),
           ("VMID", "B.Cu", (135.0, 32.7), (135.0, 36.0)),
           ("VMID", "B.Cu", (135.0, 36.0), (135.6, 36.6)),
           ("SCLK", "F.Cu", (24.163, 4.029), (22.0, 4.029)),
           ("SCLK", "In2.Cu", (22.2, 4.1), (22.0, 4.029)),
           ("SCLK", "In2.Cu", (22.2, 4.1), (23.9, 5.8)),
           ("SCLK", "In2.Cu", (23.9, 5.8), (27.4, 5.8)),
           ("MOSI", "F.Cu", (24.163, 4.679), (25.575, 4.679)),
           ("MOSI", "B.Cu", (25.4, 4.8), (25.575, 4.679)),
           ("MOSI", "B.Cu", (25.1, 5.1), (25.4, 4.8)),
           ("MOSI", "B.Cu", (25.1, 10.3), (25.1, 5.1))]
TAKE_UP_VIAS = [("SCLK", (22.0, 4.029)), ("MOSI", (25.575, 4.679))]
TRACKS = [("INT_Z", "B.Cu", [(134.568, 38.312), (133.95, 38.50), (133.38, 38.74)], 0.15),
          ("VC_ANA", "B.Cu", [(133.38, 39.76), (133.90, 39.24), (134.568, 38.997)], 0.15),
          ("INT_ZR", "B.Cu", [(134.80, 36.41), (135.10, 36.60), (135.739, 36.746)], 0.15),
          ("VMID", "B.Cu", [(135.0, 32.7), (135.0, 35.2), (134.80, 35.39)], 0.10),
          ("12P0V", "F.Cu", [(15.45, 9.80), (17.05, 9.80), (17.70, 10.45)], 0.30),
          ("GND", "F.Cu", [(18.66, 10.45), (18.44, 10.30)], 0.30),
          ("12V_BUS", "F.Cu", [(16.0, 14.65), (16.625, 14.65)], 0.40),
          ("GND", "F.Cu", [(18.175, 14.65), (18.40, 13.80)], 0.30)]
# three regulators' input vias met their capacitor's pad by 0.075 mm of copper (tools/etch_check.py): a track across each
TRACKS += [("3V8_IN_A", "B.Cu", [(138.025, 34.05), (138.45, 33.75)], 0.30),
           ("3V8_IN_D", "B.Cu", [(43.525, 21.55), (43.95, 21.25)], 0.30),
           ("3V8_IN_PLL_RX", "B.Cu", [(110.225, 48.45), (110.65, 48.15)], 0.30)]
TRACKS += [("SCLK_D", "F.Cu", [(24.163, 4.029), (22.0, 4.029)], 0.15),
           ("SCLK_D", "B.Cu", [(22.0, 4.029), (25.95, 4.029), (26.30, 4.09)], 0.15),
           ("SCLK", "B.Cu", [(26.30, 5.11), (26.20, 5.80)], 0.15),
           ("SCLK", "In2.Cu", [(26.20, 5.80), (27.40, 5.80)], 0.10),
           ("MOSI_D", "F.Cu", [(24.163, 4.679), (25.575, 4.679)], 0.15),
           ("MOSI_D", "B.Cu", [(25.575, 4.679), (25.40, 4.80), (25.10, 5.10), (25.10, 8.69)], 0.10),
           ("MOSI", "B.Cu", [(25.10, 9.71), (25.10, 10.30)], 0.10)]
VIAS = [("GND", (18.40, 13.80)), ("SCLK_D", (22.0, 4.029)), ("SCLK", (26.20, 5.80)), ("MOSI_D", (25.575, 4.679))]


def main():
    args = [a for a in sys.argv[1:] if a != "--inside"]
    path = args[0] if args else BI.PCB
    b = pcbnew.LoadBoard(path)
    mm, FM = pcbnew.ToMM, pcbnew.FromMM
    if all(b.FindFootprintByReference(r) for r in PARTS):
        print("add_parts: %s are on the board already" % ", ".join(PARTS))
        return 0
    model = json.load(open(os.path.join(ROOT, "build", "board_input.json")))["parts"]

    def net(name):
        n = b.FindNet(name)
        if n is None:
            n = pcbnew.NETINFO_ITEM(b, name)
            b.Add(n)
        return n
    near = lambda p, q: math.hypot(mm(p.x) - q[0], mm(p.y) - q[1]) < 5e-3                 # noqa: E731
    # the parts themselves
    donors = {}
    for f in b.GetFootprints():
        donors.setdefault((str(f.GetFPID().GetLibItemName()), f.GetLayer()), f)
    for ref, (layer, at, pad1) in PARTS.items():
        d = model[ref]
        side = b.GetLayerID(layer)
        src = donors[(d["fp"].split(":")[-1], side)]
        f = src.Duplicate(True).Cast()
        f.SetReference(ref)
        f.SetValue(d["value"])
        f.SetPath(pcbnew.KIID_PATH())
        f.SetDNP(False)
        f.SetExcludedFromBOM(False)
        f.SetExcludedFromPosFiles(False)
        b.Add(f)
        f.SetPosition(pcbnew.VECTOR2I(FM(at[0]), FM(at[1])))
        for rot in (0, 90, 180, 270):
            f.SetOrientationDegrees(rot)
            if math.hypot(mm(f.FindPadByNumber("1").GetPosition().x) - pad1[0], mm(f.FindPadByNumber("1").GetPosition().y) - pad1[1]) < 0.06:
                break
        else:
            raise SystemExit("add_parts: %s has no turn that puts pad 1 at %s" % (ref, pad1))
        for num, n in d["pins"].items():
            f.FindPadByNumber(num).SetNet(net(n))
        print("add_parts: %s %s, a copy of %s, at (%.2f, %.2f) on %s, turned %g" % (
            ref, d["value"], src.GetReference(), at[0], at[1], b.GetLayerName(side), rot))
    for ref, num, n in PAD_NETS:
        b.FindFootprintByReference(ref).FindPadByNumber(num).SetNet(net(n))
    # the copper
    for n, layer, p, q in TAKE_UP:
        gone = [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK" and t.GetNetname() == n and b.GetLayerName(t.GetLayer()) == layer
                and ((near(t.GetStart(), p) and near(t.GetEnd(), q)) or (near(t.GetStart(), q) and near(t.GetEnd(), p)))]
        if len(gone) != 1:
            raise SystemExit("add_parts: %d tracks of %s from %s to %s, 1 wanted: is this the board of 2026-12-16?" % (len(gone), n, p, q))
        b.Delete(gone[0])
    for n, p in TAKE_UP_VIAS:
        gone = [t for t in b.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == n and near(t.GetPosition(), p)]
        if len(gone) != 1:
            raise SystemExit("add_parts: %d vias of %s at %s, 1 wanted" % (len(gone), n, p))
        b.Delete(gone[0])
    for n, layer, pts, w in TRACKS:
        for p, q in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(b)
            t.SetStart(pcbnew.VECTOR2I(FM(p[0]), FM(p[1])))
            t.SetEnd(pcbnew.VECTOR2I(FM(q[0]), FM(q[1])))
            t.SetWidth(FM(w))
            t.SetLayer(b.GetLayerID(layer))
            t.SetNet(net(n))
            b.Add(t)
    for n, p in VIAS:
        v = pcbnew.PCB_VIA(b)
        v.SetPosition(pcbnew.VECTOR2I(FM(p[0]), FM(p[1])))
        v.SetWidth(FM(0.45))
        v.SetDrill(FM(0.25))
        v.SetNet(net(n))
        b.Add(v)
    pcbnew.SaveBoard(path, b)
    print("add_parts: %d parts, %d tracks and %d vias taken up, %d tracks and %d vias laid" % (len(PARTS), len(TAKE_UP), len(TAKE_UP_VIAS), sum(len(t[2]) - 1 for t in TRACKS), len(VIAS)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
