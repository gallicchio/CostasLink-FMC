"""Every external connector's label on the silkscreen of its own face: what it is, in or out, and the voltage or power
it must be kept to (Jason, Prompts 22 and 28).

Used by gen/board.py when the board is made, and by tools/post_fixups.py on a routed board (silkscreen needs no
routing). Each limit's source is docs/DESIGN_NOTES.md section 14, "The jacks and their limits".

Placement: each label is a two-line block of 0.9 mm text beside its own connector (8 points a millimetre away from it),
where it covers no pad (a mask opening clips silk), as little as it can of any part's courtyard (silk under a body
cannot be read once the board is built), no connector, no other label and no board text; horizontal or turned 90
degrees, wholly on the board, and 2.5 mm nearer its own connector than any other. Where the parts round a connector
leave no room, the label stands off and a silk arrow points to it. Reference designators give way: any a label covers
is hidden, and the connectors' own (J1000 ...) are hidden, since the label says more (Jason, 2026-11-26: cosmetic silk
is fine; the connectors' labels matter most). A connector on the back (the FMC's) is labelled on the back, mirrored.
"""
JACKS = {
    "J1300": ("TX OUT +20dBm", "DC OUT 10-15V"),
    "J1350": ("RX IN +16dBm MAX", "DC OUT 10-15V"),
    # rev C: the switch's three jacks on the tongue. 27 dBm is the HMC8038's limit when it switches under power, at 85 C
    "J1615": ("T/R ANT", "+27dBm MAX"),
    "J1616": ("T/R TX IN", "+27dBm MAX"),
    "J1617": ("T/R RX OUT", "TO RX IN"),
    "J1540": ("CLK OUT 3.3V NOT ZCU102 J4",),      # made of OUT4 and OUT5: where those are not wired, these are dead
    "J1550": ("PPS OUT 3.3V NOT ZCU102 J4",),
    # D+2 (Prompt 83): seven single-threshold inputs (rev C: six, no IN3), six single-ended outputs; those not on ZCU102 J4 say so
    "J1000": ("IN0", "-2..+5V"),
    "J1010": ("IN1", "-2..+5V"),
    "J1020": ("IN2 1PPS", "-2..+5V"),
    "J1040": ("IN4 -2..+5V NOT ZCU102 J4",),            # one line under its own jack (AT)
    "J1050": ("IN5 -2..+5V NOT ZCU102 J4",),
    "J1060": ("IN6", "-2..+5V", "NOT ZCU102 J4"),
    "J1100": ("OUT0", "5V"),
    "J1110": ("OUT1", "5V"),
    "J1120": ("OUT2", "5V"),
    "J1130": ("OUT3", "5V"),
    "J1140": ("OUT4", "5V", "NOT ZCU102 J4"),
    "J1150": ("OUT5", "5V", "NOT ZCU102 J4"),
    "J650": ("REF IN 10MHz", "-2..+2.5V"),  # the frequency and the level first (Jason, Prompt 54)
    "J670": ("REF OUT", "3.3V"),       # the level, not the family (Jason, Prompt 54)
    # 10.5 V is the true floor; a clipped leading "1" must not read "0.5". 3 A: the radio's 1.05 A at most and the two
    # antenna feeds' 0.5 A each, with room. It is needed only for the antenna feeds (Jason, Prompt 54)
    "J350": ("DC IN 11-15V 3A", "Antenna Bias-T DC"),    # Jason's words (Prompt 55)
    "J101": ("FMC LPC", "IN 12V, VADJ 1.8/2.5V"),
    "J1400": ("FAN 12V", "1: GND"),                # a PC fan's plug, 3 or 4 pins (Prompt 63)
}
# Labels whose place is set by hand, (x, y, angle) of their centre in the generator's frame (Prompt 63: the fan header
# took the gap under the DC jack where its label stood, and no clear patch of 13 x 3 mm is left within 12 mm of the
# jack; the jack's eFuse moved 0.85 mm west so that its label stands on end in the strip between them, and the fan's
# stands on end beside the header's pin 1. Rev C: the DC jack stands up elsewhere and has room for its label again)
import floorplan as _F      # (D+2: the two hand places moved with the block east of the band)
AT = {"J1400": (_F.bx(106.85), 43.8, 90),
      # until 2026-12-29 these two stood on end between the rows, 10 mm from two outputs and 12 mm from their own jacks, with no arrow
      "J1040": (72.85, 27.95, 0), "J1050": (88.85, 27.95, 0),
      # one line each in the 2 mm between the jack and the board's edge: a third line under the two of the same day before ran over solder pads
      "J1540": (179.6, 14.53, 0), "J1550": (179.06, 53.77, 0)}
# what the generator wrote before these: removed from a routed board before relabelling
OLD = {"IN3", "IN4", "IN5", "CLK OUT", "PPS OUT", "TX ANT", "RX ANT", "DET A", "DET B", "TRIG 0", "TRIG 1", "TRIG 2", "TRIG 3", "REF IN", "REF OUT", "1PPS IN",
       "TX ANT OUT +20dBm", "RX ANT IN +16dBm MAX", "DET A IN 50Ω", "DET B IN 50Ω", "TRIG 0 OUT", "TRIG 1 OUT",
       "TRIG 2 OUT", "TRIG 3 OUT", "REF IN 10MHz 50Ω", "REF OUT 3.3V CMOS", "1PPS IN 50Ω",
       "TX OUT +20dBm", "RX IN +16dBm MAX", "DET A IN", "DET B IN", "TRIG0 OUT", "TRIG1 OUT", "TRIG2 OUT", "TRIG3 OUT",
       "TRIG0", "TRIG1", "TRIG2", "TRIG3", "REF IN 10MHz", "12V 2.5A", "DC IN 10.5-15V", "FMC LPC, TO THE CARRIER", "DC IN", "DC IN +",
       "DC IN + 11-15V 3A", "DC IN 11-15V 3A", "REF OUT 3.3V CMOS", "REF OUT", "FAN OUT 12V", "TRIG0 OUT 5V",
       "TRIG1 OUT 5V", "TRIG2 OUT 5V", "TRIG3 OUT 5V", "DET A IN -2..+5V", "DET B IN -2..+5V", "1PPS IN 2.5-5V",
       "REF IN 10MHz +7..13dBm OR 3.3V", "+7..13dBm", "OR 3.3V", "1PPS IN", "2.5-5V", "OUT 5V"}

SIZE, THICK, GAP, EDGE = 0.9, 0.15, 0.2, 0.6        # mm: text height, stroke, clearance, board-edge margin
SIZES = {"J350": 0.75, "J1400": 0.75, "J1040": (0.65, 0.9), "J1050": (0.65, 0.9), "J1540": (0.65, 0.9), "J1550": (0.65, 0.9)}    # (until rev B the DC jack's was 0.8 mm, to fit a 6 x 4 mm patch; since
                                          # Prompt 63 0.75 mm, on end in a 2.7 mm strip beside the jack)


def _overlap(r, R):
    """Summed overlap area of the rectangle r (x0 y0 x1 y1) with the rectangles R."""
    s = 0.0
    for q in R:
        w = min(r[2], q[2]) - max(r[0], q[0])
        if w > 0:
            h = min(r[3], q[3]) - max(r[1], q[1])
            if h > 0:
                s += w * h
    return s


def place(board, pcbnew, outline, voids=()):
    """Add each connector's label to the board; return [(ref, x, y, angle, text, cost, pads, big bodies, w, h)] and
    ("hidden", n). outline = (x0, y0, x1, y1) in mm; voids = rectangles inside it that are not board (rev C, beside the tongue). Plain Python: it runs inside KiCad's own interpreter (no numpy)."""
    mm, P = pcbnew.ToMM, lambda x, y: pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))

    def box(bb, grow=0.0):
        return [mm(bb.GetLeft()) - grow, mm(bb.GetTop()) - grow, mm(bb.GetRight()) + grow, mm(bb.GetBottom()) + grow]
    S = {"F": (pcbnew.F_Cu, pcbnew.F_Mask, pcbnew.F_CrtYd, pcbnew.F_SilkS),
         "B": (pcbnew.B_Cu, pcbnew.B_Mask, pcbnew.B_CrtYd, pcbnew.B_SilkS)}
    pads = {"F": [], "B": []}
    yards = {"F": [], "B": []}
    texts = {"F": [], "B": []}
    anchor, side_of = {}, {}
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        side = "B" if fp.GetLayer() == pcbnew.B_Cu else "F"
        for s, (cu, mask, crt, silk) in S.items():
            for pad in fp.Pads():
                if pad.IsOnLayer(cu) or pad.IsOnLayer(mask):
                    pads[s].append(box(pad.GetBoundingBox(), GAP))
        cu, mask, crt, silk = S[side]
        fp.BuildCourtyardCaches()
        poly = fp.GetCourtyard(crt)
        cy = None
        if poly.OutlineCount():
            cy = box(poly.BBox())
            yards[side].append((ref, [cy[0] - GAP, cy[1] - GAP, cy[2] + GAP, cy[3] + GAP]))
        r = fp.Reference()
        if r.IsVisible() and r.GetLayer() == silk and ref not in JACKS:
            texts[side].append(box(r.GetBoundingBox(), 0.1))
        if ref in JACKS:
            pb = [box(p.GetBoundingBox()) for p in fp.Pads()]
            a = [min(b[0] for b in pb), min(b[1] for b in pb), max(b[2] for b in pb), max(b[3] for b in pb)]
            if cy:
                a = [min(a[0], cy[0]), min(a[1], cy[1]), max(a[2], cy[2]), max(a[3], cy[3])]
            anchor[ref] = a
            side_of[ref] = side
    for d in board.GetDrawings():
        for s, (cu, mask, crt, silk) in S.items():
            if d.GetClass() == "PCB_TEXT" and d.GetLayer() == silk:
                texts[s].append(box(d.GetBoundingBox(), 0.2))
            elif d.GetClass() == "PCB_SHAPE" and d.GetLayer() == mask:       # a drawn opening clips silk as a pad's does (the shield's solder line)
                pads[s].append(box(d.GetBoundingBox(), GAP))
    placed = {s: list(texts[s]) for s in S}             # the board's own texts are as fixed as a placed label
    out = []
    x0b, y0b, x1b, y1b = outline
    R = 12.0                                            # how far from its connector a label may stand, mm

    def near(rects, win):
        return [q for q in rects if q[2] > win[0] and q[0] < win[2] and q[3] > win[1] and q[1] < win[3]]

    def gap(c, q):
        gx = max(q[0] - c[2], c[0] - q[2], 0.0)
        gy = max(q[1] - c[3], c[1] - q[3], 0.0)
        return (gx * gx + gy * gy) ** 0.5
    for ref in sorted(JACKS, key=lambda r: (anchor.get(r, [0, 0])[1], anchor.get(r, [0, 0])[0])):
        if ref not in anchor:
            continue
        side = side_of[ref]
        silk = S[side][3]
        lines = JACKS[ref]
        t = pcbnew.PCB_TEXT(board)
        t.SetText("\n".join(lines))
        t.SetLayer(silk)
        if side == "B":
            t.SetMirrored(True)
        sz = SIZES.get(ref, SIZE)
        sw, sh = sz if isinstance(sz, tuple) else (sz, sz)      # (width, height)
        t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(sw), pcbnew.FromMM(sh)))
        t.SetTextThickness(pcbnew.FromMM(THICK))
        t.SetLineSpacing(1.0)
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
        t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
        t.SetPosition(P(0, 0))
        bb = box(t.GetBoundingBox())
        w, h = bb[2] - bb[0], bb[3] - bb[1]
        a = anchor[ref]
        win = [a[0] - R - w, a[1] - R - w, a[2] + R + w, a[3] + R + w]
        # what is already printed: the reference designators (they give way, hidden below, so covering one costs little)
        # and the labels placed before this one (never covered)
        o_pads = near(pads[side], win)
        o_refs = near(placed[side][:len(texts[side])], win)
        o_placed = near(placed[side][len(texts[side]):], win)
        o_yards = near([y for r, y in yards[side] if r != ref and r not in JACKS], win)
        o_big = [y for y in o_yards if (y[2] - y[0]) * (y[3] - y[1]) > 6.0]      # an IC's or a connector's body hides
        o_small = [y for y in o_yards if (y[2] - y[0]) * (y[3] - y[1]) <= 6.0]   # whole letters; an 0402 a fraction
        others = [anchor[j] for j in anchor if j != ref and side_of[j] == side]
        o_mine = [y for r, y in yards[side] if r == ref] + others            # no connector is covered
        best = None
        if ref in AT:                                   # a place set by hand: its cost is reported, not searched
            ax_, ay_, ang_ = AT[ref]
            ww, hh = (w, h) if ang_ == 0 else (h, w)
            c = (ax_ - ww / 2, ay_ - hh / 2, ax_ + ww / 2, ay_ + hh / 2)
            cost = (100 * _overlap(c, o_pads) + 30 * _overlap(c, o_small) + 400 * _overlap(c, o_big)
                    + 600 * _overlap(c, o_mine) + 600 * _overlap(c, o_placed) + 3 * _overlap(c, o_refs))
            best = (cost, ax_, ay_, ang_, c)
        for ang, (ww, hh) in (() if ref in AT else ((0, (w, h)), (90, (h, w)))):
            y = a[1] - R
            while y <= a[3] + R + 1e-9:
                x = a[0] - R
                while x <= a[2] + R + 1e-9:
                    c = (x - ww / 2, y - hh / 2, x + ww / 2, y + hh / 2)
                    if c[0] >= x0b + EDGE and c[1] >= y0b + EDGE and c[2] <= x1b - EDGE and c[3] <= y1b - EDGE and not _overlap([c[0] - EDGE, c[1] - EDGE, c[2] + EDGE, c[3] + EDGE], voids):
                        d_own = gap(c, a)
                        cost = 8.0 * max(d_own - 0.3, 0.0) + (0.5 if ang else 0.0)
                        if best is None or cost < best[0]:
                            # nearer its own connector than any other, by 2.5 mm, or a reader cannot tell whose it is
                            # without the arrow, which such a place then gets (below). Until rev B this was all but
                            # forbidden, and on the crowded right edge it put REF IN's label on a chip and a mounting
                            # hole and DC IN's on a resistor (Prompt 54): a label under a body says nothing at all
                            if any(gap(c, q) < d_own + 2.5 for q in others):
                                cost += 40.0
                            # a body over a label hides it once the board is built (Jason, Prompt 54: REF IN's
                            # "10MHz" stood under a chip, with blank board a few millimetres away), and a pad's mask
                            # opening clips it: both all but forbidden, a long leader to blank board preferred
                            cost += (100 * _overlap(c, o_pads) + 30 * _overlap(c, o_small) + 400 * _overlap(c, o_big)
                                     + 600 * _overlap(c, o_mine) + 600 * _overlap(c, o_placed) + 3 * _overlap(c, o_refs))
                            if _overlap(c, o_pads) > 0:
                                cost += 60.0                                  # any stroke lost is a fault (tools/marks_check.py)
                            if best is None or cost < best[0]:
                                best = (cost, x, y, ang, c)
                    x += 0.5
                y += 0.5
        cost, x, y, ang, rect = best
        t.SetTextAngleDegrees(ang)
        t.SetPosition(P(0, 0))
        bb = box(t.GetBoundingBox())
        cx, cy0 = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
        t.SetPosition(P(x - cx, y - cy0))
        board.Add(t)
        placed[side].append(list(rect))
        d_own = gap(rect, a)
        d_next = min([gap(rect, q) for q in others] + [99.0])
        if d_own > 1.2 or d_next < d_own + 3.0:         # a label away from its connector, or near another, points to it
            drawn = _leader(board, pcbnew, rect, a, silk)
            if not drawn and d_next < d_own + 0.6:      # too near for an arrow, and as near to another: whose is it? (IN4, IN5 until 2026-12-29)
                raise SystemExit("jack_labels: %s's label (%s) stands %.2f mm from its own connector and %.2f mm from the next, without room for an arrow: give it "
                                 "a place in AT" % (ref, " / ".join(lines), d_own, d_next))
        out.append((ref, round(x, 2), round(y, 2), ang, " / ".join(lines), round(float(cost), 2),
                    round(_overlap(rect, o_pads), 2), round(_overlap(rect, o_big), 2), round(rect[2] - rect[0], 1),
                    round(rect[3] - rect[1], 1)))
    hidden = 0
    for fp in board.GetFootprints():                    # reference designators give way to the connectors' labels
        side = "B" if fp.GetLayer() == pcbnew.B_Cu else "F"
        r = fp.Reference()
        if not r.IsVisible() or r.GetLayer() != S[side][3]:
            continue
        labels = placed[side][len(texts[side]):]
        if fp.GetReference() in JACKS or _overlap(box(r.GetBoundingBox(), 0.15), labels) > 0:
            r.SetVisible(False)
            hidden += 1
    out.append(("hidden", hidden))
    return out


def _leader(board, pcbnew, c, a, layer):
    """A silk arrow from the label's rectangle c to its connector's rectangle a, between their nearest points."""
    import math

    def span(lo1, hi1, lo2, hi2):                       # the nearest coordinates of two intervals
        if hi1 < lo2:
            return hi1, lo2
        if hi2 < lo1:
            return lo1, hi2
        m = (max(lo1, lo2) + min(hi1, hi2)) / 2
        return m, m
    x1, x2 = span(c[0], c[2], a[0], a[2])
    y1, y2 = span(c[1], c[3], a[1], a[3])
    L = math.hypot(x2 - x1, y2 - y1)
    if L < 0.8:
        return False
    ux, uy = (x2 - x1) / L, (y2 - y1) / L
    x1, y1 = x1 + ux * 0.2, y1 + uy * 0.2               # off the label
    x2, y2 = x2 - ux * 0.3, y2 - uy * 0.3               # short of the connector's pads
    P = lambda x, y: pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))    # noqa: E731

    def seg(xa, ya, xb, yb):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(P(xa, ya))
        s.SetEnd(P(xb, yb))
        s.SetLayer(layer)
        s.SetWidth(pcbnew.FromMM(THICK))
        board.Add(s)
    seg(x1, y1, x2, y2)
    for sgn in (1, -1):                                 # the head: two strokes 0.7 mm long at 25 degrees
        th = math.atan2(-uy, -ux) + sgn * math.radians(25)
        seg(x2, y2, x2 + 0.7 * math.cos(th), y2 + 0.7 * math.sin(th))
    return True


def remove_old(board, pcbnew):
    """Take the generator's earlier connector names, and any labels and arrows of these, off a board (both faces);
    return how many."""
    firsts = {v[0] for v in JACKS.values()}
    silks = (pcbnew.F_SilkS, pcbnew.B_SilkS)
    gone = 0
    for d in list(board.GetDrawings()):
        if d.GetClass() == "PCB_TEXT" and d.GetLayer() in silks:
            s = d.GetText().split("\n")[0]
            if s in OLD or s in firsts:
                board.Delete(d)        # not Remove: a removed item's wrapper, once collected, corrupts the board
                gone += 1
        elif d.GetClass() == "PCB_SHAPE" and d.GetLayer() in silks and d.GetWidth() == pcbnew.FromMM(THICK) \
                and d.GetShape() == pcbnew.SHAPE_T_SEGMENT:
            board.Delete(d)            # an earlier run's arrows (no other board-level silk segment has this width)
            gone += 1
    return gone


def name_to_back(board, pcbnew, name):
    """The board's name and revision on the back silkscreen (the front's room near the jacks goes to their labels)."""
    for d in board.GetDrawings():
        if d.GetClass() == "PCB_TEXT" and d.GetLayer() == pcbnew.F_SilkS and d.GetText().startswith(name):
            d.SetLayer(pcbnew.B_SilkS)
            d.SetMirrored(True)
            return 1
    return 0
