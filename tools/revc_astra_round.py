#!/usr/bin/env python3
"""What the second outside review asked of rev C's copper (GPT-6.3 Astra, 2026-12-31: design-reviews/README.md, round 3), put onto the routed board.

    python3 tools/revc_astra_round.py IN.kicad_pcb OUT.kicad_pcb        after tools/revc_sheet_round.py; page coordinates; says so when it is done already

Seven small parts more, all but one on the back: each new one is a copy of a like part, so that its land, its mask and its text are the board's own. Two supply pins change their net, two vias their
place or size, and two long tracks their width. The values come from the circuit model (gen/model.py), for every part whose value on the board is another."""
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

F, B, IN2, IN4, IN5 = pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In2_Cu, pcbnew.In4_Cu, pcbnew.In5_Cu
# reference: the part it is a copy of, its pads {number: (net, where it is to lie)}
PARTS = {
    "C517": ("C525", {"1": ("3V3_PLL_RX", (146.72, 69.72)), "2": ("GND", (146.72, 70.68))}),        # C5: at the vias of U500's pins 28 and 32, straight behind them
    "C518": ("C525", {"1": ("3V3_PLL_RX", (144.85, 69.75)), "2": ("GND", (143.89, 69.75))}),
    "C537": ("C525", {"1": ("3V3_PLL_TX", (143.25, 43.90)), "2": ("GND", (143.25, 44.86))}),        # U520's
    "C538": ("C525", {"1": ("3V3_PLL_TX", (145.25, 43.90)), "2": ("GND", (145.25, 44.86))}),
    "C1244": ("C1241", {"1": ("3V3_A", (149.80, 57.55)), "2": ("GND", (149.80, 58.51))}),           # D6: where 3V3_A comes up beside U1220's pins 32 and 28
    "C1245": ("C1241", {"1": ("TEL_REF", (150.75, 56.25)), "2": ("GND", (150.75, 57.21))}),         # D7: under REFP's via
    "R420": ("R402", {"1": ("SPI_CS_STROBE", (41.15, 31.56)), "2": ("GND", (41.15, 30.54))}),       # A8
}
# net, layer, width, points
TRACKS = [
    ("3V3_PLL_RX", B, 0.25, [(147.25, 68.725), (146.72, 69.72)]), ("GND", B, 0.3, [(146.72, 70.68), (146.6825, 71.2975)]),
    ("3V3_PLL_RX", B, 0.25, [(145.25, 68.725), (144.85, 69.75)]), ("GND", B, 0.25, [(143.89, 69.75), (143.83, 69.55)]),
    ("3V3_PLL_TX", B, 0.25, [(143.25, 43.275), (143.25, 43.90)]), ("GND", B, 0.25, [(143.25, 44.86), (142.1, 45.02)]),
    ("3V3_PLL_TX", B, 0.25, [(145.25, 43.275), (145.25, 43.90)]), ("GND", B, 0.25, [(145.25, 44.86), (145.25, 45.72)]),
    # A5: U1220's digital supply, pin 28, and its C1241 hang on the analog 3.3 V, from the via that feeds pin 32
    ("3V3_A", B, 0.25, [(152.25, 55.7), (152.25, 57.9), (151.95, 58.2), (150.4, 58.2), (150.05, 57.85), (149.8, 57.55), (149.8, 57.0)]),
    ("3V3_D", IN4, 0.3, [(153.7, 44.8), (153.7, 51.3)]),                  # what fed pin 28 ends at its last branch now
    ("GND", B, 0.25, [(149.80, 58.51), (150.6, 59.2), (151.2, 59.2)]),
    ("TEL_REF", B, 0.3, [(150.75, 55.7), (150.75, 56.25)]), ("GND", B, 0.3, [(150.75, 57.21), (151.25, 56.8)]),
    ("SPI_CS_STROBE", F, 0.15, [(42.03, 31.63), (41.15, 31.56)]), ("GND", F, 0.3, [(41.15, 30.54), (41.9, 30.8)]),
    # C6: OUT4_EN makes room for U350's larger output via
    ("OUT4_EN", IN5, 0.1, [(180.75, 57.3), (179.0, 57.3), (178.6, 56.9), (178.25, 56.9), (177.7, 57.45)]),
    # B4: the tone goes up left of the DC jack's 12 V pad, no longer between that pad and the jack's foot
    ("TONE_RX", F, 0.3, [(184.4, 57.3), (184.85, 56.85), (184.85, 56.45)]), ("TONE_RX", IN2, 0.2, [(187.75, 57.45), (186.65, 56.35), (185.4, 56.35), (185.3, 56.45), (184.85, 56.45)]),
]
VIAS = [("GND", (143.83, 69.55), 0.45, 0.25), ("GND", (142.1, 45.02), 0.45, 0.25), ("GND", (145.25, 45.72), 0.45, 0.25),
        ("12V_BUS", (178.4, 57.4), 0.6, 0.4), ("TONE_RX", (184.85, 56.45), 0.45, 0.25)]
# what goes: vias by their place; tracks by net, layer and both ends; each has to be there exactly once
NO_VIA = [("3V3_D", (152.4, 53.9)), ("12V_BUS", (178.4, 57.4)), ("TONE_RX", (186.75, 56.45))]
NO_TRACK = [("3V3_D", IN4, (153.7, 52.9), (153.7, 44.8)), ("3V3_D", IN4, (152.8, 53.8), (153.7, 52.9)), ("3V3_D", B, (152.4, 54.1), (152.4, 53.9)), ("3V3_D", B, (152.2, 54.3), (152.4, 54.1)), ("3V3_D", B, (152.1, 54.3), (152.2, 54.3)), ("3V3_D", B, (151.9, 54.5), (152.1, 54.3)), ("OUT4_EN", IN5, (180.75, 57.3), (178.85, 57.3)), ("OUT4_EN", IN5, (178.85, 57.3), (178.55, 57.0)),
            ("OUT4_EN", IN5, (178.55, 57.0), (178.15, 57.0)), ("OUT4_EN", IN5, (178.15, 57.0), (177.7, 57.45)), ("TONE_RX", IN2, (187.75, 57.45), (186.75, 56.45))]
IN_BOX = [("3V3_D", pcbnew.In4_Cu, (152.35, 53.75, 152.85, 53.95)), ("TONE_RX", F, (184.35, 56.2, 186.8, 57.35))]            # every track of the net wholly inside
TO_3V3_A = (151.5, 53.6, 152.6, 57.7)                                     # every piece of 3V3_D in this box goes to 3V3_A: pin 28's via, its track, and the way to C1241
WIDER = {("MRX_FEED", IN2): 0.25, ("MTX_FEED", IN5): 0.25}               # C2: 0.20 until now


def V(p):
    return pcbnew.VECTOR2I(pcbnew.FromMM(p[0]), pcbnew.FromMM(p[1]))


def near(a, p, d=0.05):
    return math.hypot(pcbnew.ToMM(a.x) - p[0], pcbnew.ToMM(a.y) - p[1]) < d


def inside(t, box):
    return all(box[0] <= pcbnew.ToMM(e.x) <= box[2] and box[1] <= pcbnew.ToMM(e.y) <= box[3] for e in (t.GetStart(), t.GetEnd()))


def main(src, out):
    b = pcbnew.LoadBoard(src)
    say = lambda s: print("revc_astra_round: " + s)                                                 # noqa: E731
    if all(b.FindFootprintByReference(r) for r in PARTS):
        say("it is done already")
        return 0
    gone = 0
    for net, at in NO_VIA:
        hit = [t for t in b.GetTracks() if isinstance(t, pcbnew.PCB_VIA) and t.GetNetname() == net and near(t.GetPosition(), at)]
        assert len(hit) == 1, (net, at, len(hit))
        b.Delete(hit[0]); gone += 1
    for net, layer, p, q in NO_TRACK:
        hit = [t for t in b.GetTracks() if not isinstance(t, pcbnew.PCB_VIA) and t.GetNetname() == net and t.GetLayer() == layer and
               (near(t.GetStart(), p) and near(t.GetEnd(), q) or near(t.GetStart(), q) and near(t.GetEnd(), p))]
        assert hit, (net, p, q)
        for t in hit:
            b.Delete(t); gone += 1
    for net, layer, box in IN_BOX:
        hit = [t for t in b.GetTracks() if not isinstance(t, pcbnew.PCB_VIA) and t.GetNetname() == net and t.GetLayer() == layer and inside(t, box)]
        assert hit, (net, box)
        for t in hit:
            b.Delete(t); gone += 1
    say("%d pieces of copper go" % gone)
    analog = b.FindNet("3V3_A")
    hit = [t for t in b.GetTracks() if t.GetNetname() == "3V3_D" and inside(t, TO_3V3_A)]
    for t in hit:
        t.SetNet(analog)
    for ref, n in (("U1220", "28"), ("C1241", "1")):
        p = b.FindFootprintByReference(ref).FindPadByNumber(n)
        assert p.GetNetname() == "3V3_D", ref
        p.SetNet(analog)
    say("U1220.28, C1241.1 and %d pieces between them: 3V3_D -> 3V3_A" % len(hit))
    for t in b.GetTracks():
        w = WIDER.get((t.GetNetname(), t.GetLayer()))
        if w and not isinstance(t, pcbnew.PCB_VIA) and t.GetWidth() < pcbnew.FromMM(w):
            say("%s, %.1f mm on %s: %.2f -> %.2f mm wide" % (t.GetNetname(), pcbnew.ToMM(t.GetLength()), t.GetLayerName(), pcbnew.ToMM(t.GetWidth()), w))
            t.SetWidth(pcbnew.FromMM(w))
    for ref, (like, pads) in PARTS.items():
        f = b.FindFootprintByReference(like).Duplicate(True).Cast()
        f.SetReference(ref)
        f.SetPath(pcbnew.KIID_PATH())
        b.Add(f)
        at = [sum(q[i] for _, q in pads.values()) / 2 for i in (0, 1)]
        f.SetPosition(V(at))
        for rot in (0, 90, 180, 270):
            f.SetOrientationDegrees(rot)
            if all(near(f.FindPadByNumber(n).GetPosition(), q) for n, (_, q) in pads.items()):
                break
        else:
            sys.exit("%s has no turn that puts its pads there: %s" % (ref, [(p.GetNumber(), pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)) for p in f.Pads()]))
        for n, (net, _) in pads.items():
            f.FindPadByNumber(n).SetNet(b.FindNet(net))
        say("%s at (%.2f, %.2f), turned %g, a copy of %s" % (ref, at[0], at[1], rot, like))
    for net, layer, w, way in TRACKS:
        for p, q in zip(way, way[1:]):
            t = pcbnew.PCB_TRACK(b)
            t.SetStart(V(p)); t.SetEnd(V(q)); t.SetLayer(layer); t.SetWidth(pcbnew.FromMM(w)); t.SetNet(b.FindNet(net))
            b.Add(t)
    for net, p, d, hole in VIAS:
        v = pcbnew.PCB_VIA(b)
        v.SetPosition(V(p)); v.SetWidth(pcbnew.FromMM(d)); v.SetDrill(pcbnew.FromMM(hole)); v.SetNet(b.FindNet(net))
        b.Add(v)
    parts = json.load(open(os.path.join(ROOT, "build", "model.json")))["parts"]                      # python3 gen/build_model.py writes it
    want = {p["ref"]: p["value"] for p in parts} if isinstance(parts, list) else {r: p["value"] for r, p in parts.items()}
    for f in b.GetFootprints():
        v = want.get(f.GetReference())
        if v and v != f.GetValue():
            say("%s %s -> %s" % (f.GetReference(), f.GetValue(), v))
            f.SetValue(v)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(out)
    return 0


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--inside"]
    sys.exit(main(*[os.path.abspath(x) for x in a[:2]]))
