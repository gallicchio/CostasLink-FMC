#!/usr/bin/env python3
"""Rev C's board from rev B's: the copper that did not have to change stays where it is, to the nanometre.

    python3 tools/revc_eco.py strip  OUT.kicad_pcb     rev B's board with rev C's outline and nets, before any new part
    python3 tools/revc_eco.py shapes OUT.json          every new part's courtyard and pads, for tools/revc_place.py
    python3 tools/revc_eco.py parts  IN.kicad_pcb PLACE.json OUT.kicad_pcb     the new parts at their places
    python3 tools/revc_eco.py lay    IN.kicad_pcb ROUTES.json OUT.kicad_pcb    the new tracks and vias, zones filled

rev B's board is read from its tag's file (hardware/CostasLink-FMC.kicad_pcb of revB-potential-release-2026-12-26), page
offset and all. `strip` does the following, and prints what it did:
  - the outline becomes a T: the board to x = L as before, and a tongue (gen/floorplan.py TONGUE) at its front edge;
  - U660, C660 go; the DC jack and REF IN's and REF OUT's jacks are taken out, to come back as vertical ones;
  - a net whose pads all have one new name is renamed, copper and all;
  - where only some of a net's pads change, each changed pad's copper is taken up back to the first join or other pad
    (branch by branch), and the rest keeps the name most of its pads have; a net that no longer exists loses its copper;
  - the ground planes and pours take the new outline.
"""
import json
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))
if "--inside" not in sys.argv:
    import kienv
    r = subprocess.run(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:], cwd=ROOT, text=True,
                       capture_output=True)
    sys.stdout.write("\n".join(ln for ln in r.stdout.splitlines() if ln.strip() and "Font '" not in ln) + "\n")
    if r.returncode:
        sys.stderr.write(r.stderr[-3000:])
    sys.exit(r.returncode)

import pcbnew                                                           # noqa: E402
import board_info as BI                                                 # noqa: E402
import floorplan as F                                                   # noqa: E402

TAG = "revB-potential-release-2026-12-26"
MODEL = json.load(open(os.path.join(ROOT, "build", "board_input.json")))["parts"]
OX = OY = 25.0                                  # rev B's board on its page (tools/page_fit.py)
mm, nm = pcbnew.ToMM, pcbnew.FromMM
SWAP = ("J350", "J650", "J670")                 # the same reference, another footprint


def P(x, y):
    return pcbnew.VECTOR2I(nm(x + OX), nm(y + OY))


def load_fp(name):
    import kienv
    lib, fn = name.split(":")
    d = os.path.join(BI.HW, "lib", BI.NAME + ".pretty") if lib == BI.NAME else \
        os.path.join(kienv.share(), "footprints", lib + ".pretty")
    fp = pcbnew.FootprintLoad(d, fn)
    if fp is None:
        raise SystemExit("no footprint " + name)
    return fp


def rev_b():
    p = os.path.join(ROOT, "build", "revC", "revB.kicad_pcb")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "wb").write(subprocess.check_output(["git", "show", TAG + ":hardware/CostasLink-FMC.kicad_pcb"], cwd=ROOT))
    return pcbnew.LoadBoard(p)


# ---------------------------------------------------------------------------------------------------------------
def new_net(ref, num):
    d = MODEL.get(ref)
    return (d["pins"].get(num) or "") if d else ""


def layers_of(it):
    if it.GetClass() == "PCB_VIA":
        return None
    return it.GetLayer()


def graph(items, pads):
    """Which copper of one net touches which: item index -> set of indexes (tracks and vias first, then pads)."""
    n = len(items) + len(pads)
    nb = [set() for _ in range(n)]
    ends = []
    for it in items:
        if it.GetClass() == "PCB_VIA":
            ends.append([(it.GetPosition(), None)])
        else:
            ends.append([(it.GetStart(), it.GetLayer()), (it.GetEnd(), it.GetLayer())])
    shapes = {}
    for i, it in enumerate(items):
        for q, lay in ends[i]:
            for j, o in enumerate(items):
                if i == j:
                    continue
                if lay is not None and o.GetClass() != "PCB_VIA" and o.GetLayer() != lay:
                    continue
                if o.HitTest(q, nm(0.02)):
                    nb[i].add(j)
                    nb[j].add(i)
            for k, p in enumerate(pads):
                if lay is not None and not p.IsOnLayer(lay):
                    continue
                if p.HitTest(q):
                    nb[i].add(len(items) + k)
                    nb[len(items) + k].add(i)
    # a pad reached by a track's side or a thicker track's round end
    for k, p in enumerate(pads):
        if not nb[len(items) + k]:
            for i, it in enumerate(items):
                if it.GetClass() != "PCB_VIA" and p.IsOnLayer(it.GetLayer()) and \
                        it.GetEffectiveShape().Collide(p.GetEffectiveShape(it.GetLayer()), 0):
                    nb[i].add(len(items) + k)
                    nb[len(items) + k].add(i)
    return nb


def strip(out):
    b = rev_b()
    outline(b)
    gone = [f for f in b.GetFootprints() if f.GetReference() not in MODEL and not f.GetReference().startswith("H")]
    print("parts gone: " + " ".join(sorted(f.GetReference() for f in gone)))
    by_net = {}
    for t in b.GetTracks():
        by_net.setdefault(t.GetNetname(), []).append(t)
    pads_of = {}
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.GetNetname():
                pads_of.setdefault(p.GetNetname(), []).append((f.GetReference(), p))
    names = {n for d in MODEL.values() for n in d["pins"].values() if n}
    have = {str(n) for n in b.GetNetsByName().keys()}
    for n in sorted(names - have):
        b.Add(pcbnew.NETINFO_ITEM(b, n))
    code = lambda n: b.FindNet(n)
    removed = 0
    for net in sorted(pads_of):
        if net == "GND" or net.startswith("unconnected"):
            continue
        pp = pads_of[net]
        want = [("" if (r == "J350" or r not in MODEL) else new_net(r, p.GetNumber())) for r, p in pp]
        if all(w == net for w in want) and net not in F.REVC_RIP:
            continue
        items = by_net.get(net, [])
        left = [w for w in want if w]
        keep = max(set(left), key=lambda w: (left.count(w), w == net)) if left else (net if net in names else "")
        if net == "ST_LINE":
            for t in items:                      # the long line to R801; its first 7 mm become the switch's place
                t.SetNet(code("INJ_LINE"))
            print("   ST_LINE        -> INJ_LINE, cut below")
            continue
        if net in names and any(w == net for w in want):
            keep = net
        if not keep or net in F.REVC_RIP:
            for t in items:
                b.Delete(t)
            removed += len(items)
            by_net[net] = []
            print("   %-14s copper taken up (%d pieces)" % (net, len(items)))
        else:
            pads = [p for _, p in pp]
            nb = graph(items, pads)
            dead = set()
            for k, w in enumerate(want):
                if w == keep:
                    continue
                front = [i for i in nb[len(items) + k] if i not in dead]
                while front:
                    i = front.pop()
                    if i in dead or i >= len(items):
                        continue
                    # what else hangs on this piece, away from where we came
                    on = [j for j in nb[i] if j not in dead and j != len(items) + k]
                    dead.add(i)
                    if len(on) == 1 and on[0] < len(items):
                        rest = [j for j in nb[on[0]] if j not in dead]
                        if len(rest) <= 1:
                            front.append(on[0])
            for i in dead:
                b.Delete(items[i])
            removed += len(dead)
            kept = [t for i, t in enumerate(items) if i not in dead]
            for t in kept:
                t.SetNet(code(keep))
            by_net[net] = kept
            if keep != net:
                for z in b.Zones():
                    if not z.GetIsRuleArea() and z.GetNetname() == net:
                        z.SetNet(code(keep))
            print("   %-14s -> %-14s %d of %d pieces taken up" % (net, keep, len(dead), len(items)))
    # a pad that was grounded and is no more: the ground copper on it, out to its own via
    for f in b.GetFootprints():
        r = f.GetReference()
        if r not in MODEL or r in SWAP or r.startswith("RN"):
            continue
        for p in f.Pads():
            if p.GetNetname() == "GND" and p.GetNumber() and p.GetNumber() in MODEL[r]["pins"] and new_net(r, p.GetNumber()) != "GND":
                gone_v = 0
                for t in [t for t in by_net["GND"] if t.GetClass() != "PCB_VIA" and p.IsOnLayer(t.GetLayer()) and
                          (p.HitTest(t.GetStart()) or p.HitTest(t.GetEnd()))]:
                    for q in (t.GetStart(), t.GetEnd()):
                        for v in [v for v in by_net["GND"] if v.GetClass() == "PCB_VIA" and v.HitTest(q)]:
                            b.Delete(v)
                            by_net["GND"].remove(v)
                            gone_v += 1
                    by_net["GND"].remove(t)
                    b.Delete(t)
                for v in [v for v in by_net["GND"] if v.GetClass() == "PCB_VIA" and p.HitTest(v.GetPosition())]:
                    b.Delete(v)
                    by_net["GND"].remove(v)
                    gone_v += 1
                print("   %s.%s was ground: its copper and %d vias taken up" % (r, p.GetNumber(), gone_v))
    for f in gone + [f for f in b.GetFootprints() if f.GetReference() in SWAP]:
        b.Delete(f)
    # the ST_LINE copper under the injection switch's place
    x0, y0, x1, y1 = F.REVC_INJ_CUT
    for t in list(b.GetTracks()):
        if t.GetNetname() == "INJ_LINE" and t.GetClass() != "PCB_VIA":
            s, e = t.GetStart(), t.GetEnd()
            pts = [(mm(q.x) - OX, mm(q.y) - OY) for q in (s, e)]
            ins = [x0 <= x <= x1 and y0 <= y <= y1 for x, y in pts]
            if all(ins):
                b.Delete(t)
            elif any(ins):                       # the straight piece down x = 156.6: cut at the box's edge
                far = pts[ins.index(False)]
                t.SetStart(P(far[0], y1))
                t.SetEnd(P(*far))
    for f in b.GetFootprints():
        r = f.GetReference()
        if r in MODEL:
            for p in f.Pads():
                if p.GetNumber():
                    n = new_net(r, p.GetNumber())
                    p.SetNet(code(n) if n else code(""))
            f.SetValue(MODEL[r]["value"])
    x0, y0, x1, y1 = F.REVC_GND_CUT
    for t in list(b.GetTracks()):
        if t.GetNetname() == "GND" and t.GetLayer() in (pcbnew.B_Cu, pcbnew.F_Cu):
            c = t.GetPosition() if t.GetClass() == "PCB_VIA" else t.GetBoundingBox().GetCenter()
            if x0 <= mm(c.x) - OX <= x1 and y0 <= mm(c.y) - OY <= y1 and (t.GetClass() == "PCB_VIA" or t.GetLayer() == pcbnew.B_Cu):
                b.Delete(t)
                removed += 1
    print("tracks and vias taken up: %d" % removed)
    b.Save(out)


def outline(b):
    for d in list(b.GetDrawings()):
        if d.GetLayer() == pcbnew.Edge_Cuts:
            b.Delete(d)
    pts = F.OUTLINE
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        s = pcbnew.PCB_SHAPE(b)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(P(x0, y0))
        s.SetEnd(P(x1, y1))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(nm(0.1))
        b.Add(s)
    n = 0
    for z in b.Zones():
        if not z.GetIsRuleArea() and z.GetNetname() == "GND" and mm(z.Outline().BBox().GetWidth()) > 100:
            ol = z.Outline()
            ol.RemoveAllContours()
            ol.NewOutline()
            for x, y in pts:
                ol.Append(nm(x + OX), nm(y + OY))
            n += 1
    print("outline: %d corners; %d ground zones take it" % (len(pts), n))


def shapes(out):
    b = rev_b()
    have = {f.GetReference() for f in b.GetFootprints()} - set(SWAP)
    res = {}
    for ref, d in MODEL.items():
        if ref in have:
            continue
        o = {"pins": d["pins"], "value": d["value"], "fp": d["fp"], "geo": {}}
        for side in "FB":
            for rot in (0, 90, 180, 270):
                fp = load_fp(d["fp"])
                b.Add(fp)
                fp.SetPosition(pcbnew.VECTOR2I(0, 0))
                if side == "B":
                    fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
                fp.SetOrientationDegrees(rot)
                c = fp.GetCourtyard(pcbnew.B_CrtYd if side == "B" else pcbnew.F_CrtYd).BBox()
                pads = []
                for p in fp.Pads():
                    if not p.GetNumber():        # a paste aperture of a paddle: no copper
                        continue
                    q = p.GetBoundingBox()
                    pads.append([p.GetNumber(), mm(p.GetPosition().x), mm(p.GetPosition().y), mm(q.GetLeft()), mm(q.GetTop()),
                                 mm(q.GetRight()), mm(q.GetBottom()), int(p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH))])
                o["geo"][side + str(rot)] = {"box": [mm(c.GetLeft()), mm(c.GetTop()), mm(c.GetRight()), mm(c.GetBottom())], "pads": pads}
                b.Delete(fp)
        res[ref] = o
    json.dump(res, open(out, "w"))
    print("shapes: %d new parts" % len(res))


def parts(src, place, out):
    b = pcbnew.LoadBoard(src)
    d_ = json.load(open(place))
    pl = d_["place"]
    have = {str(n) for n in b.GetNetsByName().keys()}
    for n in sorted({n for d in MODEL.values() for n in d["pins"].values() if n} - have):
        b.Add(pcbnew.NETINFO_ITEM(b, n))         # KiCad drops a net that nothing uses when it saves
    kill = {(round(x, 3), round(y, 3)) for x, y in d_["kill"]}
    for t in list(b.GetTracks()):
        if t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND" and \
                (round(mm(t.GetPosition().x) - OX, 3), round(mm(t.GetPosition().y) - OY, 3)) in kill:
            b.Delete(t)
    # the tongue's mounting holes
    n = max(int(f.GetReference()[1:]) for f in b.GetFootprints() if f.GetReference().startswith("H") and f.GetReference()[1:].isdigit())
    for k, (x, y) in enumerate(F.HOLES_TONGUE):
        fp = load_fp(BI.NAME + ":MountingHole_2.7mm_Pad4.6")
        fp.SetReference("H%d" % (n + 1 + k))
        fp.SetValue("2.7 mm, grounded")
        fp.SetPosition(P(x, y))
        fp.SetExcludedFromBOM(True)
        fp.SetExcludedFromPosFiles(True)
        for p in fp.Pads():
            p.SetNet(b.FindNet("GND"))
        b.Add(fp)
    for ref, q in sorted(pl.items()):
        d = MODEL[ref]
        fp = load_fp(d["fp"])
        fp.SetReference(ref)
        fp.SetValue(d["value"])
        if d["dnp"]:
            fp.SetDNP(True)
            fp.SetExcludedFromPosFiles(True)
            fp.SetExcludedFromBOM(True)
        b.Add(fp)
        fp.SetPosition(P(q["x"], q["y"]))
        if q["side"] == "B":
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(q["rot"])
        for p in fp.Pads():
            if p.GetNumber():
                w = d["pins"].get(p.GetNumber())
                if p.GetNumber() not in d["pins"]:
                    print("   %s has a pad %s and the model no such pin" % (ref, p.GetNumber()))
                if w:
                    p.SetNet(b.FindNet(w))
        if "SMA_Vertical" in d["fp"]:
            for p in fp.Pads():
                if p.GetNumber() == "1":
                    p.Padstack().SetUnconnectedLayerMode(pcbnew.UNCONNECTED_LAYER_MODE_REMOVE_EXCEPT_START_AND_END)
    b.Save(out)
    print("parts: %d placed, %d holes" % (len(pl), len(F.HOLES_TONGUE)))


class _Pen:
    """What gen/copper.end_launch asks of the router: here it draws straight onto the board."""

    def __init__(self, b):
        self.b = b

    def keepout(self, *a, **k):
        pass

    def _poly_item(self, *a):
        pass

    def track(self, net, layer, p, q, w):
        track(self.b, net, pcbnew.F_Cu, p, q, w)

    def via(self, net, x, y):
        via(self.b, net, x, y)


def track(b, net, layer, p, q, w):
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(pcbnew.VECTOR2I(nm(p[0]), nm(p[1])))
    t.SetEnd(pcbnew.VECTOR2I(nm(q[0]), nm(q[1])))
    t.SetLayer(layer)
    t.SetWidth(nm(w))
    t.SetNet(b.FindNet(net))
    b.Add(t)


def via(b, net, x, y):
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(pcbnew.VECTOR2I(nm(x), nm(y)))
    v.SetWidth(nm(0.45))
    v.SetDrill(nm(0.25))
    v.SetNet(b.FindNet(net))
    b.Add(v)


def pour(b, name, net, layer, pts, prio, clear=0.2):
    z = pcbnew.ZONE(b)
    z.SetLayer(layer)
    z.SetNet(b.FindNet(net))
    ol = z.Outline()
    ol.NewOutline()
    for x, y in pts:
        ol.Append(nm(x + OX), nm(y + OY))
    z.SetAssignedPriority(prio)
    z.SetLocalClearance(nm(clear))
    z.SetMinThickness(nm(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.SetZoneName(name)
    b.Add(z)


def jack_pour(b):
    """The DC jack's pour on the back goes on over the vertical jack's pin: 2.55 A went through 0.5 mm of a 0.30 mm track (tools/neck_check.py, 2026-12-26)."""
    n = 0
    for z in b.Zones():
        if z.GetNetname() == "12V_JACK" and z.IsOnLayer(pcbnew.B_Cu) and not z.GetIsRuleArea():
            r = pcbnew.SHAPE_POLY_SET()
            r.NewOutline()
            for x, y in ((159.0, 31.2), (162.3, 31.2), (162.3, 36.0), (159.0, 36.0)):
                r.Append(P(x, y))
            z.Outline().BooleanAdd(r)
            n += 1
    return n


def relief(b):
    """No ground on In1 under C1681's pad on the line to the pulse stamper's switch, as under every two-pad part's on a 50 ohm net (gen/copper.py rf_relief)."""
    if any(z.GetZoneName() == "relief C1681.1" for z in b.Zones()):
        return
    p = b.FindFootprintByReference("C1681").FindPadByNumber("1").GetBoundingBox()
    z = pcbnew.ZONE(b)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowZoneFills(True)
    for fn in (z.SetDoNotAllowTracks, z.SetDoNotAllowVias, z.SetDoNotAllowPads, z.SetDoNotAllowFootprints):
        fn(False)
    z.SetLayer(pcbnew.In1_Cu)
    ol = z.Outline()
    ol.NewOutline()
    e = nm(0.1)
    for x, y in ((p.GetLeft() - e, p.GetTop() - e), (p.GetRight() + e, p.GetTop() - e), (p.GetRight() + e, p.GetBottom() + e), (p.GetLeft() - e, p.GetBottom() + e)):
        ol.Append(x, y)
    z.SetZoneName("relief C1681.1")
    b.Add(z)


def jack(src, out):
    b = pcbnew.LoadBoard(src)
    n = jack_pour(b)
    relief(b)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(out)
    print("jack: %d pour over the jack's pin" % n)


def pre(src, out):
    """The copper with a drawing of its own: the three end launches (gen/copper.py), the vertical jacks' antipads, the
    pours of gen/floorplan.py REVC_POURS."""
    import copper
    b = pcbnew.LoadBoard(src)
    page = lambda v: (mm(v.x), mm(v.y))
    for f in list(b.GetFootprints()):
        if f.GetReference() in ("J1615", "J1616", "J1617"):
            copper.end_launch(_Pen(b), b, page, f)
        if f.GetReference() in ("J1540", "J1550"):
            z = pcbnew.ZONE(b)
            z.SetIsRuleArea(True)
            z.SetDoNotAllowZoneFills(True)
            for fn in (z.SetDoNotAllowTracks, z.SetDoNotAllowVias, z.SetDoNotAllowPads, z.SetDoNotAllowFootprints):
                fn(False)
            ls = pcbnew.LSET()
            for n in ("In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "In5.Cu", "In6.Cu", "B.Cu"):
                ls.AddLayer(b.GetLayerID(n))
            z.SetLayerSet(ls)
            ol = z.Outline()
            ol.NewOutline()
            x, y = page(f.GetPosition())
            for k in range(48):
                a = 2 * math.pi * k / 48
                ol.Append(nm(x + 2.0 * math.cos(a)), nm(y + 2.0 * math.sin(a)))
            z.SetZoneName("antipad " + f.GetReference())
            b.Add(z)
    jack_pour(b)
    relief(b)
    for name, net, layer, pts, prio in F.REVC_POURS:
        pour(b, name, net, b.GetLayerID(layer), pts, prio)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(out)
    print("pre: launches, antipads, %d pours" % len(F.REVC_POURS))


def trim(pcb, report):
    """Take up the tracks and vias that hang loose by KiCad's own report on this board: what the taken-up copper and the new route left. A spare pin's
    via for a probe stays. (CONNECTIVITY_DATA's own test calls a track loose that ends on another's side, and cut two good joins.)"""
    b, d = pcbnew.LoadBoard(pcb), json.load(open(report))
    ids = {i["uuid"] for v in d["violations"] if v["type"] in ("via_dangling", "track_dangling") for i in v["items"] if "_SPARE" not in i["description"]}
    hit = [t for t in b.GetTracks() if t.m_Uuid.AsString() in ids]
    ends = {}
    for t in b.GetTracks():
        if t.GetClass() != "PCB_VIA":
            ends.setdefault(t.GetNetname(), []).append(t)
    for v in [t for t in hit if t.GetClass() == "PCB_VIA"]:              # tracks of one layer that met on the via's ring meet in its middle from now on
        c = v.GetPosition()
        for t in ends.get(v.GetNetname(), []):
            if v.HitTest(t.GetStart()):
                t.SetStart(c)
            if v.HitTest(t.GetEnd()):
                t.SetEnd(c)
    hit += [t for q in ends.values() for t in q if t.GetStart() == t.GetEnd() and t not in hit]
    # a track loose at one end that another joins part way keeps the part up to that join (2026-12-26: LE_ATT_RX was cut in two)
    pads = {}
    for f in b.GetFootprints():
        for p in f.Pads():
            pads.setdefault(p.GetNetname(), []).append(p)
    kept = 0
    for t in list(hit):
        if t.GetClass() == "PCB_VIA" or t.GetStart() == t.GetEnd():
            continue
        a, z, L = t.GetStart(), t.GetEnd(), t.GetLayer()
        d = z - a
        n2 = float(d.x) ** 2 + float(d.y) ** 2
        us = []
        spots = [q for o in ends.get(t.GetNetname(), []) if o.m_Uuid != t.m_Uuid and o.GetLayer() == L for q in (o.GetStart(), o.GetEnd())]
        spots += [v.GetPosition() for v in b.GetTracks() if v.GetClass() == "PCB_VIA" and v.GetNetname() == t.GetNetname()]
        spots += [p.GetPosition() for p in pads.get(t.GetNetname(), []) if p.IsOnLayer(L)]
        for q in spots:
            if t.HitTest(q):
                us.append(min(1.0, max(0.0, (float(q.x - a.x) * d.x + float(q.y - a.y) * d.y) / n2)))
        for o in ends.get(t.GetNetname(), []):                           # and where this one's own end lies on another
            if o.m_Uuid != t.m_Uuid and o.GetLayer() == L:
                us += [u for u, q in ((0.0, a), (1.0, z)) if o.HitTest(q)]
        if us and (max(us) - min(us)) ** 2 * n2 > float(nm(0.05)) ** 2 and max(us) - min(us) < 0.999:
            lo, hi = min(us), max(us)
            t.SetStart(pcbnew.VECTOR2I(int(a.x + lo * d.x), int(a.y + lo * d.y)))
            t.SetEnd(pcbnew.VECTOR2I(int(a.x + hi * d.x), int(a.y + hi * d.y)))
            hit.remove(t)
            kept += 1
    for t in hit:
        b.Delete(t)
    if hit or kept:
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        b.Save(pcb)
    print("trim: %d loose ends taken up, %d shortened to their last join" % (len(hit), kept))
    return 0 if hit or kept else 3


def lay(src, routes, out):
    b = pcbnew.LoadBoard(src)
    d = json.load(open(routes))
    n = 0
    for t in d["tracks"]:
        track(b, t["net"], b.GetLayerID(t["layer"]), (t["a"][0] + OX, t["a"][1] + OY), (t["b"][0] + OX, t["b"][1] + OY), t["w"])
        n += 1
    for v in d["vias"]:
        via(b, v["net"], v["at"][0] + OX, v["at"][1] + OY)
    # an end inside a via's ring goes on to its middle: KiCad does not count a ring that a layer leaves out as joined by less
    at = {}
    for v in b.GetTracks():
        if v.GetClass() == "PCB_VIA":
            at.setdefault(v.GetNetname(), []).append((mm(v.GetPosition().x), mm(v.GetPosition().y)))
    seen = set()
    for t in d["tracks"]:
        for q in (t["a"], t["b"]):
            x, y = q[0] + OX, q[1] + OY
            for vx, vy in at.get(t["net"], []):
                if 0.002 < math.hypot(vx - x, vy - y) < 0.22 and (t["net"], t["layer"], x, y, vx) not in seen:
                    seen.add((t["net"], t["layer"], x, y, vx))
                    track(b, t["net"], b.GetLayerID(t["layer"]), (x, y), (vx, vy), t["w"])
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(out)
    print("lay: %d tracks, %d vias" % (n, len(d["vias"])))


def courts(src, out):
    b = pcbnew.LoadBoard(src)
    res = []
    for f in b.GetFootprints():
        s = "B" if f.GetLayer() == pcbnew.B_Cu else "F"
        c = f.GetCourtyard(pcbnew.B_CrtYd if s == "B" else pcbnew.F_CrtYd)
        bb = c.BBox() if c.OutlineCount() else f.GetBoundingBox(False)
        th = any(p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH for p in f.Pads())
        q = [p.GetBoundingBox() for p in f.Pads()]
        res.append({"ref": f.GetReference(), "s": s, "th": th,
                    "pads": [[mm(a.GetLeft()) - OX, mm(a.GetTop()) - OY, mm(a.GetRight()) - OX, mm(a.GetBottom()) - OY] for a in q], "box": [mm(bb.GetLeft()) - OX, mm(bb.GetTop()) - OY,
                                                                      mm(bb.GetRight()) - OX, mm(bb.GetBottom()) - OY]})
    json.dump(res, open(out, "w"))


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--inside"]
    sys.exit({"strip": strip, "shapes": shapes, "parts": parts, "courts": courts, "pre": pre, "lay": lay, "trim": trim, "jack": jack}[a[0]](*a[1:]) or 0)
