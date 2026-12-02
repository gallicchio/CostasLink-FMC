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
other. Exit 1 if any overlap is found.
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


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    sch = os.path.abspath(args[0]) if args else os.path.join(ROOT, "hardware", "CostasLink-FMC.kicad_sch")
    out_dir = os.path.join(ROOT, "build", "sch_text")
    os.makedirs(out_dir, exist_ok=True)
    pdf = os.path.join(out_dir, os.path.splitext(os.path.basename(sch))[0] + ".pdf")
    kienv.run_cli(["sch", "export", "pdf", "-o", pdf, sch])
    bad = collections.defaultdict(list)
    n_words = 0
    for page, pw, ph, ws in words(pdf):
        n_words += len(ws)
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
                    if dc < 0.35 * hmin and ox > 0.2 * wmin:
                        bad[page].append("%r / %r at (%.0f, %.0f) mm" % (A[4], B[4], A[0] * 25.4 / 72, A[1] * 25.4 / 72))
    for page in sorted(bad):
        print("page %d: %d overlapping word pairs" % (page, len(bad[page])))
        for m in bad[page][:40]:
            print("   " + m)
    total = sum(len(v) for v in bad.values())
    print("sch_text_check: %d words on the PDF's pages, %d overlapping pairs" % (n_words, total))
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
