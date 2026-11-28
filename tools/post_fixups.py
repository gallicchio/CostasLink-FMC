#!/usr/bin/env python3
"""Settings and deletions that need no routing, applied to a routed board (the generator does the same from now on;
a board routed before a fix gets it here instead of a three-hour re-route):

    python3 tools/post_fixups.py [board.kicad_pcb]           default hardware/CostasLink-FMC.kicad_pcb, in place

1. every through-hole SMA's centre pin without its rings on the inner layers (CLAUDE_PCB.md section 14);
2. vias tented on both faces (a mask opening beside a pad is a bridge);
3. a ground via with nothing but zones on it (a stitching via: no track ends in it) is removed from a fiducial's
   clear ring (1.6 mm, the mask opening's edge and a margin);
4. the SMA jacks' labels (gen/jack_labels.py: name, direction, limit) in place of the names alone, and the board's
   name and revision moved to the back;
5. every footprint's value as the model now has it (build/board_input.json: a value changed after routing, such as
   R651's 10k to 12k on 2026-11-26, needs no new copper);
6. the silkscreen's marks and references (gen/pin_marks.py): a dot at pin 1 of every part that can be fitted turned
   round and whose own mark is small, covered or printed over; every reference designator beside its own part where
   it covers no pad, no mark and no other text, or not printed;
6b. a 50 ohm net's runs on In2 and In5 narrowed from the top's 0.30 mm to 0.15 mm, which is 50 ohm between planes;
6c. a short track across each join that a net depends on and that is less than 0.05 mm of copper deep
    (tools/thin_joins.py: the router calls a track joined to a pad when they share a 0.1 mm cell);
7. the zones refilled, the board saved. Prints what it changed.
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

if __name__ == "__main__" and "--inside" not in sys.argv:
    import kienv
    sys.exit(subprocess.call(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:], cwd=ROOT))

import pcbnew                                                           # noqa: E402
import board_info as BI                                                 # noqa: E402
import floorplan as F                                                   # noqa: E402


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
        if not any(math.hypot(x - fx, y - fy) < 1.6 + mm(v.GetWidth(pcbnew.F_Cu)) / 2 + 0.05 for fx, fy in F.FIDUCIALS):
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
    import jack_labels as JL
    old = JL.remove_old(board, pcbnew)
    back = JL.name_to_back(board, pcbnew, BI.NAME + " rev")
    placed = JL.place(board, pcbnew, (0.0, 0.0, F.L, F.W))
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
    import pin_marks
    print("post_fixups: " + pin_marks.silkscreen(board, pcbnew, keep_hidden=set(JL.JACKS)))
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(path)
    print("post_fixups: %d SMA centre pins without inner rings; vias tented; %d stitching vias out of the fiducials' "
          "rings; zones refilled -> %s" % (rings, gone, os.path.relpath(path, ROOT)))


if __name__ == "__main__":
    main()
