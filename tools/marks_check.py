#!/usr/bin/env python3
"""The marks a machine and a person look for: copper in every fiducial, no silkscreen text off the board or cut by a mask opening, and the right revision and date printed.

    python3 tools/marks_check.py [board.kicad_pcb]             exit 1 at a fault
    python3 tools/marks_check.py [board.kicad_pcb] --planted   the check must find six planted faults

A fiducial of gen/floorplan.py wants, on its own side, a filled circle of 1 mm on the copper with no net, a mask opening
of 3 mm round it, and no silkscreen in that opening. Every visible silkscreen text must lie whole inside the outline: a
board that is not a rectangle has corners of its bounding box that are air. And none may lose a stroke to a mask opening, a
pad's or a drawn one: JLCPCB prints nothing there (the DC jack's "11-15V" lost its top to the shield's solder line). All these faults were in the release candidate of
2026-12-26 (the first in rev B's too) and no gate looked: design-reviews/2026-12-26_Claude-Opus-5.6, findings 2, 6 and 14. The back of the board must say this revision and every date must be the design's: rev C's
board grew out of rev B's file and was printed "rev B" until 2026-12-29, through every gate.
"""
import math
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))
if "--inside" not in sys.argv:
    import kienv
    sys.exit(subprocess.call(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:], cwd=ROOT))

import pcbnew                                                           # noqa: E402
import board_info as BI                                                 # noqa: E402
import floorplan as F                                                   # noqa: E402
import pin_marks as PM                                                  # noqa: E402

mm = pcbnew.ToMM
CUT = 0.03                 # of a text's ink: a nick in a stroke is read over; the DC jack's second line has two (2 %), and no place near it is clear


def origin(board):
    """The page's offset: the outline's corner is at the generator's 0, 0 (tools/page_fit.py)."""
    ol = pcbnew.SHAPE_POLY_SET()
    if not board.GetBoardPolygonOutlines(ol, False):
        sys.exit("marks_check: the outline is not closed")
    return ol, mm(ol.BBox().GetLeft()), mm(ol.BBox().GetTop())


def faults(board):
    ol, ox, oy = origin(board)
    out = []
    shapes = [d for d in board.GetDrawings() if d.GetClass() == "PCB_SHAPE"]
    for side, pts, cu, mask, silk in (("top", F.FIDUCIALS, pcbnew.F_Cu, pcbnew.F_Mask, pcbnew.F_SilkS),
                                      ("bottom", F.FIDUCIALS_B, pcbnew.B_Cu, pcbnew.B_Mask, pcbnew.B_SilkS)):
        for x, y in pts:
            def at(layer, r):
                return [d for d in shapes if d.GetLayer() == layer and d.GetShape() == pcbnew.SHAPE_T_CIRCLE and d.IsSolidFill() and abs(mm(d.GetRadius()) - r) < 0.02
                        and math.hypot(mm(d.GetCenter().x) - ox - x, mm(d.GetCenter().y) - oy - y) < 0.01]
            who = "fiducial %s %g, %g" % (side, x, y)
            if len(at(cu, 0.5)) != 1:
                out.append(who + ": no 1 mm dot of copper")
            if len(at(mask, 1.5)) != 1:
                out.append(who + ": no 3 mm mask opening")
            for d in shapes:
                if d.GetLayer() == silk:
                    b = d.GetBoundingBox()
                    dx, dy = (max(mm(lo) - o - c, 0, c - mm(hi) + o) for lo, hi, o, c in ((b.GetLeft(), b.GetRight(), ox, x), (b.GetTop(), b.GetBottom(), oy, y)))
                    if math.hypot(dx, dy) < 1.5 and d.GetShape() == pcbnew.SHAPE_T_CIRCLE:
                        out.append(who + ": silkscreen in its opening")
    texts = [(fp.GetReference(), t) for fp in board.GetFootprints() for t in [fp.Reference(), fp.Value()] + [g for g in fp.GraphicalItems() if g.GetClass() == "PCB_TEXT"]]
    texts += [("the board's own", d) for d in board.GetDrawings() if d.GetClass() == "PCB_TEXT"]
    n = 0
    holes = {pcbnew.F_SilkS: [], pcbnew.B_SilkS: []}
    for silk, mask, cu in ((pcbnew.F_SilkS, pcbnew.F_Mask, pcbnew.F_Cu), (pcbnew.B_SilkS, pcbnew.B_Mask, pcbnew.B_Cu)):
        for d in shapes + [g for fp in board.GetFootprints() for g in fp.GraphicalItems() if g.GetClass() == "PCB_SHAPE"]:
            if d.IsOnLayer(mask):
                s = pcbnew.SHAPE_POLY_SET()
                d.TransformShapeToPolygon(s, mask, 0, pcbnew.FromMM(0.01), pcbnew.ERROR_INSIDE)
                holes[silk].append(("a drawn opening", d.GetBoundingBox(), s))
        for fp in board.GetFootprints():
            for p in fp.Pads():
                if p.IsOnLayer(mask):
                    s = pcbnew.SHAPE_POLY_SET()
                    p.TransformShapeToPolygon(s, cu, 0, pcbnew.FromMM(0.01), pcbnew.ERROR_INSIDE)
                    holes[silk].append(("%s.%s" % (fp.GetReference(), p.GetNumber()), p.GetBoundingBox(), s))
    for ref, t in texts:
        if t.IsVisible() and t.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):
            n += 1
            b = t.GetBoundingBox()
            s, cut, by = None, 0.0, []
            for who, hb, h in holes[t.GetLayer()]:
                if hb.Intersects(b):
                    if s is None:
                        s = pcbnew.SHAPE_POLY_SET()
                        t.TransformTextToPolySet(s, 0, pcbnew.FromMM(0.01), pcbnew.ERROR_INSIDE)
                    q = pcbnew.SHAPE_POLY_SET(s)
                    q.BooleanIntersection(h)
                    if q.Area() > 0:
                        cut += q.Area() / s.Area()
                        by.append(who)
            if cut > CUT:
                out.append("%s: the text '%s' is cut by %s: %.0f %% of its ink" % (ref, t.GetText().replace("\n", " / "), ", ".join(by), 100 * cut))
            if not PM.on_board(ol, [mm(b.GetLeft()), mm(b.GetTop()), mm(b.GetRight()), mm(b.GetBottom())], pcbnew):
                out.append("%s: the text '%s' is not whole on the board: x %.1f to %.1f, y %.1f to %.1f"
                           % (ref, t.GetText(), mm(b.GetLeft()) - ox, mm(b.GetRight()) - ox, mm(b.GetTop()) - oy, mm(b.GetBottom()) - oy))
    own = [t.GetText() for ref, t in texts if ref == "the board's own" and t.IsVisible() and t.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS)]
    revs = [r for s in own for r in re.findall(r"\b[Rr]ev\.? ?([A-Z])\b", s)]
    out += ["the board prints rev %s, the design is rev %s" % (r, BI.REV) for r in revs if r != BI.REV] + ([] if revs else ["no revision printed on the board"])
    dates = [d for s in own for d in re.findall(r"\b20\d\d-\d\d-\d\d\b", s)]
    out += ["the board prints the date %s, the design's is %s" % (d, BI.DATE) for d in dates if d != BI.DATE] + ([] if dates else ["no date printed on the board"])
    return out, len(F.FIDUCIALS) + len(F.FIDUCIALS_B), n


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    board = pcbnew.LoadBoard(args[0] if args else BI.PCB)
    bad, nf, nt = faults(board)
    for ln in bad:
        print("  FAIL " + ln)
    print("marks_check: %d fiducials and %d silkscreen texts looked at, %d faults" % (nf, nt, len(bad)))
    if "--planted" not in sys.argv:
        return 1 if bad else 0
    ol, ox, oy = origin(board)
    dot = next(d for d in board.GetDrawings() if d.GetClass() == "PCB_SHAPE" and d.GetLayer() == pcbnew.F_Cu and d.GetShape() == pcbnew.SHAPE_T_CIRCLE)
    text = next(fp.Reference() for fp in board.GetFootprints() if fp.Reference().IsVisible() and fp.Reference().GetLayer() == pcbnew.F_SilkS)
    home, found = text.GetPosition(), 0
    pad = max((p for fp in board.GetFootprints() for p in fp.Pads() if p.IsOnLayer(pcbnew.F_Mask)), key=lambda p: p.GetSize().x * p.GetSize().y)
    name = next(d for d in board.GetDrawings() if d.GetClass() == "PCB_TEXT" and re.search(r"\brev [A-Z]\b", d.GetText()) and re.search(r"\d{4}-\d\d-\d\d", d.GetText()))
    said = name.GetText()
    ends = F.TONGUE_X if hasattr(F, "TONGUE_X") else F.L
    for what, do, undo, sign in (
            ("a dot moved to the silkscreen", lambda: dot.SetLayer(pcbnew.F_SilkS), lambda: dot.SetLayer(pcbnew.F_Cu), "no 1 mm dot"),
            ("a reference in the air beside the tongue", lambda: text.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(ox + ends - 12), pcbnew.FromMM(oy + 5))), lambda: text.SetPosition(home), "not whole"),
            ("a reference over the board's edge", lambda: text.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(ox + 20), pcbnew.FromMM(oy + 0.2))), lambda: text.SetPosition(home), "not whole"),
            ("a reference on a pad", lambda: text.SetPosition(pad.GetPosition()), lambda: text.SetPosition(home), "is cut by"),
            ("another revision's letter", lambda: name.SetText(re.sub(r"\brev [A-Z]\b", "rev Z", said)), lambda: name.SetText(said), "prints rev Z"),
            ("an old date", lambda: name.SetText(re.sub(r"\d{4}-\d\d-\d\d", "2020-01-01", said)), lambda: name.SetText(said), "the date 2020-01-01")):
        do()
        new = [ln for ln in faults(board)[0] if ln not in bad and sign in ln]
        undo()
        found += bool(new)
        print("  %-42s %s" % (what, "found: " + new[0] if new else "MISSED"))
    print("marks_check: the planted faults: %d of 6 found" % found)
    return 0 if found == 6 and not bad else 1


if __name__ == "__main__":
    sys.exit(main())
