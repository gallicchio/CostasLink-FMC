#!/usr/bin/env python3
"""The other changes that wait for the next revision, on the routed board (run after tools/variant_3x3.py):

    python3 tools/variant_more.py [board]            the parts and their copper; foreign copper under the jacks' bodies taken up, and a
                                                     keep-out put on each square for the router
    python3 tools/variant_more.py --after [board]    after the router: the keep-outs off again, loose track ends trimmed

R836, R837, R838   the 3 dB pad between C833 and T850: 18 ohm in the line, 300 ohm to ground on each side
R1306              100 kohm from MTX_RF to ground: the transmit antenna's centre bleeds off its charge
"""
import math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, "gen")]
if __name__ == "__main__" and "--inside" not in sys.argv:
    import subprocess
    import kienv
    sys.exit(subprocess.call(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:]))
import pcbnew                                                           # noqa: E402
import board_info as BI                                                 # noqa: E402
import shell_ink as SI                                                  # noqa: E402

PARTS = {"R836": ((126.00, 62.50), (127.00, 62.50)), "R837": ((127.45, 63.01), (127.45, 62.50)), "R838": ((124.55, 63.01), (124.55, 62.50)),
         "R1306": ((162.20, 1.87), (162.71, 1.87))}                    # part: (its place, about where pad 1 lies), the generator's frame
NETS = {"R836": ("RX_G_PAD", "RX_DEM"), "R837": ("RX_G_PAD", "GND"), "R838": ("RX_DEM", "GND"), "R1306": ("MTX_RF", "GND")}
VALUES = {"R836": "18R", "R837": "300R", "R838": "300R", "R1306": "100k"}
SLOW = {"ADC_D11", "ADC_D8", "CS_SYN_RX_N", "IN0_TDIV", "IN2_TDIV", "LE_ATT_TX", "LOOP_HOLD_M", "MOSI", "PA_EN", "REFIN_TAP", "SPI_SCLK", "ST_LINE",
        "TRIM_QP", "VMID", "INT_SUM", "TH_QW4"}                         # the nets whose copper this round touches
TAG = "KEEP-UNDER-JACK"


def trim(b, nets):
    """Loose ends on these nets: a track with an end that touches no other copper of its net is cut back to the last place where something
    joins it, or taken off when nothing does; a via that joins fewer than two layers goes. Again and again until nothing is loose."""
    total, circle = 0, pcbnew.SHAPE_CIRCLE
    pads = [q for f in b.GetFootprints() for q in f.Pads() if q.GetNetname() in nets]
    while True:
        tr = [t for t in b.GetTracks() if t.GetNetname() in nets]
        work = 0
        for t in tr:
            same = [o for o in tr + pads if o is not t and o.GetNetname() == t.GetNetname()]
            if t.GetClass() == "PCB_VIA":
                p = circle(t.GetPosition(), int(t.GetWidth(pcbnew.F_Cu) / 2) - 5000)
                if len({l for l in b.GetEnabledLayers().CuStack() for o in same if o.IsOnLayer(l) and o.GetEffectiveShape(l).Collide(p, 0)}) < 2:
                    b.Delete(t)
                    work += 1
                    break
                continue
            lay, r = t.GetLayer(), int(t.GetWidth() / 2) - 5000
            on = [o for o in same if o.IsOnLayer(lay) and o.GetEffectiveShape(lay).Collide(t.GetEffectiveShape(lay), 0)]
            held = [any(o.GetEffectiveShape(lay).Collide(circle(p, r), 0) for o in on) for p in (t.GetStart(), t.GetEnd())]
            if all(held):
                continue
            seg = pcbnew.SEG(t.GetStart(), t.GetEnd())
            pts = [p for o in on for p in ((o.GetStart(), o.GetEnd()) if o.GetClass() == "PCB_TRACK" else (o.GetPosition(),)) if seg.Distance(p) < t.GetWidth() / 2]
            live = t.GetStart() if held[0] else t.GetEnd() if held[1] else None
            far = max(pts, key=lambda p: math.hypot(p.x - live.x, p.y - live.y)) if live is not None and pts else None
            if far is None or math.hypot(far.x - live.x, far.y - live.y) < 1000:
                b.Delete(t)
            else:
                q = seg.NearestPoint(far)
                (t.SetEnd if held[0] else t.SetStart)(q)
            work += 1
            break                                                       # the lists are stale now
        if not work:
            return total
        total += work
        if total > 300:
            raise SystemExit("variant_more: %d loose ends: something else is wrong" % total)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = args[0] if args else BI.PCB
    b = pcbnew.LoadBoard(path)
    mm, FM = pcbnew.ToMM, pcbnew.FromMM
    V = lambda x, y: pcbnew.VECTOR2I(FM(x), FM(y))                                        # noqa: E731
    u = b.FindFootprintByReference("U860").GetPosition()
    ox, oy = mm(u.x) - 27.9, mm(u.y) - 55.65                            # the page's offset

    def net(n):
        if b.FindNet(n) is None:
            b.Add(pcbnew.NETINFO_ITEM(b, n))
        return b.FindNet(n)
    if "--after" in sys.argv:
        n = 0
        for ref in PARTS:                                               # the ground's window under each new pad on a 50 ohm line, as gen/copper.py's rf_relief cuts it
            for q in b.FindFootprintByReference(ref).Pads():
                name = "relief %s.%s" % (ref, q.GetNumber())
                if q.GetNetname() not in ("RX_DEM", "RX_G_PAD") or any(z.GetZoneName() == name for z in b.Zones()):
                    continue
                z = pcbnew.ZONE(b)
                z.SetIsRuleArea(True); z.SetZoneName(name); z.SetLayer(pcbnew.In1_Cu)
                z.SetDoNotAllowZoneFills(True); z.SetDoNotAllowTracks(False); z.SetDoNotAllowVias(False); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
                bb = q.GetBoundingBox()
                bb.Inflate(FM(0.1))
                ol = z.Outline()
                ol.NewOutline()
                for x, y in ((bb.GetX(), bb.GetY()), (bb.GetRight(), bb.GetY()), (bb.GetRight(), bb.GetBottom()), (bb.GetX(), bb.GetBottom())):
                    ol.Append(x, y)
                b.Add(z)
        for z in list(b.Zones()):
            if z.GetIsRuleArea() and z.GetZoneName() == TAG:
                b.Delete(z)
                n += 1
        for ref in ("R837", "R838"):                                    # the line's track ends at each shunt's pad: KiCad needs no joint there, sim/aslaid/extract.py does
            q = b.FindFootprintByReference(ref).FindPadByNumber("1")
            at = q.GetPosition()
            for t in list(b.GetTracks()):
                if t.GetClass() == "PCB_TRACK" and t.GetNetCode() == q.GetNetCode() and t.GetLayer() == pcbnew.F_Cu and t.HitTest(at) and min((t.GetStart() - at).EuclideanNorm(), (t.GetEnd() - at).EuclideanNorm()) > FM(0.05):
                    s = pcbnew.PCB_TRACK(b)
                    s.SetEnd(t.GetEnd()); s.SetWidth(t.GetWidth()); s.SetLayer(t.GetLayer()); s.SetNet(t.GetNet())
                    foot = pcbnew.VECTOR2I(at.x, t.GetStart().y)
                    if abs(t.GetStart().y - t.GetEnd().y) > 10:
                        raise SystemExit("variant_more: the line at %s is not level" % ref)
                    s.SetStart(foot); t.SetEnd(foot)
                    b.Add(s)
                    print("variant_more: the line cut at %s.1" % ref)
        k = trim(b, SLOW)
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        pcbnew.SaveBoard(path, b)
        print("variant_more: %d keep-outs off, %d loose ends trimmed" % (n, k))
        return 0
    donor = b.FindFootprintByReference("R835")
    for ref, (at, pad1) in PARTS.items():
        f = donor.Duplicate(True).Cast()
        f.SetReference(ref); f.SetValue(VALUES[ref]); f.SetPath(pcbnew.KIID_PATH()); f.SetDNP(False); f.SetExcludedFromBOM(False); f.SetExcludedFromPosFiles(False)
        b.Add(f)
        f.SetPosition(V(at[0] + ox, at[1] + oy))
        turns = []
        for rot in (0, 90, 180, 270):
            f.SetOrientationDegrees(rot)
            q = f.FindPadByNumber("1").GetPosition()
            turns.append((math.hypot(mm(q.x) - ox - pad1[0], mm(q.y) - oy - pad1[1]), rot))
        f.SetOrientationDegrees(min(turns)[1])
        for num, n in zip("12", NETS[ref]):
            f.FindPadByNumber(num).SetNet(net(n))
    n = 0                                                               # the receive line cut at R836: C833's side is RX_G_PAD now
    for t in list(b.GetTracks()):
        if t.GetNetname() != "RX_DEM" or t.GetClass() != "PCB_TRACK":
            continue
        a, c = t.GetStart(), t.GetEnd()
        xs = sorted((mm(a.x) - ox, mm(c.x) - ox))
        if abs(a.y - c.y) < 10 and xs[0] < 125.4 and xs[1] > 126.6:
            y, w = a.y, t.GetWidth()
            for x0, x1, nn in ((xs[0], 125.49, "RX_DEM"), (126.51, xs[1], "RX_G_PAD")):
                s = pcbnew.PCB_TRACK(b)
                s.SetStart(pcbnew.VECTOR2I(FM(x0 + ox), y)); s.SetEnd(pcbnew.VECTOR2I(FM(x1 + ox), y)); s.SetWidth(w); s.SetLayer(t.GetLayer()); s.SetNet(net(nn))
                b.Add(s)
            b.Delete(t)
            n += 1
        elif xs[0] > 126.3:
            t.SetNet(net("RX_G_PAD"))
    if n != 1:
        raise SystemExit("variant_more: the receive line was cut %d times, 1 wanted" % n)
    for ref in ("C833", "R835"):
        for q in b.FindFootprintByReference(ref).Pads():
            if q.GetNetname() == "RX_DEM":
                q.SetNet(net("RX_G_PAD"))
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(V(162.71 + ox, 1.87 + oy)); t.SetEnd(V(162.71 + ox, 2.83 + oy)); t.SetWidth(FM(0.2)); t.SetLayer(pcbnew.F_Cu); t.SetNet(net("MTX_RF"))
    b.Add(t)
    gone, nets = 0, set()                                               # under the jacks' bodies
    for t in b.GetTracks():                                             # four stitching vias beside the pad's resistors: 0.05 mm further out, for the 0.2 mm of an RF net
        if t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND":
            x, y = mm(t.GetPosition().x) - ox, mm(t.GetPosition().y) - oy
            if min(abs(x - 124.68), abs(x - 125.88)) < 0.02 and min(abs(y - 61.83), abs(y - 63.17)) < 0.02:
                t.SetPosition(V(x + ox, y + oy + math.copysign(0.05, y - 62.5)))
    for f in SI.jacks(b):
        if f.GetReference() in ("J650", "J670"):                        # the two right-angle jacks: REFIN_TAP and ST_LINE are 50 ohm lines there, and stay
            continue
        own = {q.GetNetname() for q in f.Pads()} | {"GND"}
        lay = f.GetLayer()
        sq = SI.square(f)
        for t in list(b.GetTracks()):
            if t.GetNetname() in own or (t.GetClass() != "PCB_VIA" and t.GetLayer() != lay):
                continue
            if sq.Collide(t.GetEffectiveShape(lay), 0):
                nets.add(t.GetNetname())
                b.Delete(t)
                gone += 1
        z = pcbnew.ZONE(b)
        z.SetIsRuleArea(True); z.SetZoneName(TAG); z.SetLayer(lay)
        z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowPads(False); z.SetDoNotAllowZoneFills(False); z.SetDoNotAllowFootprints(False)
        z.AddPolygon(sq.Outline(0))
        b.Add(z)
    print("variant_more: %d parts; %d tracks and vias under the jacks taken up, of %s" % (len(PARTS), gone, " ".join(sorted(nets))))
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(path, b)
    return 0


if __name__ == "__main__":
    sys.exit(main())
