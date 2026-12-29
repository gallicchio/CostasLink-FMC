#!/usr/bin/env python3
"""Four parts moved to where the schematic's comments say they are (2026-12-29, after every comment was held against the board), page coordinates:

    python3 tools/revc_words_round.py IN.kicad_pcb OUT.kicad_pcb      says so and changes nothing when it has been done

TH1233, TH1234, TH1235   the thermistors "at the power amplifier, the demodulator, the oscillators" stood side by side at the ADC that reads them, 20 to 40 mm from
                         any of the three. Now on the back: under U770's paddle, under U850's, and 3.2 mm from Y610. Their capacitors and resistors stay at the ADC
R795                     the pull-up of OUT_INH went to 5V0_TX, but the drivers it holds off run on 5V0_OUT: with only one of the two up they were not held, or
                         held by a pin above its supply. Now at U1121, on 5V0_OUT
2.2 kohm in place of 10 at the six trigger lines and CAL_ON (values only): the pull-up of an FPGA that is not loaded lifts 10 kohm to a high.

R790, the 51 ohm of the transmit detector's line, 13 mm from the detector, was tried at the detector and put back: computed on the copper as laid
(sim/aslaid/selftest_path.py) the reading then moved by 7.7 dB over 5 to 6 GHz, and by 5.4 where it stands. The program has a number for each carrier instead.

The long runs (ROUTES) were found by tools/one_net.py on tools/board_geometry.py's export after the moves; DRC and the gates judge them."""
import json
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
if "--inside" not in sys.argv:
    import kienv
    sys.exit(subprocess.call(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:], cwd=ROOT))

import pcbnew                                                           # noqa: E402

# reference: its place on the back, and where each of its pads is to lie with which net
MOVES = {"TH1233": ((175.28, 31.60), {"1": ("TEL13", (175.28, 32.10)), "2": ("GND", (175.28, 31.10))}),
         "TH1234": ((146.20, 81.50), {"1": ("TEL14", (145.70, 81.50)), "2": ("GND", (146.70, 81.50))}),
         "TH1235": ((159.00, 72.30), {"1": ("TEL15", (159.50, 72.30)), "2": ("GND", (158.50, 72.30))}),
         "R795": ((96.30, 54.50), {"1": ("5V0_OUT", (96.30, 55.00)), "2": ("OUT_INH", (96.30, 54.00))})}
VALUES = {r: "2k2" for r in ("R106", "R1100", "R1110", "R1120", "R1130", "R1140", "R1150")}
SHORT = [("GND", "B.Cu", 0.2, [(158.50, 72.30), (158.30, 72.60)]), ("OUT_INH", "F.Cu", 0.1, [(140.25, 30.90), (139.95, 31.20)]),
         ("OUT_INH", "B.Cu", 0.1, [(96.30, 54.30), (96.30, 54.00)])]
GROUND = [(158.30, 72.60)]                                             # a via
ROUTES = os.path.join(HERE, "revc_words_routes.json")                   # [{net, tracks: {layer: [[points]]}, vias, width}]


def V(p):
    return pcbnew.VECTOR2I(pcbnew.FromMM(p[0]), pcbnew.FromMM(p[1]))


def xy(v):
    return pcbnew.ToMM(v.x), pcbnew.ToMM(v.y)


def far(a, p):
    return math.hypot(a[0] - p[0], a[1] - p[1])


def track(b, net, layer, w, way):
    for p, q in zip(way, way[1:]):
        if far(p, q) < 1e-6:
            continue
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(V(p)); t.SetEnd(V(q)); t.SetLayer(b.GetLayerID(layer)); t.SetWidth(pcbnew.FromMM(w)); t.SetNet(b.FindNet(net))
        b.Add(t)


def main(src, out):
    b = pcbnew.LoadBoard(src)
    if b.FindFootprintByReference("R795").GetLayer() == pcbnew.B_Cu:
        print("revc_words_round: it has been done")
        return 0
    old = {r: {p.GetNumber(): (xy(p.GetPosition()), p.GetNetname()) for p in b.FindFootprintByReference(r).Pads()} for r in MOVES}
    for ref, (at, pads) in MOVES.items():
        f = b.FindFootprintByReference(ref)
        if f.GetLayer() != pcbnew.B_Cu:
            f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        f.SetPosition(V(at))
        for rot in (0, 90, 180, 270):
            f.SetOrientationDegrees(rot)
            if all(far(xy(f.FindPadByNumber(n).GetPosition()), q) < 0.04 for n, (_, q) in pads.items()):
                break
        else:
            sys.exit("%s has no turn that puts its pads there: %s" % (ref, [(p.GetNumber(), xy(p.GetPosition())) for p in f.Pads()]))
        for n, (net, _) in pads.items():
            f.FindPadByNumber(n).SetNet(b.FindNet(net))
        print("revc_words_round: %s at (%.2f, %.2f) on the back, turned %g" % (ref, at[0], at[1], rot))
    # stubs: a track or via with an end that touches nothing of its net any more
    nets = {n for pads in old.values() for _, n in pads.values()} - {"GND", "5V0_TX", "OUT_INH"}      # OUT_INH ran on through the old pad: SHORT joins its two ends
    while True:
        dead = []
        for net in sorted(nets):
            ts = [t for t in b.GetTracks() if t.GetNetname() == net]
            ps = [p for f in b.GetFootprints() for p in f.Pads() if p.GetNetname() == net]
            for t in ts:
                if t.GetClass() == "PCB_VIA":
                    touch = [o for o in ts if o is not t and o.GetClass() != "PCB_VIA" and min(far(xy(o.GetStart()), xy(t.GetPosition())), far(xy(o.GetEnd()), xy(t.GetPosition()))) < 0.2]
                    if len(touch) < 2 and not any(p.HitTest(t.GetPosition()) for p in ps):
                        dead.append(t)
                    continue
                for e in (t.GetStart(), t.GetEnd()):
                    if any(p.IsOnLayer(t.GetLayer()) and p.HitTest(e) for p in ps):
                        continue
                    if any(o is not t and (o.GetClass() == "PCB_VIA" or o.GetLayer() == t.GetLayer()) and o.HitTest(e) for o in ts):
                        continue
                    dead.append(t)
                    break
        if not dead:
            break
        for t in dead:
            print("revc_words_round: a stub of %s at (%.2f, %.2f) taken up" % (t.GetNetname(), *xy(t.GetStart())))
            b.Delete(t)
    for net, layer, w, way in SHORT:
        track(b, net, layer, w, way)
    for t in list(b.GetTracks()):                       # the stub to R795's old supply pad, and its via
        if t.GetNetname() == "5V0_TX" and t.GetClass() == "PCB_VIA" and far(xy(t.GetPosition()), (140.05, 32.80)) < 0.05:
            b.Delete(t)
            continue
        if t.GetNetname() == "5V0_TX" and t.GetClass() != "PCB_VIA" and min(far(xy(t.GetStart()), old["R795"]["1"][0]), far(xy(t.GetEnd()), old["R795"]["1"][0])) < 0.1:
            print("revc_words_round: a stub of 5V0_TX at (%.2f, %.2f) to (%.2f, %.2f) taken up" % (*xy(t.GetStart()), *xy(t.GetEnd())))
            b.Delete(t)
    for r in [dict(net="GND", tracks={}, vias=GROUND)] + (json.load(open(ROUTES)) if os.path.exists(ROUTES) else []):
        for layer, ways in r["tracks"].items():
            for way in ways:
                track(b, r["net"], layer, r["width"], way)
        for p in r["vias"]:
            v = pcbnew.PCB_VIA(b)
            v.SetPosition(V(p)); v.SetWidth(pcbnew.FromMM(0.45)); v.SetDrill(pcbnew.FromMM(0.25)); v.SetNet(b.FindNet(r["net"]))
            b.Add(v)
    for ref, v in VALUES.items():
        b.FindFootprintByReference(ref).SetValue(v)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(out)
    return 0


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--inside"]
    sys.exit(main(*[os.path.abspath(x) for x in a[:2]]))
