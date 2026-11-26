"""The SMA jacks' labels on the top silkscreen: what each jack is, in or out, and the limit it must be kept to.

Used by gen/board.py when the board is made, and by tools/post_fixups.py on a routed board (silkscreen needs no
routing). Each limit's source is docs/DESIGN_NOTES.md section 14, "The jacks and their limits".

Placement: each label is a two-line block of 0.9 mm text beside its own jack (5 points a millimetre away from it),
where it covers no pad (a mask opening clips silk), as little as it can of any part's courtyard (silk under a body
cannot be read once the board is built), no other label and no board text; horizontal or turned 90 degrees, wholly on
the board. Reference designators give way: any a label covers is hidden, and the jacks' own (J1000 ...) are hidden,
since the label says more (Jason, 2026-11-26: cosmetic silk is fine; the jacks' labels matter most).
"""
JACKS = {
    "J1300": ("TX OUT +20dBm", "DC FEED 15V"),
    "J1350": ("RX IN +16dBm MAX", "DC FEED 15V"),
    "J1000": ("DET A IN", "-2..+5V"),
    "J1050": ("DET B IN", "-2..+5V"),
    "J1100": ("TRIG0", "OUT 5V"),
    "J1110": ("TRIG1", "OUT 5V"),
    "J1120": ("TRIG2", "OUT 5V"),
    "J1130": ("TRIG3", "OUT 5V"),
    "J650": ("REF IN", "+7..+13dBm"),
    "J670": ("REF OUT", "3.3V"),
    "J680": ("1PPS IN", "2.5-5V"),
}
# what the generator wrote before these (one line, the name alone): removed from a routed board before relabelling
OLD = {"TX ANT", "RX ANT", "DET A", "DET B", "TRIG 0", "TRIG 1", "TRIG 2", "TRIG 3", "REF IN", "REF OUT", "1PPS IN",
       "TX ANT OUT +20dBm", "RX ANT IN +16dBm MAX", "DET A IN 50\u03a9", "DET B IN 50\u03a9", "TRIG 0 OUT", "TRIG 1 OUT",
       "TRIG 2 OUT", "TRIG 3 OUT", "REF IN 10MHz 50\u03a9", "REF OUT 3.3V CMOS", "1PPS IN 50\u03a9",
       "TX OUT +20dBm", "RX IN +16dBm MAX", "DET A IN", "DET B IN", "TRIG0 OUT", "TRIG1 OUT", "TRIG2 OUT", "TRIG3 OUT",
       "TRIG0", "TRIG1", "TRIG2", "TRIG3", "REF IN 10MHz"}

SIZE, THICK, GAP, EDGE = 0.9, 0.15, 0.2, 0.6        # mm: text height, stroke, clearance, board-edge margin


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


def place(board, pcbnew, outline):
    """Add each jack's label to the board; return [(ref, x, y, angle, text, cost)]. outline = (x0, y0, x1, y1) in mm.
    Plain Python: it runs inside KiCad's own interpreter, which has no numpy."""
    mm, P = pcbnew.ToMM, lambda x, y: pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))

    def box(bb, grow=0.0):
        return [mm(bb.GetLeft()) - grow, mm(bb.GetTop()) - grow, mm(bb.GetRight()) + grow, mm(bb.GetBottom()) + grow]
    pads, yards, texts, anchor = [], [], [], {}
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        top = fp.GetLayer() == pcbnew.F_Cu
        for pad in fp.Pads():
            if pad.IsOnLayer(pcbnew.F_Cu) or pad.IsOnLayer(pcbnew.F_Mask):
                pads.append(box(pad.GetBoundingBox(), GAP))
        cy = None
        if top:
            fp.BuildCourtyardCaches()
            poly = fp.GetCourtyard(pcbnew.F_CrtYd)
            if poly.OutlineCount():
                cy = box(poly.BBox())
                yards.append((ref, [cy[0] - GAP, cy[1] - GAP, cy[2] + GAP, cy[3] + GAP]))
            r = fp.Reference()
            if r.IsVisible() and r.GetLayer() == pcbnew.F_SilkS and ref not in JACKS:
                texts.append(box(r.GetBoundingBox(), 0.1))
        if ref in JACKS:
            pb = [box(p.GetBoundingBox()) for p in fp.Pads()]
            a = [min(b[0] for b in pb), min(b[1] for b in pb), max(b[2] for b in pb), max(b[3] for b in pb)]
            if cy:
                a = [min(a[0], cy[0]), min(a[1], cy[1]), max(a[2], cy[2]), max(a[3], cy[3])]
            anchor[ref] = a
    for d in board.GetDrawings():
        if d.GetClass() == "PCB_TEXT" and d.GetLayer() == pcbnew.F_SilkS:
            texts.append(box(d.GetBoundingBox(), 0.2))
    placed, out = list(texts), []                       # the board's own texts are as fixed as a placed label
    x0b, y0b, x1b, y1b = outline
    R = 9.0                                             # how far from its jack a label may stand, mm

    def near(rects, win):
        return [q for q in rects if q[2] > win[0] and q[0] < win[2] and q[3] > win[1] and q[1] < win[3]]
    for ref in sorted(JACKS, key=lambda r: (anchor.get(r, [0, 0])[1], anchor.get(r, [0, 0])[0])):
        if ref not in anchor:
            continue
        lines = JACKS[ref]
        t = pcbnew.PCB_TEXT(board)
        t.SetText("\n".join(lines))
        t.SetLayer(pcbnew.F_SilkS)
        t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(SIZE), pcbnew.FromMM(SIZE)))
        t.SetTextThickness(pcbnew.FromMM(THICK))
        t.SetLineSpacing(1.0)
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
        t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
        t.SetPosition(P(0, 0))
        bb = box(t.GetBoundingBox())
        w, h = bb[2] - bb[0], bb[3] - bb[1]
        a = anchor[ref]
        win = [a[0] - R - w, a[1] - R - w, a[2] + R + w, a[3] + R + w]
        o_pads, o_placed = near(pads, win), near(placed, win)
        o_yards = near([y for r, y in yards if r != ref and r not in JACKS], win)
        o_big = [y for y in o_yards if (y[2] - y[0]) * (y[3] - y[1]) > 6.0]      # an IC's or a connector's body hides
        o_small = [y for y in o_yards if (y[2] - y[0]) * (y[3] - y[1]) <= 6.0]   # whole letters; an 0402 a fraction
        o_mine = [y for r, y in yards if r == ref] + [anchor[j] for j in anchor if j != ref]   # no jack is covered
        others = [anchor[j] for j in anchor if j != ref]

        def gap(c, q):
            gx = max(q[0] - c[2], c[0] - q[2], 0.0)
            gy = max(q[1] - c[3], c[1] - q[3], 0.0)
            return (gx * gx + gy * gy) ** 0.5
        best = None
        for ang, (ww, hh) in ((0, (w, h)), (90, (h, w))):
            y = a[1] - R
            while y <= a[3] + R + 1e-9:
                x = a[0] - R
                while x <= a[2] + R + 1e-9:
                    c = (x - ww / 2, y - hh / 2, x + ww / 2, y + hh / 2)
                    if c[0] >= x0b + EDGE and c[1] >= y0b + EDGE and c[2] <= x1b - EDGE and c[3] <= y1b - EDGE:
                        d_own = gap(c, a)
                        cost = 8.0 * max(d_own - 0.3, 0.0) + (0.5 if ang else 0.0)
                        if best is None or cost < best[0]:
                            # nearer its own jack than any other, by 2.5 mm, or a reader cannot tell whose it is:
                            # such a place is taken only if there is no other
                            if any(gap(c, q) < d_own + 2.5 for q in others):
                                cost += 1e4
                            cost += (15 * _overlap(c, o_pads) + 4 * _overlap(c, o_small) + 40 * _overlap(c, o_big)
                                     + 60 * _overlap(c, o_mine) + 60 * _overlap(c, o_placed))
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
        placed.append(list(rect))
        d_own = gap(rect, a)
        d_next = min([gap(rect, q) for q in others] + [99.0])
        if d_own > 1.2 or d_next < d_own + 3.0:         # a label away from its jack, or near another, points to its own
            _leader(board, pcbnew, rect, a)
        out.append((ref, round(x, 2), round(y, 2), ang, " / ".join(lines), round(float(cost), 2),
                    round(_overlap(rect, o_pads), 2), round(_overlap(rect, o_big), 2), round(rect[2] - rect[0], 1),
                    round(rect[3] - rect[1], 1)))
    labels = placed[len(texts):]
    hidden = 0
    for fp in board.GetFootprints():                    # reference designators give way to the jacks' labels
        r = fp.Reference()
        if fp.GetLayer() != pcbnew.F_Cu or not r.IsVisible() or r.GetLayer() != pcbnew.F_SilkS:
            continue
        if fp.GetReference() in JACKS or _overlap(box(r.GetBoundingBox(), 0.15), labels) > 0:
            r.SetVisible(False)
            hidden += 1
    out.append(("hidden", hidden))
    return out


def _leader(board, pcbnew, c, a):
    """A silk arrow from the label's rectangle c to its jack's rectangle a, between their nearest points."""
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
        return
    ux, uy = (x2 - x1) / L, (y2 - y1) / L
    x1, y1 = x1 + ux * 0.2, y1 + uy * 0.2               # off the label
    x2, y2 = x2 - ux * 0.3, y2 - uy * 0.3               # short of the jack's pads
    P = lambda x, y: pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))

    def seg(xa, ya, xb, yb):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(P(xa, ya))
        s.SetEnd(P(xb, yb))
        s.SetLayer(pcbnew.F_SilkS)
        s.SetWidth(pcbnew.FromMM(THICK))
        board.Add(s)
    seg(x1, y1, x2, y2)
    for sgn in (1, -1):                                 # the head: two strokes 0.7 mm long at 25 degrees
        th = math.atan2(-uy, -ux) + sgn * math.radians(25)
        seg(x2, y2, x2 + 0.7 * math.cos(th), y2 + 0.7 * math.sin(th))


def remove_old(board, pcbnew):
    """Take the generator's earlier jack names, and any labels of these, off a board; return how many."""
    firsts = {v[0] for v in JACKS.values()}
    gone = 0
    for d in list(board.GetDrawings()):
        if d.GetClass() == "PCB_TEXT" and d.GetLayer() == pcbnew.F_SilkS:
            s = d.GetText().split("\n")[0]
            if s in OLD or s in firsts:
                board.Delete(d)        # not Remove: a removed item's wrapper, once collected, corrupts the board
                gone += 1
        elif d.GetClass() == "PCB_SHAPE" and d.GetLayer() == pcbnew.F_SilkS and d.GetWidth() == pcbnew.FromMM(THICK) \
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
