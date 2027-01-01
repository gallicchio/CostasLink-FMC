"""What is selected at JLCPCB, line by line in the form's own order, and the papers beside the Gerbers.

mfg/make_release.py writes it into FABRICATION_NOTES.txt and stops if tools/check_order_notes.py finds a fault: a line
missing or out of the form's order, a remark longer than the box's 200 characters, or "+-10%" without an impedance table
in the zip. (That file is a copy of ai-pcb-design/tools/order_form/: change it there first.)

    IMPEDANCE_TABLE.txt      goes into the Gerber zip: "Impedance Control: +-10%" asks for it
    JACKS_BY_HAND.txt        for the person who buys and solders the end-launch jacks (gen/board_info.py JACKS_BY_HAND)

Sizes, counts and what stands past which edge come from the board file; docs/ORDER_NOTES.md says why each option is set.
"""
import collections
import json
import math
import os
import re
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, "gen"), os.path.join(ROOT, "tools")]
import board_info as BI                                                 # noqa: E402
import launch_geom as LG                                                # noqa: E402
import netclass as NC                                                   # noqa: E402
import stack as ST                                                      # noqa: E402
from sexp import parse, kids, kid, val                                  # noqa: E402

THICK = (1.45, 1.70)            # mm, finished, at the jacks: their slot is 1.73 (gen/launch_geom.py)
TABLE = "IMPEDANCE_TABLE.txt"
# (width, gap between the legs) of a 100 ohm pair on the outer layers and inside: sim/pair_xsec.py
PAIRS = {"F.Cu": (0.15, 0.15), "B.Cu": (0.15, 0.15), "In2.Cu": (0.12, 0.20), "In5.Cu": (0.12, 0.20)}
REFERENCE = {"F.Cu": "layer 2 (In1.Cu)", "B.Cu": "layer 7 (In6.Cu)", "In2.Cu": "layers 2 and 4 (In1.Cu, In3.Cu)",
             "In5.Cu": "layers 5 and 7 (In4.Cu, In6.Cu)"}


class Board:
    """The board file: its outline, vias, the controlled lines, and the bodies at its edges. mm from the top left."""

    def __init__(self, pcb=None):
        doc = parse(open(pcb or BI.PCB, encoding="utf-8").read())[0]
        xy = lambda n: (float(val(n, 1)), float(val(n, 2)))             # noqa: E731
        edge = [xy(kid(g, k)) for t in ("gr_line", "gr_arc", "gr_rect") for g in kids(doc, t)
                if val(kid(g, "layer"), 1) == "Edge.Cuts" for k in ("start", "mid", "end") if kid(g, k)]
        x0, y0 = min(p[0] for p in edge), min(p[1] for p in edge)
        self.w, self.h = (round(max(p[i] for p in edge) - o, 3) for i, o in ((0, x0), (1, y0)))
        self.vias = collections.Counter((float(val(kid(v, "size"), 1)), float(val(kid(v, "drill"), 1)))
                                        for v in kids(doc, "via"))
        names = {val(n, 1): val(n, 2) for n in kids(doc, "net") if len(n) > 2}
        self.lines = collections.defaultdict(float)                     # (net, layer, width) -> length
        for s in kids(doc, "segment"):
            net = names.get(val(kid(s, "net"), 1), val(kid(s, "net"), 1))
            self.lines[net, val(kid(s, "layer"), 1), float(val(kid(s, "width"), 1))] += math.dist(
                xy(kid(s, "start")), xy(kid(s, "end")))
        self.jacks, self.sides, self.out, holes = [], collections.Counter(), {}, collections.Counter()
        for f in kids(doc, "footprint"):
            at = kid(f, "at")
            (X, Y), a = xy(at), math.radians(-float(val(at, 3)) if len(at) > 3 else 0)
            ref = next(val(p, 2) for p in kids(f, "property") if val(p, 1) == "Reference")
            self.sides[val(kid(f, "layer"), 1)[0]] += "EndLaunch" not in val(f, 1) and not any(q in str(kid(f, "attr") or "") for q in ("exclude_from_pos_files", "dnp"))      # what the CPL places
            if "EndLaunch" in val(f, 1):
                self.jacks.append(ref)
            for p in kids(f, "pad"):
                if val(p, 2) == "thru_hole" and kid(p, "drill"):
                    d = [float(q[1]) for q in kid(p, "drill")[1:] if isinstance(q, tuple) and re.match(r"[\d.]+$", q[1])]
                    holes[max(d)] += 1
            # What of the part passes an edge: its outline on Fab and its silkscreen. The Fab outline alone missed J650 and J670,
            # whose thread is drawn on the silkscreen only. A courtyard counts beyond its usual margin of 0.25 mm.
            past = collections.defaultdict(float)
            for t in ("fp_line", "fp_rect", "fp_poly", "fp_arc", "fp_circle"):
                for g in kids(f, t):
                    margin = {"Fab": 0.0, "SilkS": 0.0, "CrtYd": 0.25}.get(val(kid(g, "layer"), 1)[2:])
                    if margin is None:
                        continue
                    pts = [xy(kid(g, k)) for k in ("start", "mid", "end", "center") if kid(g, k)]
                    r = -margin
                    if t == "fp_circle":                                # (end, center): the centre alone, and the radius
                        r, pts = r + math.dist(*pts), pts[1:]
                    pts += [xy(q) for q in kids(kid(g, "pts"), "xy")] if kid(g, "pts") else []
                    xs = [X + x * math.cos(a) - y * math.sin(a) - x0 for x, y in pts]
                    ys = [Y + x * math.sin(a) + y * math.cos(a) - y0 for x, y in pts]
                    for e, mm in (("left", r - min(xs)), ("top", r - min(ys)), ("right", max(xs) + r - self.w), ("bottom", max(ys) + r - self.h)):
                        if mm > 0.05:
                            past[e] = max(past[e], mm)
            for e, mm in past.items():
                self.out.setdefault(e, []).append((ref, round(mm, 1)))
        self.jacks.sort()
        # copper to the nearer long edge, where the rails go: pours, tracks and vias (the pads there stand further in)
        ys = [(xy(q)[1], 0.0) for z in kids(doc, "zone") for p in kids(z, "filled_polygon") for q in kids(kid(p, "pts"), "xy")]
        ys += [(xy(kid(s, k))[1], float(val(kid(s, "width"), 1)) / 2) for s in kids(doc, "segment") for k in ("start", "end")]
        ys += [(xy(kid(v, "at"))[1], float(val(kid(v, "size"), 1)) / 2) for v in kids(doc, "via")]
        self.copper_in = round(min(min(y - r - y0, y0 + self.h - y - r) for y, r in ys), 2)
        self.pad_holes = holes                                          # plated holes of parts, by their longest size
        small = [d for d in holes if d <= 0.5]
        assert max(d for _, d in self.vias) <= 0.5 and not small, (self.vias, small)    # every via can be filled (JLCPCB: up to 0.5 mm), and no thermal holes


def by_hand():
    return bool(getattr(BI, "JACKS_BY_HAND", False))


def controlled(B):
    """[(layer, kind, width, gap, target, mm, nets)] of the 50 ohm lines and the 100 ohm pairs."""
    pairs = {n for p in json.load(open(os.path.join(ROOT, "build", "board_input.json")))["pairs"] for n in p[:2]}
    out = collections.defaultdict(lambda: [0.0, set()])
    for (net, layer, w), mm in B.lines.items():
        n = net.lstrip("/")
        if n in NC.RF_NETS and not NC.RF_PAIRED.search(n) and layer in ("F.Cu", "B.Cu") and w == NC.RF_W:
            k = (layer, "single, ground beside it", w, NC.RF_GAP, "50 ohm")
        elif n in pairs and layer in PAIRS and w == PAIRS[layer][0]:
            k = (layer, "pair", w, PAIRS[layer][1], "100 ohm")
        else:
            continue
        out[k][0] += mm
        out[k][1].add(n)
    return [k + (v[0], len(v[1])) for k, v in sorted(out.items(), key=lambda t: (ST.COPPER.index(t[0][0]), t[0][1])) if v[0] > 3]


def impedance_table(B):
    rows = controlled(B)
    have = {(r[0], r[1][:4]) for r in rows}
    assert ("F.Cu", "sing") in have and ("F.Cu", "pair") in have, have  # a table with no line in it is no table
    L = ["%s rev %s: IMPEDANCE TABLE" % (BI.NAME, BI.REV), "",
         "Stack-up %s (%.4f mm). Impedance control +-10%%. All sizes in mm. For a pair, the gap is between its two lines." % (
             BI.STACKUP, sum(t for _, _, t in ST.STACKUP)), "",
         "%-14s %-26s %-7s %-6s %-34s %-9s %s" % ("layer", "kind", "width", "gap", "reference", "target", "length")]
    for layer, kind, w, gap, z, mm, n in rows:
        L.append("%-14s %-26s %-7g %-6g %-34s %-9s %.0f, in %d nets" % (
            "%d (%s)" % (ST.COPPER.index(layer) + 1, layer), kind, w, gap, REFERENCE[layer], z, mm, n))
    L += ["", "Only the nets counted here are controlled; other lines of the same widths are not.",
          "If your calculation asks for another width or gap, please ask before you change it: the lines were solved as drawn.",
          "The pads of J1300, J1350, J1615, J1616 and J1617 and the open windows in the inner planes under them are solved too: please leave them as drawn."]
    return "\n".join(L) + "\n"


def holes(B):
    """the vias' drills in words: one size until 2026-12-31, when the DC jack's eFuse got one of 0.4 mm"""
    return " and ".join("%g" % d for d in sorted({d for _, d in B.vias})) + " mm"


def remarks(B):
    n, d = sum(B.vias.values()), holes(B)
    # rev C's outline is a T: the end-launch jacks stand on two short edges, the board's own and the tongue's end, and nothing else passes an edge
    assert set(B.out) == {"right"} and set(dict(B.out["right"])) < set(B.jacks), B.out                      # the long edges stay clear
    rails = "rails ONLY on the 2 LONG edges, by tabs, no V-cut (copper %.1f mm in). X-ray J101 (bottom)." % B.copper_in
    pcb = ("Fill and cap ALL %d vias (%s): many stand in pads. Leave all part holes and slots open. Pads reach the "
           "right short edges (a T) on purpose. Finished thickness there %.2f-%.2f mm." % (n, d, THICK[0], THICK[1]))
    if by_hand():
        asm = "%s: fit nothing, no solder on their pads. %s" % (", ".join(B.jacks), rails[0].upper() + rails[1:])
    else:
        asm = "%s: edge SMAs, right side, solder top AND bottom. %s" % (", ".join(B.jacks), rails[0].upper() + rails[1:])
    assert max(len(pcb), len(asm)) <= 200, (len(pcb), len(asm))
    return pcb, asm


def form(B, boards, assembled):
    """[(section, [(field, value, the form's default or None where ours is the default, why)])]"""
    pcb, asm = remarks(B)
    size = min(B.vias)
    assert size == (0.45, 0.25), size
    count = lambda t: "%d of 200 characters: paste what stands between the quotes" % len(t)                    # noqa: E731
    no = lambda *f: [(x, "No", None, "") for x in f]                    # noqa: E731
    return [
        ("PCB", [
            ("Base Material", "FR-4", None, ""),
            ("Layers", "%d" % ST.N, "2", "in the row High Precision PCB"),
            ("Dimensions", "%g x %g mm" % (B.w, B.h), None, "read from the zip. Another size: stop"),
            ("PCB Qty", "%d" % boards, None if boards == 5 else "5", ""),
            ("Product Type", "Industrial/Consumer electronics", None, "")]),
        ("PCB Specifications", [
            ("Different Design", "1", None, ""),
            ("Delivery Format", "Single PCB", None, ""),
            ("PCB Thickness", "1.6mm", None, "no thicker: the FMC's height, and the edge jacks' slot of 1.73 +-0.20 mm"),
            ("PCB Color", "Green", None, ""),
            ("Silkscreen", "White", None, ""),
            ("Material Type", "FR4 TG155", None, "or better; the form may select it by itself"),
            ("Surface Finish", "ENIG", "OSP", ""),
            ("Gold Thickness", '1 U"', None, "")]),
        ("High-spec Options", [
            ("Outer Copper Weight", "1 oz", None, ""),
            ("Inner Copper Weight", "0.5 oz", None, ""),
            ("Specify Layer Sequence", "No", None, ""),
            ("Specify Stackup", "Yes", "No", ""),
            ("Layer Stackup", BI.STACKUP, "No requirement", "prepreg 0.2104, cores 0.2: compare the dialog"),
            ("Impedance Control", "+-10%", "No requirement", TABLE + ", which it asks for, is in the zip"),
            ("Impedance Test Report", "No", None, ""),
            ("Via Covering", "Epoxy Filled & Capped", None, "vias stand in pads. If the form shows another: set this"),
            ("Via Plating Method (only if the form shows it)", "Not Specified", None, ""),
            ("Min via hole size/diameter", "0.25mm/(0.35/0.4mm)", "0.3mm/(0.4/0.45mm)", "ours are %g mm in %g mm" % (size[1], size[0])),
            ("Board Outline Tolerance", "+-0.2mm (Regular)", None, ""),
            ("Confirm Production file", "Yes", "No", "step 5 says what to look for"),
            ("Mark on PCB", "Remove Mark", None, ""),
            ("Electrical Test", "4-Wire Kelvin Test", "Flying Probe Fully Test", "%d filled vias on eight layers" % sum(B.vias.values()))]
            + no("Gold Fingers", "Castellated Holes", "Press-Fit Hole", "Edge Plating", "Blind Slots", "UL Marking", "Backdrill",
                 "Humidity Indicator Card")
            + [("PCB Remark", '"%s"' % pcb, "empty", count(pcb))]),
        ("PCB Assembly", [
            ("PCB Assembly", "On", "Off", ""),
            ("PCBA Type", "Standard", "Economic", ""),
            ("Assembly Side", "Both Sides", "Top Side", "%d parts on the top, %d on the bottom" % (B.sides["F"], B.sides["B"])),
            ("PCBA Qty", "%d" % assembled, "%d" % boards, ""),
            ("Edge Rails/Fiducials", "Added by JLCPCB", None, "%g mm is under the 70 mm of Standard. The remark says which edges" % B.h),
            ("Confirm Parts Placement", "Yes", "No", "step 4"),
            ("Stencil Storage", "No", None, ""),
            ("Fixture Storage", "No", None, ""),
            ("Parts Selection", "By Customer (Self-Service)", None, "")]),
        ("Advanced Options, row by row, left then right", [
            ("Bake Components", "No", None, ""), ("Photo Confirmation", "No", None, ""),
            ("Board Cleaning", "No", None, ""), ("Conformal Coating", "No", None, ""),
            ("Packaging", "Antistatic bubble film", None, ""), ("Special stencil", "No", None, ""),
            ("Depanel boards & edge rail before delivery", "Yes", "No", ""), ("Solder Paste", "High temp.", None, "lead-free"),
            ("Flying Probe Test", "No", None, ""),
            ("Nitrogen reflow soldering", "Yes", "No", "Samtec strongly recommends it for the FMC connector"),
            ("Function test", "No", None, ""), ("Assembly remark", '"%s"' % asm, "No", count(asm))]),
        ("Stencil", [("Stencil", "Off", None, "the assembly makes its own")]),
        ("NEXT: the page Bill of Materials", [
            ("BOM", "%s_rev%s_bom.csv" % (BI.NAME, BI.REV), None, ""),
            ("CPL", "%s_rev%s_cpl.csv" % (BI.NAME, BI.REV), None, "")]),
    ]


def lines(B, boards, assembled):
    out = ["1. Upload %s_rev%s_gerbers.zip with Add gerber file (or Re-Upload)." % (BI.NAME, BI.REV),
           "2. Set the form from top to bottom. A line marked >> is NOT the form's default: it must be changed.",
           "   Finish all of it, both remarks too, before NEXT: going back to the tab PCB from a later page clears the whole form.", ""]
    for section, rows in form(B, boards, assembled):
        out.append("  " + section)
        for field, value, default, why in rows:
            say = " ".join(x for x in ("NOT %s." % default if default else "", why) if x)
            head = "  %s %s %s" % (">>" if default else "  ", field + " " + "." * (46 - len(field)), value)
            if len(value) > 60:                                         # a remark: alone on its line, the reason under it
                out += [head, " " * 53 + say]
            else:
                out.append((head.ljust(84) + " " + say).rstrip())
        out.append("")
    return out


def wrap(t):
    return textwrap.wrap(t, 130, subsequent_indent="   ")


def after(B, codes, assembled, top):
    """The pages behind the form, and when to stop. top: [(code, what, pieces)] the parts worth reading the quantity of."""
    t = wrap("3. The parts page must say %d parts detected, all confirmed, no shortage. Quantities for %d boards: %s." % (
        codes, assembled, ", ".join("%s (%s) %d" % q for q in top)))
    t += wrap("4. The page Component Placements: hold every part in PLACEMENT_CHECKS.txt against the preview, pin 1 on the board's pin-1 mark, "
              "both sides. Stop if a part stands off its pads or anything is turned.")
    strip = "".join(", with a strip of copper %.2f to %.2f mm in from the edge left across the open window of layer %d there" % (
        LG.EDGE_CLEAR, to, ST.COPPER.index(k) + 1) for k, to in LG.STRIP_TO.items())
    t += wrap("5. The production file, before confirming it. Stop unless: all %d via holes (%s) are among the filled ones; every hole and slot of a part is open, the DC jack J350's "
             "three slots of 0.9 x 3.2 mm too; the pads of %s "
              "still reach the edge%s; rails are on the two long edges only, held by tabs and not by a V-cut; the 50 ohm lines on the top are still %g mm wide." % (
                  sum(B.vias.values()), holes(B), ", ".join(B.jacks), strip, NC.RF_W))
    t += wrap("   For the rails, if they ask: the long edges run 168 mm, up to where the board narrows to its tongue; no part passes any edge but the "
              "edge jacks. Copper stands %.2f mm in from the long edges." % B.copper_in)
    n = sum(B.vias.values()) + sum(B.pad_holes.values())
    t += wrap("6. The cart: %d drilled holes, %.0f thousand a square metre. Over 150 thousand JLCPCB adds a charge: read it there." % (
        n, n / (B.w * B.h * 1e-6) / 1000))
    return t + [""]


def jacks_by_hand(B, assembled):
    """For the person who buys and solders the jacks. Sizes: Amphenol's drawing 132322 and gen/launch_geom.py. Heat and order of
    work: judgement."""
    P = lambda t: textwrap.wrap(t, 118, subsequent_indent="   ")        # noqa: E731
    n = len(B.jacks)
    L = ["%s rev %s: THE %d ANTENNA JACKS OF A BOARD (%s), BOUGHT AND SOLDERED BY HAND" % (BI.NAME, BI.REV, n, ", ".join(B.jacks)), "", "BUY"]
    L += P("- Amphenol RF 132322: SMA end-launch jack, 0.250 inch square flange, for a 0.062 inch board, gold on brass. The number is "
           "complete as it stands. Nothing else fits for certain: the pads and the planes under them were solved for this one.")
    L += P("- %d for %d boards, and 2 more for accidents: %d." % (n * assembled, assembled, n * assembled + 2))
    L += ["", "BEFORE THE FIRST ONE"]
    L += P("- Bring the board up first (docs/BRINGUP.md sections 0 and 1). A board that does not start needs no jacks yet. PA_EN stays low "
           "until TX OUT has its jack and a load.")
    L += P("- Look along the edge: no burr where a jack goes. The jack's slot is 1.73 mm by its drawing, give or take 0.20, and the board %.2f to %.2f: "
           "measure the slot of every jack and try each on, dry. It slides on without force; one that does not goes back." % THICK)
    L += ["", "EACH JACK: five joints"]
    L += P("1. No power. Push the jack on until its flange stands flat against the board's edge, the pin in the middle of the centre pad. "
           "A gap there is a longer ground path and costs match at 6 GHz.")
    L += P("2. Tack one ground leg on the top. Look again: flush, square, the pin on its pad. Then the second leg on the top and both on the bottom.")
    L += P("3. The ground pads run straight into the planes, so they draw much heat: a broad tip, 350 to 380 C (an estimate), flux, and better "
           "still a board warmed from below to 100 C. Solder must flow along the leg and wet the pad, not sit on it as a ball.")
    L += P("4. The centre pin last, with little solder: a thin fillet along the pin. A blob there is capacitance; the gap to the ground beside "
           "it is %.2f mm." % LG.GAP_PAD)
    L += ["", "AFTER"]
    L += P("- An ohmmeter from the pin to the shell: no short at any jack. All five joints whole under a magnifier.")
    return "\n".join(L) + "\n"
