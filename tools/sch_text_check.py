#!/usr/bin/env python3
"""Do any two words of the schematic's PDF overlap? (CLAUDE_PCB.md section 4: "check the exported PDF itself:
pdftotext -bbox gives every word's box; two words whose boxes overlap, or one past the page's frame, fail the
build. The PDF is what Jason reads.")

    python3 tools/sch_text_check.py [schematic.kicad_sch]      default hardware/CostasLink-FMC.kicad_sch

KiCad plots the schematic to build/sch_text/<name>.pdf; pdftotext -bbox gives each word's box, page by page. A word
box holds far more than the glyphs (about 2.6 times the font's size), so two words on neighbouring lines of one note
overlap as boxes: two words count as overlapping when their boxes' centres are less than 0.35 of a box apart
vertically (their glyphs then meet) and the boxes overlap by more than a fifth of the narrower one's width. Pin
numbers and names (the chip symbols' own text, drawn by KiCad inside and beside each symbol) are words like any
other. And no word that stands outside a box of the sheet (a note) may touch it or come nearer than 0.3 mm: a supply's name and
a chip's did, on 2026-12-29, and no pair of words said so. Exit 1 if either is found.
"""
import collections
import html
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import kienv                                                            # noqa: E402


def words(pdf):
    """[(page, title, [(x0, y0, x1, y1, word)])] in points."""
    out = subprocess.run(["pdftotext", "-bbox", pdf, "-"], capture_output=True, text=True).stdout
    pages = []
    for m in re.finditer(r'<page width="([\d.]+)" height="([\d.]+)">(.*?)</page>', out, re.S):
        ws = [(float(a), float(b), float(c), float(d), html.unescape(w)) for a, b, c, d, w in
              re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>', m.group(3))]
        title = next((w for *_, w in ws if w.startswith("File:")), "")
        pages.append((len(pages) + 1, float(m.group(1)), float(m.group(2)), ws))
    return pages


def boxes(path):
    """[(x0, y0, x1, y1, first words)] of a sheet's text boxes, in mm"""
    out = []
    for m in re.finditer(r'\(text_box\s+"((?:[^"\\]|\\.)*)"(.*?)\(size ([\d.]+) ([\d.]+)\)', open(path).read(), re.S):
        x, y = (float(v) for v in re.search(r"\(at ([-\d.]+) ([-\d.]+)", m.group(2)).groups())
        out.append((x, y, x + float(m.group(3)), y + float(m.group(4)), m.group(1)[:30]))
    return out


def touching(ws, bx, gap=0.3):
    """the words (points) that are not in a box (mm) and yet nearer to one than gap: the glyphs are a word's box in width, 1/2.6 of it in height"""
    k, out = 25.4 / 72, []
    for x0, y0, x1, y1, w in ws:
        x0, y0, x1, y1 = x0 * k, y0 * k, x1 * k, y1 * k
        cx, cy, h = (x0 + x1) / 2, (y0 + y1) / 2, (y1 - y0) / 5.2
        if any(a <= cx <= c and b <= cy <= d for a, b, c, d, _ in bx):
            continue
        out += ["%r touches the box %r at (%.0f, %.0f) mm" % (w, t, x0, y0) for a, b, c, d, t in bx if max(a - x1, x0 - c) < gap and max(b - cy - h, cy - h - d) < gap]
    return out


def crowded(bx, gap=1.0):
    """the pairs of boxes with less than gap mm between them: two that touch read as one (six pairs on 2026-12-29, after their texts had grown)"""
    return ["the boxes %r and %r stand %.1f mm apart at (%.0f, %.0f) mm" % (a[4], b[4], max(a[0] - b[2], b[0] - a[2], a[1] - b[3], b[1] - a[3]), b[0], b[1])
            for i, a in enumerate(bx) for b in bx[i + 1:] if max(a[0] - b[2], b[0] - a[2], a[1] - b[3], b[1] - a[3]) < gap]


def upright(w):
    return len(w[4]) >= 4 and w[3] - w[1] > 1.15 * (w[2] - w[0])           # a level word of three thin letters is as tall as it is wide


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    sch = os.path.abspath(args[0]) if args else os.path.join(ROOT, "hardware", "CostasLink-FMC.kicad_sch")
    out_dir = os.path.join(ROOT, "build", "sch_text")
    os.makedirs(out_dir, exist_ok=True)
    pdf = os.path.join(out_dir, os.path.splitext(os.path.basename(sch))[0] + ".pdf")
    kienv.run_cli(["sch", "export", "pdf", "-o", pdf, sch])
    bad = collections.defaultdict(list)
    n_words = n_boxes = 0
    near = collections.defaultdict(list)
    for page, pw, ph, ws in words(pdf):
        n_words += len(ws)
        named = [(x0 + y0, os.path.join(os.path.dirname(sch), w)) for x0, y0, _, _, w in ws if w.endswith(".kicad_sch")]
        sheet = max(named)[1] if named and os.path.exists(max(named)[1]) else None                     # the title block's name, at the bottom right: the first page also names every sheet it holds
        assert sheet, "page %d names no sheet file" % page
        bx = boxes(sheet)
        n_boxes += len(bx)
        near[page] = touching(ws, bx) + crowded(bx)
        # a grid of 20 pt cells, so that each word is tested against its neighbours only
        cells = collections.defaultdict(list)
        for i, (x0, y0, x1, y1, w) in enumerate(ws):
            for cx in range(int(x0 // 20), int(x1 // 20) + 1):
                for cy in range(int(y0 // 20), int(y1 // 20) + 1):
                    cells[(cx, cy)].append(i)
        seen = set()
        for idx in cells.values():
            for a in range(len(idx)):
                for b in range(a + 1, len(idx)):
                    i, j = idx[a], idx[b]
                    if (i, j) in seen:
                        continue
                    seen.add((i, j))
                    A, B = ws[i], ws[j]
                    ox = min(A[2], B[2]) - max(A[0], B[0])
                    oy = min(A[3], B[3]) - max(A[1], B[1])
                    if ox <= 0 or oy <= 0:
                        continue
                    hmin = min(A[3] - A[1], B[3] - B[1])
                    wmin = min(A[2] - A[0], B[2] - B[0])
                    dc = abs((A[1] + A[3]) - (B[1] + B[3])) / 2.0
                    # pdftotext's box is about 2.6 times the font's size (KiCad's stroke font, measured: a 1.0 mm
                    # reference's box is 7.4 pt tall), so two lines of one note, 1.6 sizes apart, overlap by 40 %
                    # of a box and a reference stacked on its value (1.14 sizes) by 56 %. Glyphs meet when their
                    # baselines are less than about one size apart: centres closer than 0.35 of a box.
                    # Two upright words (KiCad turns them by a quarter) are the same rule with the axes exchanged: until 2026-12-29 their neighbours
                    # beside each other were judged by their middles' height, and passed or failed by how large a box the font happened to get.
                    if upright(A) and upright(B):
                        dc, hmin, ox, wmin = abs((A[0] + A[2]) - (B[0] + B[2])) / 2.0, wmin, oy, hmin
                    if dc < 0.35 * hmin and ox > 0.2 * wmin:
                        bad[page].append("%r / %r at (%.0f, %.0f) mm" % (A[4], B[4], A[0] * 25.4 / 72, A[1] * 25.4 / 72))
    for page in sorted(bad):
        print("page %d: %d overlapping word pairs" % (page, len(bad[page])))
        for m in bad[page][:40]:
            print("   " + m)
    for page in sorted(near):
        for m in near[page]:
            print("page %d: %s" % (page, m))
    total, touch = sum(len(v) for v in bad.values()), sum(len(v) for v in near.values())
    print("sch_text_check: %d words on the PDF's pages, %d overlapping pairs; %d boxes, %d touched by a word that is not theirs or by another box" % (n_words, total, n_boxes, touch))
    return 1 if total or touch else 0


if __name__ == "__main__":
    sys.exit(main())
