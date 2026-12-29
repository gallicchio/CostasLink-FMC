#!/usr/bin/env python3
"""Do the schematic's comments speak of parts, nets and chips that are there? Every text on every sheet is read: each name of a part (R650, U401),
each net (CLK_SEL), each maker's number (TPS259470A) has to be in KiCad's netlist of the same drawing, a part or a chip on the same sheet unless the text
says where it is.

    python3 tools/sch_words_check.py [hardware folder]      exit 1 if a name is not there
    python3 tools/sch_words_check.py --planted               three wrong names must be found

It cannot tell whether a sentence is true. On 2026-12-29 it was written because a box spoke of C1, R2 and C2, a data sheet's names, beside parts called C531 to
R525, and because the sheet drew R700 to R727 where the board has RN700 to RN721.
"""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from sexp import parse, kids, kid, val                                  # noqa: E402

PART = re.compile(r"\b(?:RN|FB|TH|[RCLUQDJYHT])\d{1,4}[A-D]?\b")
NET = re.compile(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\b")
CHIP = re.compile(r"\b[A-Z]{2,}[0-9][A-Z0-9+-]{2,}\b")
# names that are no part, net or chip of this board, and why they may stand in a comment
WORDS = {"J4": "the ZCU102's second FMC connector", "TLV3604": "the usual fast comparator, compared with ours", "GBTCLK0": "the standard's name of two pins",
         "ZCU102": "the FPGA board it is made for first"}
LA = re.compile(r"^LA\d\d$")


def read(hw):
    t = parse(open(os.path.join(hw, "checks", "netlist.net"), encoding="utf-8").read())[0]
    parts, nets, pins = {}, set(), set()
    for c in kids(kid(t, "components"), "comp"):
        sheet = [val(kid(p, "value")) for p in kids(c, "property") if val(kid(p, "name")) == "Sheetfile"]
        parts[val(kid(c, "ref"))] = (val(kid(c, "value")) or "", (sheet or [""])[0].replace(".kicad_sch", ""))
    for n in kids(kid(t, "nets"), "net"):
        nets.add(val(kid(n, "name")).split("/")[-1])
        for x in kids(n, "node"):
            f = kid(x, "pinfunction")
            if f is not None:
                pins.add(re.sub(r"_[A-Z]*\d+$", "", val(f)))
    return parts, nets, pins


def texts(path):
    s = open(path, encoding="utf-8").read()
    for m in re.finditer(r'\((?:text|text_box) "((?:[^"\\]|\\.)*)"', s):
        yield m.group(1).replace("\\n", "\n").replace('\\"', '"')


def check(sheets, parts, nets, pins):
    """sheets: {name: [text]}. The names that are not there: [(sheet, name, the text's first words, why)]"""
    bad = []
    stems = {n[:-2] for n in nets if n.endswith(("_P", "_N"))}
    values = {v for v, _ in parts.values()}
    for sheet, ts in sheets.items():
        for t in ts:
            flat = re.sub(r"\s+", " ", t)
            first = flat[:50]
            for m in PART.finditer(flat):
                r = m.group(0)
                if r in WORDS or r in pins:
                    continue
                k = r if r in parts else r.rstrip("ABCD")
                if k not in parts:
                    bad.append((sheet, r, first, "no such part"))
                elif sheet in {s for _, s in parts.values()} and parts[k][1] != sheet and not re.search(r"sheet|page|receiver|transmitter|radio|power", flat):
                    bad.append((sheet, r, first, "stands on the sheet %s, and the text does not say so" % parts[k][1]))
            for m in NET.finditer(flat):
                n = m.group(0)
                if not (n in nets or n in pins or n in stems or n in WORDS or any(x.startswith(n) for x in nets)):
                    bad.append((sheet, n, first, "no such net or pin"))
            for m in CHIP.finditer(flat):
                c = m.group(0).rstrip("-+")
                if PART.fullmatch(c) or LA.match(c) or c in WORDS or c in nets or c in pins or any(x.startswith(c) for x in nets):
                    continue
                if not any(v.upper().startswith(c) or len(v) > 5 and c.startswith(re.split(r"[ -]", v.upper())[0]) for v in values):
                    bad.append((sheet, c, first, "no chip of that name"))
    return bad


def main(argv):
    hw = next((a for a in argv if not a.startswith("--")), os.path.join(ROOT, "hardware"))
    parts, nets, pins = read(hw)
    sheets = {os.path.basename(f)[:-10]: list(texts(f)) for f in sorted(glob.glob(os.path.join(hw, "*.kicad_sch")))}
    if "--planted" in argv:
        n0 = len(check(sheets, parts, nets, pins))
        for sheet, t in (("rx", "R9999 sets the level"), ("io", "XLT_OF_N goes low"), ("power", "TPS7A99, a quiet regulator")):
            got = len(check(dict(sheets, **{sheet: sheets[sheet] + [t]}), parts, nets, pins)) - n0
            print("  %s  %r on %s" % ("found    " if got else "NOT FOUND", t, sheet))
            if not got:
                return 1
        return 0
    bad = check(sheets, parts, nets, pins)
    for b in bad:
        print("  %-14s %-16s %-52r %s" % (b[0], b[1], b[2], b[3]))
    print("sch_words_check: %d texts on %d sheets; %d names that are not there" % (sum(map(len, sheets.values())), len(sheets), len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
