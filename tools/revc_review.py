#!/usr/bin/env python3
"""The design review of 2026-12-26 (design-reviews/2026-12-26_Claude-Opus-5.6), applied to rev C's routed board.

    python3 tools/revc_review.py IN.kicad_pcb OUT.kicad_pcb

1. The mute's gate U1611 takes TR_ARM in place of TX_GO at pin 2 (finding 1): its short track from TX_GO goes, with
   the via that served nothing else, and a track of 2 mm joins it to TR_ARM's via beside it.
2. Ground vias under four chips that had one to three (finding 7), where KiCad's rules leave room.
3. The DC jack J350 stands on its centre pin's rivet and on terminal 1's foot, flat metal at the 12 V input (finding 12). What lay under
   it goes: two ground vias, the ground pour and 5 mm of CAL_RX_N, which crosses on In4. A pour of 12V_JACK takes the place.
4. The date on the silkscreen stood over R105 (finding 14): 5 mm up.
5. The 3.8 V converter's switch node, 0.35 mm wide (finding 15), carries rev C's 2.25 A at the most: one track of 0.8 mm.
The fiducials' copper and the designators off the board are tools/post_fixups.py's, on every build.
"""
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

O = 24.95                                       # these coordinates' zero on the page: the outline's outer edge
VIAS = {"U1615": [(203.24, 34.04), (201.83, 34.26), (201.28, 35.44)], "U1720": [(205.12, 27.83), (205.62, 27.83)],
        "U1520": [(179.46, 35.21)], "U1660": [(192.36, 41.96)]}     # 0.25 mm from hole to hole, 0.2 mm from a hole to a track


def V(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(x + O), pcbnew.FromMM(y + O))


def near(p, x, y, d=0.02):
    return (p - V(x, y)).EuclideanNorm() < pcbnew.FromMM(d)


def jack(b):
    c = b.FindFootprintByReference("J350").GetPosition()
    at = lambda x, y: pcbnew.VECTOR2I(int(c.x + pcbnew.FromMM(x)), int(c.y + pcbnew.FromMM(y)))         # noqa: E731
    close = lambda p, x, y: (p - at(x, y)).EuclideanNorm() < pcbnew.FromMM(0.02)                          # noqa: E731
    gone = [0, 0]
    ends = ((-2.4, 2.6), (-0.9, 1.1), (2.7, 1.1), (2.85, 1.25))
    for t in list(b.GetTracks()):
        via = t.GetClass() == "PCB_VIA"
        if via and t.GetNetname() == "GND" and (close(t.GetPosition(), 0.6, -0.4) or close(t.GetPosition(), 2.0, 0.3)):
            b.Delete(t)
            gone[0] += 1
        elif not via and t.GetNetname() == "CAL_RX_N" and t.GetLayer() == pcbnew.F_Cu and \
                all(any(close(p, *e) for e in ends) for p in (t.GetStart(), t.GetEnd())):
            b.Delete(t)
            gone[1] += 1
    if gone[0] != 2 or gone[1] < 3:
        sys.exit("under J350: expected two ground vias and three pieces of CAL_RX_N or more, found %s" % gone)
    way = [(-2.4, 2.6), (-1.7, 1.9), (2.2, 1.9), (2.85, 1.25)]
    for p, q in zip(way, way[1:]):
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(at(*p)); t.SetEnd(at(*q)); t.SetLayer(pcbnew.In4_Cu); t.SetWidth(pcbnew.FromMM(0.1)); t.SetNet(b.FindNet("CAL_RX_N"))
        b.Add(t)
    z = pcbnew.ZONE(b)
    z.SetLayer(pcbnew.F_Cu)
    z.SetNet(b.FindNet("12V_JACK"))
    z.SetZoneName("under the foot of J350")
    z.SetAssignedPriority(40)
    z.SetLocalClearance(pcbnew.FromMM(0.2))
    z.SetMinThickness(pcbnew.FromMM(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(pcbnew.FromMM(0.3))
    z.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.8))
    o = z.Outline()
    o.NewOutline()
    r = 2.0                                     # the foot is 3.5 wide; 0.25 more for the jack's play in its slots
    pts = [(-4.3, -r)] + [(r * math.sin(math.radians(a)), -r * math.cos(math.radians(a))) for a in range(0, 181, 10)] + [(-4.3, r)]
    for p in pts:
        o.Append(at(*p))
    b.Add(z)


def main(src, out):
    b = pcbnew.LoadBoard(src)
    pad = b.FindFootprintByReference("U1611").FindPadByNumber("2")
    if pad.GetNetname() != "TX_GO":
        sys.exit("U1611.2 is on %s, not TX_GO: done before?" % pad.GetNetname())
    gone = 0
    for t in list(b.GetTracks()):
        if t.GetNetname() != "TX_GO":
            continue
        if t.GetClass() == "PCB_VIA":
            hit = near(t.GetPosition(), 111.10, 5.85)
        else:
            hit = t.GetLayer() == pcbnew.B_Cu
        if hit:
            b.Delete(t)
            gone += 1
    if gone != 5:
        sys.exit("expected four tracks and a via of TX_GO, found %d" % gone)
    net = b.FindNet("TR_ARM")
    pad.SetNet(net)
    way = [(110.25, 9.10), (110.23, 8.80), (110.23, 7.92), (110.60, 7.55)]
    for p, q in zip(way, way[1:]):
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(V(*p))
        t.SetEnd(V(*q))
        t.SetLayer(pcbnew.B_Cu)
        t.SetWidth(pcbnew.FromMM(0.1))
        t.SetNet(net)
        b.Add(t)
    n = 0
    for ref, pts in VIAS.items():
        for x, y in pts:
            v = pcbnew.PCB_VIA(b)
            v.SetPosition(V(x, y))
            v.SetWidth(pcbnew.FromMM(0.45))
            v.SetDrill(pcbnew.FromMM(0.25))
            v.SetNet(b.FindNet("GND"))
            b.Add(v)
            n += 1
    jack(b)
    date = [d for d in b.GetDrawings() if d.GetClass() == "PCB_TEXT" and d.GetText().startswith("2026-12")]
    assert len(date) == 1, date
    date[0].Move(pcbnew.VECTOR2I(0, -pcbnew.FromMM(5.0)))
    old = [t for t in b.GetTracks() if t.GetNetname() == "SW_3V8"]
    assert len(old) == 2 and all(t.GetClass() == "PCB_TRACK" for t in old), len(old)
    for t in old:
        b.Delete(t)
    t = pcbnew.PCB_TRACK(b)                                               # 25: the generator's 0, 0 on the page
    t.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(144.74 + 25), pcbnew.FromMM(43.0 + 25)))
    t.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(147.2 + 25), pcbnew.FromMM(43.0 + 25)))
    t.SetLayer(pcbnew.F_Cu)
    t.SetWidth(pcbnew.FromMM(0.8))
    t.SetNet(b.FindNet("SW_3V8"))
    b.Add(t)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(out)
    print("revc_review: U1611.2 on TR_ARM, %d pieces of TX_GO gone; %d ground vias added" % (gone, n))


if __name__ == "__main__":
    main(*[a for a in sys.argv[1:] if a != "--inside"])
