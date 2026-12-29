#!/usr/bin/env python3
"""Settings and deletions that need no routing, applied to a routed board (the generator does the same from now on;
a board routed before a fix gets it here instead of a three-hour re-route):

    python3 tools/post_fixups.py [board.kicad_pcb]           default hardware/CostasLink-FMC.kicad_pcb, in place

1. every through-hole SMA's centre pin without its rings on the inner layers (CLAUDE_PCB.md section 14);
2. vias tented on both faces (a mask opening beside a pad is a bridge);
2b. every date on the silkscreen made the design's date (gen/board_info.py DATE: Prompt 54's revision);
3b. the planes' voids under the end launches with In1's strip of ground at the edge (gen/launch_geom.py STRIP_TO);
3c. a relief window in In1 under each pad of a two-pad part on the transmit/receive switch's three 5.8 GHz lines
    (gen/netclass.py TR_LINES), as the router cuts under the other 50 ohm lines' parts;
3. a ground via with nothing but zones on it (a stitching via: no track ends in it) is removed from a fiducial's
   clear ring (1.6 mm, the mask opening's edge and a margin);
4. the SMA jacks' labels (gen/jack_labels.py: name, direction, limit) in place of the names alone, and the board's
   name and revision moved to the back;
4b. the fiducials' dots on the copper (design review 2026-12-26);
5. every footprint's value as the model now has it (build/board_input.json: a value changed after routing, such as
   R651's 10k to 12k on 2026-11-26, needs no new copper);
6. the silkscreen's marks and references (gen/pin_marks.py): a dot at pin 1 of every part that can be fitted turned
   round and whose own mark is small, covered or printed over; every reference designator beside its own part where
   it covers no pad, no mark and no other text, or not printed;
6b. a 50 ohm net's runs on In2 and In5 narrowed from the top's 0.30 mm to 0.15 mm, which is 50 ohm between planes;
6c. a short track across each join that a net depends on and that is less than 0.05 mm of copper deep
    (tools/thin_joins.py: the router calls a track joined to a pad when they share a 0.1 mm cell);
6d. each footprint's LCSC field, and each unconnected pin on the net name the schematic gives it, so that KiCad's
    schematic parity (tools/parity_check.py) compares like with like;
6e. ground vias in each chip's paddle that has fewer than four, where they clear every other net (tools/paddle_vias.py);
6f. no paste on the pads of a part that is not fitted (design review round 1), nor on an end-launch jack's (2026-12-24:
    it is soldered by hand, by JLCPCB or by us, and paste reflowed without it leaves domes under its legs);
7. the zones refilled, the board saved. Prints what it changed.
"""
import json
import math
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))

if __name__ == "__main__" and "--inside" not in sys.argv:
    import kienv
    sys.exit(subprocess.call(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:], cwd=ROOT))

import pcbnew                                                           # noqa: E402
import board_info as BI                                                 # noqa: E402
import floorplan as F                                                   # noqa: E402


def fiducials(board):
    """Moves every filled netless circle of 1 mm that stands at a fiducial's place on the silkscreen to that side's
    copper. tools/marks_check.py is the gate."""
    n = 0
    for d in board.GetDrawings():
        if d.GetClass() == "PCB_SHAPE" and d.GetShape() == pcbnew.SHAPE_T_CIRCLE and d.IsSolidFill():
            to = {pcbnew.F_SilkS: pcbnew.F_Cu, pcbnew.B_SilkS: pcbnew.B_Cu}.get(d.GetLayer())
            c = d.GetCenter()
            pts = F.FIDUCIALS if to == pcbnew.F_Cu else F.FIDUCIALS_B
            if to is not None and any(math.hypot(pcbnew.ToMM(c.x) - x - ox, pcbnew.ToMM(c.y) - y - oy) < 0.01
                                      for x, y in pts for ox, oy in ((0, 0), (25, 25))):
                d.SetLayer(to)
                n += 1
    return n


def main():
    args = [a for a in sys.argv[1:] if a != "--inside"]
    path = args[0] if args else BI.PCB
    board = pcbnew.LoadBoard(path)
    mm = pcbnew.ToMM
    rings = 0
    for fp in board.GetFootprints():
        fpid = fp.GetFPIDAsString()
        if "SMA" in fpid and "EndLaunch" not in fpid and "D_SMA" not in fpid:
            for pad in fp.Pads():
                if pad.GetNumber() == "1" and pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
                    pad.Padstack().SetUnconnectedLayerMode(pcbnew.UNCONNECTED_LAYER_MODE_REMOVE_EXCEPT_START_AND_END)
                    rings += 1
    ds = board.GetDesignSettings()
    ds.m_TentViasFront = True
    ds.m_TentViasBack = True
    # 2b. the design's date on the silkscreen as gen/board_info.py has it now (Prompt 54: the date is the revision
    # people read; a board routed before the date moved keeps its copper and takes the new date here)
    import re as _re
    dated = 0
    for d in board.GetDrawings():
        if d.GetClass() == "PCB_TEXT" and _re.search(r"\b20\d\d-\d\d-\d\d\b", d.GetText()):
            new = _re.sub(r"\b20\d\d-\d\d-\d\d\b", BI.DATE, d.GetText())
            new = _re.sub(r"\brev [A-Z]\b", "rev " + BI.REV, new)            # rev C's board grew out of rev B's file, and its back said rev B until 2026-12-29
            if new != d.GetText():
                d.SetText(new)
                dated += 1
    print("post_fixups: %d silkscreen texts dated %s, rev %s" % (dated, BI.DATE, BI.REV))
    ends = []
    for t in board.GetTracks():
        if t.GetClass() == "PCB_TRACK":
            for p in (t.GetStart(), t.GetEnd()):
                ends.append((mm(p.x), mm(p.y), t.GetNetname()))
    gone = 0
    for v in list(board.GetTracks()):
        if v.GetClass() != "PCB_VIA" or v.GetNetname() != "GND":
            continue
        x, y = mm(v.GetPosition().x), mm(v.GetPosition().y)
        if not any(math.hypot(x - fx, y - fy) < 1.6 + mm(v.GetWidth(pcbnew.F_Cu)) / 2 + 0.05 for fx, fy in F.FIDUCIALS + F.FIDUCIALS_B):
            continue
        r = mm(v.GetWidth(pcbnew.F_Cu)) / 2
        if any(n == "GND" and math.hypot(ex - x, ey - y) <= r + 1e-3 for ex, ey, n in ends):
            continue                                   # a track's end in it: it carries something, leave it for DRC
        board.Delete(v)            # not Remove: in KiCad 10's Python a removed item's wrapper, once garbage-collected,
        gone += 1                  # leaves the board corrupt (the next GetFootprints() segfaults)
    tapers = 0                             # an end launch's taper zone, kept empty by its own rule area: copper instead
    for z in list(board.Zones()):
        if z.GetZoneName().startswith("launch taper "):
            ol = z.Outline().COutline(0)
            pts = [(mm(ol.CPoint(i).x), mm(ol.CPoint(i).y)) for i in range(ol.PointCount())]
            import copper
            copper.taper_copper(board, z.GetNetname(), pts)
            board.Delete(z)
            tapers += 1
    print("post_fixups: %d end-launch tapers as copper polygons (their zones could not fill)" % tapers)
    # 3b. the voids under the end launches' pads, with the strip of ground that In1 keeps at the board's edge
    # (gen/launch_geom.py STRIP_TO, 2026-12-24). Drawn again only where they are not as the generator draws them now.
    import copper
    import launch_geom as LG
    want = {"" if not LG.STRIP_TO.get(l) else " from %.2f" % LG.STRIP_TO[l] for l in LG.VOID_LAYERS}
    voids = 0
    for fp in board.GetFootprints():
        if "EndLaunch" not in fp.GetFPIDAsString():
            continue
        stem = "launch void " + fp.GetReference()
        have = [z for z in board.Zones() if z.GetZoneName().startswith(stem)]
        if {z.GetZoneName()[len(stem):] for z in have} != want:
            for z in have:
                board.Delete(z)
            voids += copper.launch_voids(board, fp)
    print("post_fixups: %d rule areas drawn under the end launches (In1's strip at the edge)" % voids)
    # 3c. a relief window in In1 under each pad of a two-pad part on the transmit/receive switch's three 5.8 GHz lines
    # (gen/copper.py rf_relief's rule; the router gave it to the nets of RF_NETS, and rev C's lines, laid by
    # tools/revc_eco.py, had none. sim/field/CHAIN_CHECK.md: one 0402 on a 50 ohm line reflects -20 dB over whole In1 and
    # -33 dB over a window; sim/field/TR_SWITCH.md: the ANT line as first laid). With In1 away the pad sees In2, which
    # must be ground there with no track: checked here, because the router's keep-out was never told of these windows.
    import netclass as NCL0
    have = {z.GetZoneName() for z in board.Zones()}
    e, relieved = pcbnew.FromMM(copper.RELIEF_M), 0
    in2 = board.GetLayerID("In2.Cu")
    for fp in board.GetFootprints():
        pads = [p for p in fp.Pads() if p.GetNumber()]
        if len(pads) != 2 or copper.p_th(pads):
            continue
        for p in pads:
            name = "relief %s.%s" % (fp.GetReference(), p.GetNumber())
            if p.GetNetname() not in NCL0.TR_LINES or not p.IsOnLayer(pcbnew.F_Cu) or name in have:
                continue
            bb = p.GetBoundingBox()
            x0, y0, x1, y1 = bb.GetLeft() - e, bb.GetTop() - e, bb.GetRight() + e, bb.GetBottom() + e
            for t in board.GetTracks():
                if t.GetClass() == "PCB_VIA":
                    q, r = t.GetPosition(), t.GetWidth(in2) // 2
                    hit = t.GetNetname() != "GND" and x0 - r < q.x < x1 + r and y0 - r < q.y < y1 + r
                else:
                    a, b_, r = t.GetStart(), t.GetEnd(), t.GetWidth() // 2
                    hit = t.GetLayer() == in2 and max(a.x, b_.x) + r > x0 and min(a.x, b_.x) - r < x1 and \
                        max(a.y, b_.y) + r > y0 and min(a.y, b_.y) - r < y1
                if hit:
                    sys.exit("post_fixups: %s would open In1 over %s on In2 or a via: no window there" % (name, t.GetNetname()))
            if not any(z.GetNetname() == "GND" and not z.GetIsRuleArea() and z.IsOnLayer(in2) and z.HitTestFilledArea(in2, p.GetPosition())
                       for z in board.Zones()):
                sys.exit("post_fixups: %s: no ground on In2 under the pad, so no window in In1" % name)
            z = pcbnew.ZONE(board)
            z.SetIsRuleArea(True)
            z.SetDoNotAllowZoneFills(True)
            for fn in (z.SetDoNotAllowTracks, z.SetDoNotAllowVias, z.SetDoNotAllowPads, z.SetDoNotAllowFootprints):
                fn(False)
            z.SetLayer(pcbnew.In1_Cu)
            ol = z.Outline()
            ol.NewOutline()
            for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
                ol.Append(x, y)
            z.SetZoneName(name)
            board.Add(z)
            relieved += 1
    print("post_fixups: %d relief windows in In1 under the transmit/receive switch's lines' parts" % relieved)
    import jack_labels as JL
    old = JL.remove_old(board, pcbnew)
    back = JL.name_to_back(board, pcbnew, BI.NAME + " rev")
    placed = JL.place(board, pcbnew, (0.0, 0.0, F.TONGUE_X, F.W), F.VOIDS)
    hidden = [r[1] for r in placed if r[0] == "hidden"]
    data = json.load(open(os.path.join(ROOT, "build", "board_input.json")))["parts"]
    values = []
    for fp in board.GetFootprints():
        d = data.get(fp.GetReference())
        if d and d.get("value") and fp.GetValue() != d["value"]:
            values.append("%s %s -> %s" % (fp.GetReference(), fp.GetValue(), d["value"]))
            fp.SetValue(d["value"])
        if d and bool(d.get("dnp")) != bool(fp.IsDNP()):
            # fitted or not, as the model now has it (a part made a place to tune after the routing)
            values.append("%s %s" % (fp.GetReference(), "not fitted" if d.get("dnp") else "fitted"))
            fp.SetDNP(bool(d.get("dnp")))
            fp.SetExcludedFromPosFiles(bool(d.get("dnp")))
            fp.SetExcludedFromBOM(bool(d.get("dnp")))
            if not d.get("dnp"):
                # 6f below took the paste off this part's pads while it was not fitted: it goes back on (2026-12-28, C860 and its three)
                side = pcbnew.F_Paste if fp.GetLayer() == pcbnew.F_Cu else pcbnew.B_Paste
                for pad in fp.Pads():
                    if pad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
                        ls = pad.GetLayerSet()
                        ls.AddLayer(side)
                        pad.SetLayerSet(ls)
    print("post_fixups: %d old jack labels off, %d jack labels on (%d reference designators hidden), name to the back: "
          "%d; values from the model: %s" % (old, len(placed) - 1, hidden[0] if hidden else 0, back,
                                             ", ".join(values) or "none changed"))
    # 6b. A 50 ohm net that left the top keeps its 0.30 mm there, and between planes that is 35 ohm: its runs on In2
    # and In5 are narrowed to 0.15 mm, 50.5 ohm (sim/pair_xsec.py). Narrowing a track about its own centre line
    # cannot bring it nearer anything. (2026-11-27: the transmit detector's input had 15 mm of 35 ohm line on In2.)
    import netclass as NCL
    inner = {board.GetLayerID(n) for n in ("In2.Cu", "In5.Cu")}
    narrowed = {}
    for t in board.GetTracks():
        if t.GetClass() == "PCB_TRACK" and t.GetNetname() in NCL.RF_NETS and t.GetLayer() in inner and mm(t.GetWidth()) > 0.151:
            t.SetWidth(pcbnew.FromMM(0.15))
            narrowed[t.GetNetname()] = narrowed.get(t.GetNetname(), 0.0) + mm(t.GetLength())
    print("post_fixups: 50 ohm nets' runs between planes narrowed to 0.15 mm: %s"
          % (", ".join("%s %.1f mm" % kv for kv in sorted(narrowed.items())) or "none"))
    # 6c. a track across every join that a net depends on and that is only two shapes' edges touching
    import thin_joins
    print("post_fixups: %d thin joins welded with a track across them (tools/thin_joins.py)" % thin_joins.weld(board))
    # 6d. what KiCad's own "update the board from the schematic" would write, so that the two agree pad for pad
    # (tools/parity_check.py): each footprint's LCSC field, and each pin the schematic leaves unconnected on the net
    # name KiCad gives it there, unconnected-(REF-PIN-PadN), read from the schematic's netlist
    model = json.load(open(os.path.join(ROOT, "build", "board_input.json")))["parts"]
    nfield = 0
    for fp in board.GetFootprints():
        p = model.get(fp.GetReference())
        if p and p.get("lcsc") and (not fp.HasField("LCSC") or fp.GetFieldText("LCSC") != p["lcsc"]):
            fp.SetField("LCSC", p["lcsc"])
        # a field added so is visible, on the silkscreen of its part's face: the order codes were printed on the
        # board (rev B, found by DRC's "non-mirrored text on the back layer" on the 12 parts on the back; the audit
        # of 2026-12-01 had asked whether it printed). Hidden, on every footprint, whatever set it.
        if fp.HasField("LCSC"):
            fld = fp.GetField("LCSC")
            if fld.IsVisible():
                fld.SetVisible(False)
            nfield += 1
    import sexp
    unc = {}
    netlist = getattr(BI, "NETLIST", os.path.join(BI.CHECKS, "netlist.net"))
    if os.path.exists(netlist):
        tree = sexp.parse(open(netlist).read())[0]
        for group in sexp.kids(tree, "nets"):
            for net in sexp.kids(group, "net"):
                name = sexp.val(sexp.kid(net, "name"))
                if name.startswith("unconnected-("):
                    for node in sexp.kids(net, "node"):
                        ref = sexp.val(sexp.kid(node, "ref"))
                        # the netlist names a pin of a multi-unit symbol with its unit's letter (J101A); KiCad's
                        # parity check names it with the reference alone (J101): the board takes the parity's form
                        k = len("unconnected-(")
                        unc[(ref, sexp.val(sexp.kid(node, "pin")))] = "unconnected-(" + ref + name[name.index("-", k):]
    nets = board.GetNetsByName()
    nunc = 0
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            name = unc.get((fp.GetReference(), pad.GetNumber()))
            if name and not pad.GetNetname():
                if name not in nets:
                    ni = pcbnew.NETINFO_ITEM(board, name)
                    board.Add(ni)
                    nets = board.GetNetsByName()
                pad.SetNet(nets[name])
                nunc += 1
    print("post_fixups: the LCSC field on %d footprints; %d unconnected pins on the schematic's names for them (of %d "
          "in its netlist)" % (nfield, nunc, len(unc)))
    import pin_marks
    # 4b. each fiducial a dot of copper in its mask opening. A step of 2026-12-24 (3c69f5c) had left the six dots on the
    # silkscreen, and rev B's release and rev C's first had no copper there (design review 2026-12-26, finding 2)
    print("post_fixups: %d fiducials' dots put back on the copper" % fiducials(board))
    print("post_fixups: " + pin_marks.silkscreen(board, pcbnew, keep_hidden=set(JL.JACKS)))
    # 6e. ground vias in every chip's paddle that has fewer than four, where they clear every other net on every
    # layer (S1, 2026-12-08: the PA's paddle had none; tools/paddle_vias.py)
    import paddle_vias
    print("post_fixups: %d ground vias added in paddles (tools/paddle_vias.py)"
          % paddle_vias.add(board, log=lambda s: None))
    # 6f. no solder paste on a part that is not fitted: the stencil would print it on the bare pads and the reflow leave
    # domes there (C775 on the PA's output among them). Design review round 1, 2026-12-16 (Kimi K3.1 Pro's DNP-1): all
    # seven DNP parts' pads were in the paste gerbers. A part fitted later is soldered by hand.
    nopaste = 0
    for fp in board.GetFootprints():
        if fp.IsDNP() or "EndLaunch" in fp.GetFPIDAsString():
            for pad in fp.Pads():
                ls = pad.GetLayerSet()
                if ls.Contains(pcbnew.F_Paste) or ls.Contains(pcbnew.B_Paste):
                    ls.RemoveLayer(pcbnew.F_Paste)
                    ls.RemoveLayer(pcbnew.B_Paste)
                    pad.SetLayerSet(ls)
                    nopaste += 1
    print("post_fixups: paste taken off %d pads of parts not fitted and of the end-launch jacks" % nopaste)
    bare = sorted({fp.GetReference() for fp in board.GetFootprints() if re.match(r"[RCL]\d", fp.GetReference()) and not fp.IsDNP()
                   and any(p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and p.GetNumber() and
                           not (p.GetLayerSet().Contains(pcbnew.F_Paste) or p.GetLayerSet().Contains(pcbnew.B_Paste)) for p in fp.Pads())})
    if bare:
        sys.exit("post_fixups: FAIL: no solder paste on fitted parts: " + ", ".join(bare))
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(path)
    print("post_fixups: %d SMA centre pins without inner rings; vias tented; %d stitching vias out of the fiducials' "
          "rings; zones refilled -> %s" % (rings, gone, os.path.relpath(path, ROOT)))


if __name__ == "__main__":
    main()
