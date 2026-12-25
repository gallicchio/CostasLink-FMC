#!/usr/bin/env python3
"""Put the board on its page: a page the board's size plus margins, the board just inside them, the title block
filled in. (Jason, Prompt 46: "Make the 'sheet' of the PCB the correct size and move the PCB to fit just within
the margins of the PCB sheet", as ~/pcbs/ECP5-2ADC-2DAC's board is: 25 mm round the board, 50 mm under it for the
title block.)

    python3 tools/page_fit.py [board.kicad_pcb]           fit (in place)
    python3 tools/page_fit.py --undo [board.kicad_pcb]    back to the generator's frame (the board's corner at 0, 0)

The generator and every tool that reads the floorplan's coordinates work with the board's corner at (0, 0); the
shipped board is moved only as the release's last step before plotting (tools/final_checks.py undoes it first and
fits it again at the end). The drill/aux origin and the grid origin move with the board (at its lower-left corner,
where the placement file's coordinates start), and the release
plots against that origin (mfg/make_release.py --use-drill-file-origin), so the Gerbers, the drill file and the
placement file carry the same numbers wherever the board stands on its page.
"""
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

MARGIN, BOTTOM = 25.0, 50.0           # mm round the board; under it, where KiCad's title block stands


def outline(board):
    """The board outline's (x0, y0, w, h) in mm. (BOX2I.Merge through SWIG corrupted the heap: plain numbers.)"""
    xs, ys = [], []
    for d in board.GetDrawings():
        if d.GetLayer() == pcbnew.Edge_Cuts:
            b = d.GetBoundingBox()
            hw = d.GetWidth() // 2                       # the box holds the line's width: the outline is its middle
            xs += [b.GetLeft() + hw, b.GetRight() - hw]
            ys += [b.GetTop() + hw, b.GetBottom() - hw]
    x0, y0 = pcbnew.ToMM(min(xs)), pcbnew.ToMM(min(ys))
    return x0, y0, pcbnew.ToMM(max(xs)) - x0, pcbnew.ToMM(max(ys)) - y0


def move_all(board, dx, dy):
    v = pcbnew.VECTOR2I(pcbnew.FromMM(dx), pcbnew.FromMM(dy))
    for coll in (board.GetFootprints(), board.GetTracks(), board.Zones(), board.GetDrawings()):
        for it in coll:
            it.Move(v)
    for m in board.Markers():
        m.Move(v)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = os.path.abspath(args[0]) if args else BI.PCB
    board = pcbnew.LoadBoard(path)
    ds = board.GetDesignSettings()
    x0, y0, w, h = outline(board)
    # the origins stand at the board's lower-left corner (the placement file's Y counts up from it) and move with it
    aux = ds.GetAuxOrigin()
    ax, ay = pcbnew.ToMM(aux.x) - x0, pcbnew.ToMM(aux.y) - y0

    def origins(cx, cy):
        v = pcbnew.VECTOR2I(pcbnew.FromMM(cx + ax), pcbnew.FromMM(cy + ay))
        ds.SetAuxOrigin(v)
        ds.SetGridOrigin(v)
    if "--undo" in sys.argv:
        if abs(x0) < 1e-6 and abs(y0) < 1e-6:
            print("page_fit: the board is already in the generator's frame")
            return 0
        move_all(board, -x0, -y0)
        origins(0.0, 0.0)
        board.Save(path)
        print("page_fit: moved back by (%.2f, %.2f) mm to the generator's frame" % (-x0, -y0))
        return 0
    if abs(x0 - MARGIN) < 1e-6 and abs(y0 - MARGIN) < 1e-6:
        print("page_fit: already on its page")
        return 0
    move_all(board, MARGIN - x0, MARGIN - y0)
    origins(MARGIN, MARGIN)
    pw, ph = w + 2 * MARGIN, h + MARGIN + BOTTOM
    board.Save(path)
    # the page and the title block, in the file (KiCad 10's Python has no PAGE_INFO)
    txt = open(path).read()
    txt, n = re.subn(r'\(paper "[^"]*"(?: [\d.]+ [\d.]+)?(?: portrait)?\)', '(paper "User" %.2f %.2f)' % (pw, ph), txt, count=1)
    assert n == 1
    open(path, "w").write(txt)
    import board_facts                   # the title block (the design's date, not the day of the run) and the stack-up
    board_facts.write(path)
    print("page_fit: the %.1f x %.1f mm board at (%.0f, %.0f) on a %.1f x %.1f mm page; the origins at its lower-left "
          "corner" % (w, h, MARGIN, MARGIN, pw, ph))
    return 0


if __name__ == "__main__":
    sys.exit(main())
