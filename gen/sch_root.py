#!/usr/bin/env python3
"""The root sheet as a block diagram (CLAUDE_PCB.md section 4, "The top sheet is a block diagram": the sheets in
signal-flow order, every net between them one straight wire between facing pins, in captioned bundles; a net no
bundle lists is still drawn, in a last one. DESIGN_NOTES.md 19.2 row 22; Jason, Prompts 69 and 71).

The FMC connector's sheet is the hub, on the left, as tall as the column beside it. The other ten sheets stand in one
column facing it, each with its connector lines on its left side: those are straight wires. A net between two sheets
that stand next to each other in the column is a straight wire from the upper's bottom edge to the lower's top edge.
The rest (the SPI bus, the selects, status and references that pass other sheets) leave by the sheets' right sides
into a channel of vertical rails, one rail a net, a dot where a sheet joins it. The column's order, each sheet's
right-side bundle order and the rails' order across the channel were searched for the fewest stubs crossing a rail
(ORDER, RIGHT_ORDER; `python3 gen/sch_root.py --search` searches the bundles again for the drawn sheets).

The sheets join each such net by a hierarchical label and the root draws it. The root also names each net once, with a
small global label on a leader above one of its wires, so that KiCad's name for it stays the model's (a net joined
only by sheet pins would be named "/NAME", and the board's nets are named "NAME"). Supplies are power symbols on
every sheet and are not drawn here.

plan() is geometry alone (no KiCad); draw() puts it on a kisch.Sch.
"""
import collections

G = 2.54
HUB = "fmc"
# The column, top to bottom (2026-12-09, searched: every order of the ten with io beside adc, because SPI_MOSI and
# SPI_SCLK run from the connector to both and branch between them; ranked by the nets between neighbours, which are
# straight wires between facing edges (27 of 53 here, 30 at best); the best 1500 by the crossings left in the channel
# once the rails' order and each side's bundle order are searched too: 146 here, 153 to 300 for the others. The
# control sheets fan out to every other sheet (io's selects and SPI, hk's status lines), so no order does much better.)
ORDER = ["adc", "io", "station", "clocks", "power", "radio", "hk", "tx", "outputs", "inputs", "dac", "rx"]      # station and radio: rev C

# (sheet, sheet) -> [(caption, [nets])]; a pair's nets that no bundle lists go in a last bundle, "other"
BUNDLES = {
    ("fmc", "io"): [("the FPGA's slow lines: SPI select strobe, MISO back, TX enable, transmit or receive",
                     ["SPI_CS_STROBE", "SPI_MISO", "TX_ENABLE", "TX_ON"])],
    ("fmc", "adc"): [("the ADC's top eight bits and its data clock, to the FPGA",
                      ["ADC_D5", "ADC_D6", "ADC_D7", "ADC_D8", "ADC_D9", "ADC_D10", "ADC_D11", "ADC_DCO"])],
    ("fmc", "spi"): [("the FPGA's SPI clock and data: to the slow-line buffers and straight to the ADC",
                      ["SPI_SCLK", "SPI_MOSI"])],
    ("fmc", "clocks"): [("REF_CLK, the reference to the FPGA (LVDS)", ["REF_CLK_P", "REF_CLK_N"])],
    ("fmc", "hk"): [("the carrier's I2C (the identity EEPROM's), through the buffer", ["FMC_SCL", "FMC_SDA"])],
    ("fmc", "tx"): [("the fast path out: 16 FPGA drive lines (LVDS) into the modulator's resistor networks",
                     ["TXI0_P", "TXI0_N", "TXI1_P", "TXI1_N", "TXI2_P", "TXI2_N", "TXI3_P", "TXI3_N",
                      "TXQ0_P", "TXQ0_N", "TXQ1_P", "TXQ1_N", "TXQ2_P", "TXQ2_N", "TXQ3_P", "TXQ3_N"])],
    ("fmc", "rx"): [("the fast path in: the eight window comparators and the sign comparator, to the FPGA (LVDS)",
                     ["IW1_P", "IW1_N", "IW2_P", "IW2_N", "IW3_P", "IW3_N", "IW4_P", "IW4_N",
                      "QW1_P", "QW1_N", "QW2_P", "QW2_N", "QW3_P", "QW3_N", "QW4_P", "QW4_N", "SGN_I_P", "SGN_I_N"])],
    ("fmc", "inputs"): [("the six inputs' comparators, to the FPGA (LVDS)",
                         ["IN%d_%s" % (k, l) for k in (0, 1, 4, 5, 6, 2) for l in "PN"])],
    ("fmc", "outputs"): [("the six output lines from the FPGA", ["OUT%d" % k for k in range(6)])],
    ("dac", "rx"): [("the comparators' thresholds", ["TH_IW1", "TH_IW2", "TH_IW3", "TH_IW4", "TH_QW1", "TH_QW2",
                                                      "TH_QW3", "TH_QW4", "TH_SGN_I"])],
    ("dac", "inputs"): [("the inputs' thresholds", ["IN%d_D" % k for k in (0, 1, 2, 4, 5, 6)])],
    ("clocks", "dac"): [("REF IN's threshold", ["REFIN_D"])],
    ("hk", "inputs"): [("the terminations and the links", ["TERM_IN%d" % k for k in (0, 1, 2, 4, 5, 6)] +
                        ["LINK_IN01", "LINK_IN45"])],
    ("hk", "io"): [("the select address", ["CS_A0", "CS_A1", "CS_A2"]), ("the telemetry ADC's select", ["CS_TELEM_N"])],
    ("dac", "tx"): [("the modulator's carrier trims", ["TRIM_IP", "TRIM_IN", "TRIM_QP", "TRIM_QN"])],
    ("hk", "tx"): [("transmitter: lock, detector, self-test, mast feed", ["LD_TX", "TXDET_V", "ST_V1", "ST_V2",
                                                                           "MAST_TX_EN", "ILM_MTX"])],
    ("hk", "rx"): [("receiver: lock, detector, mast feed", ["LD_RX", "RXDET_V", "MAST_RX_EN", "ILM_MRX"])],
    ("clocks", "hk"): [("selects, the VCXO's control, REF IN's switch",
                        ["CLK_SEL", "LOOP_SEL", "VCXO_VC", "TERM_REFIN", "LOOP_HOLD_M"])],
    ("hk", "power"): [("PA enable, the eFuses' currents", ["PA_EN", "ILM_20", "ILM_35"])],
    ("clocks", "io"): [("the VCXO DAC's select", ["CS_VCXO_N"])],
    ("fmc", "radio"): [("the tone's gate", ["CAL_ON"])],
    ("fmc", "station"): [("the second clock (GBTCLK0), the oscillator's bus", ["GBTCLK_P", "GBTCLK_N", "ST_SCL", "ST_SDA"])],
    ("io", "tx"): [("synthesizer select, attenuator latch, enable", ["CS_SYN_TX_N", "LE_ATT_TX", "TX_EN"])],
    ("io", "rx"): [("synthesizer select, attenuator latch", ["CS_SYN_RX_N", "LE_ATT_RX"])],
    ("clocks", "rx"): [("the receive reference, mid-supply", ["REF_RX", "VMID"])],
    ("adc", "rx"): [("the I arm to the ADC", ["I_AMPP", "I_AMPN"])],
    ("adc", "clocks", "rx"): [("the Q arm: the ADC and the VCXO's loop", ["Q_AMPP", "Q_AMPN"])],
    ("clocks", "dac", "hk", "io", "rx", "tx"): [("SPI clock and data", ["SCLK", "MOSI"])],
    ("dac", "hk", "io"): [("SPI data back", ["MISO_M"])],
    ("hk", "rx", "tx"): [("faults", ["FLT_N"])],
    ("adc", "io"): [("the ADC's select", ["CS_ADC_N"])],
    ("dac", "io"): [("the DACs' select", ["CS_DAC_N"])],
    ("io", "power"): [("the rails' power-good", ["RAILS_PG"])],
    ("clocks", "tx"): [("the transmit reference", ["REF_TX"])],
    ("radio", "tx"): [("the self-test line, the mute", ["ST_LINE", "TX_MUTE"])],
    ("radio", "rx"): [("the self-test or the tone", ["INJ_LINE"])],
    ("outputs", "tx"): [("the enable of OUT0 to OUT3", ["OUT_INH"])],
    ("radio", "station"): [("enables, 125 MHz, the tone's clock, the jacks' watches", [])],
}
# a pair's key is its sheets in alphabetical order (("fmc", "spi") excepted: the connector's SPI lines, drawn apart)
BUNDLES = {(k if "spi" in k else tuple(sorted(k))): v for k, v in BUNDLES.items()}


def _key(sheets):
    return tuple(sorted(sheets))


def bundles_of(nets, sheets, key=None):
    """[(caption, [nets])] for these nets, in BUNDLES' order, the unlisted ones last."""
    k = key or _key(sheets)
    out, seen = [], set()
    for cap, names in BUNDLES.get(k, []):
        names = [n for n in names if n in nets]
        if names:
            out.append((cap, names))
            seen |= set(names)
    rest = sorted(n for n in nets if n not in seen)
    if rest:
        out.append(("other", rest))
    return out


# sheet -> the first net of each right-side bundle, top to bottom: the order a local search over moves found for ORDER
# (python3 gen/sch_root.py --search, from the drawn sheets); a bundle it does not name goes last
RIGHT_ORDER = {"adc": ["I_AMPP", "Q_AMPP"],
               "io": ["CS_SYN_RX_N", "CS_DAC_N", "MISO_M", "CS_SYN_TX_N", "SCLK", "CS_TELEM_N", "RAILS_PG"],
               "clocks": ["SCLK", "Q_AMPP", "REF_RX", "REF_TX", "REF_SEL"],
               "hk": ["REF_SEL", "CS_TELEM_N", "SCLK", "MISO_M", "LD_RX", "FLT_N"],
               "tx": ["REF_TX", "CS_SYN_TX_N", "SCLK", "FLT_N", "ST_LINE", "TRIM_IP"],
               "dac": ["TRIM_IP", "MISO_M", "CS_DAC_N", "SCLK"],
               "rx": ["ST_LINE", "FLT_N", "SCLK", "LD_RX", "REF_RX", "CS_SYN_RX_N", "Q_AMPP", "I_AMPP"]}
VX0 = 30 * G         # where a box's top and bottom pins start, from its left edge (clear of the left pins' names)
VSLOT = 11           # pins a range holds; gaps alternate between two ranges, so a box's top and bottom names never meet
VPITCH = 2           # grid steps between two straight wires in a gap: each wire's name stands between it and the next


def plan(cross, x0=25.4, y0=50.8, hub_w=50.8, field=127.0, box_w=None, rgap=40.64, box_gap=6):
    """cross: {net: set of sheets}, every net drawn on two or more sheets. Returns the layout as a dict."""
    order = [s for s in ORDER if any(s in ss for ss in cross.values())]
    extra = sorted({s for ss in cross.values() for s in ss} - set(order) - {HUB})
    order += extra                                          # a sheet the search did not know: at the bottom
    idx = {s: i for i, s in enumerate(order)}
    hubnets = {n: ss for n, ss in cross.items() if HUB in ss}
    allchan = {n: ss for n, ss in cross.items() if HUB not in ss}
    # a net between two sheets that stand next to each other: a straight wire from the upper's bottom edge to the
    # lower's top edge; the others take the channel
    vert = {n: tuple(sorted(ss, key=idx.get)) for n, ss in allchan.items()
            if len(ss) == 2 and abs(idx[min(ss, key=idx.get)] - idx[max(ss, key=idx.get)]) == 1}
    chan = {n: ss for n, ss in allchan.items() if n not in vert}
    if box_w is None:
        box_w = VX0 + 2 * VPITCH * VSLOT * G + 12 * G

    # ---- the left sides: each column sheet's lines to the connector, bundle by bundle; a connector net on two column
    # sheets (SPI_SCLK, SPI_MOSI) is drawn at the lower edge of the upper sheet and the upper edge of the lower one
    left = {s: [] for s in order}
    branch = {}                                             # net -> (upper sheet, lower sheet)
    for s in order:
        mine = {n for n, ss in hubnets.items() if s in ss}
        two = {n for n in mine if len(hubnets[n]) > 2}
        one = mine - two
        top, bottom = [], []
        for n in two:
            o = sorted(hubnets[n] - {HUB, s}, key=idx.get)
            assert len(o) == 1, "%s: a connector net on three column sheets" % n
            (bottom if idx[o[0]] > idx[s] else top).append(n)
            branch[n] = tuple(sorted([s, o[0]], key=idx.get))
        rows = []
        for group, key in ((top, (HUB, "spi")), (sorted(one), None), (bottom, (HUB, "spi"))):
            if group:
                for cap, names in bundles_of(set(group), {HUB, s}, key=key or _key({HUB, s})):
                    rows += [("cap", cap)] + [("net", n) for n in names]
        left[s] = rows

    # ---- the right sides: lines to other column sheets
    def span(n, s):
        o = [idx[t] for t in chan[n] if t != s]
        return max(abs(i - idx[s]) for i in o)

    def kind(n, s):
        o = [idx[t] for t in chan[n] if t != s]
        if all(i < idx[s] for i in o):
            return 0
        if all(i > idx[s] for i in o):
            return 2
        return 1
    right = {s: [] for s in order}
    for s in order:
        groups = collections.OrderedDict()
        for n in sorted((n for n, ss in chan.items() if s in ss)):
            groups.setdefault(_key(chan[n]), set()).add(n)
        bl = []
        for k, ns in groups.items():
            for cap, names in bundles_of(ns, set(k)):
                n0 = names[0]
                kd, sp = kind(n0, s), span(n0, s)
                bl.append(((kd, sp if kd == 0 else (-sp if kd == 2 else -len(chan[n0]))), cap, names))
        bl.sort(key=lambda b: b[0])
        if s in RIGHT_ORDER:                                # a searched order of the bundles (their first nets)
            want = RIGHT_ORDER[s]
            bl.sort(key=lambda b: want.index(b[2][0]) if b[2][0] in want else len(want))
        rows = []
        for _, cap, names in bl:
            rows += [("cap", cap)] + [("net", n) for n in names]
        right[s] = rows

    # ---- the gaps' straight wires: gap k is between order[k] and order[k + 1]; even gaps use the first range of x,
    # odd gaps the second, so that a box's top pins (the gap above) and bottom pins (the gap below) never share x
    gaps = []
    for k in range(len(order) - 1):
        a, b = order[k], order[k + 1]
        ns = {n for n, ss in vert.items() if set(ss) == {a, b}}
        rows, j = [], 0
        for cap, names in bundles_of(ns, {a, b}):
            if rows:
                j += 1
            rows.append((cap, j, names))
            j += len(names)
        assert j <= VSLOT, "gap %s/%s: %d straight wires, room for %d" % (a, b, j, VSLOT)
        start = VX0 + G if k % 2 == 0 else VX0 + (VPITCH * VSLOT + 2) * G
        gaps.append(dict(upper=a, lower=b, start=start, rows=rows))
    vx = {}                                                 # net -> offset from the boxes' left edge
    for gp in gaps:
        for cap, j, names in gp["rows"]:
            for i, n in enumerate(names):
                vx[n] = gp["start"] + (j + i) * VPITCH * G

    # ---- the boxes
    boxes, y = {}, y0
    xb = x0 + hub_w + field
    for s in order:
        nrow = max(len(left[s]), len(right[s]), 5)
        h = (nrow + 1) * G
        boxes[s] = (xb, y, box_w, h)
        y += h + box_gap * G
    hub_box = (x0, y0, hub_w, y - box_gap * G - y0)
    pin_y = collections.defaultdict(dict)                    # sheet -> {net: y}
    for s in order:
        bx, by, bw, bh = boxes[s]
        for side, rows in (("l", left[s]), ("r", right[s])):
            for k, (t, v) in enumerate(rows):
                if t == "net":
                    pin_y[s][(side, v)] = by + (k + 1) * G

    # ---- the hub's pins: one a net, level with the column sheet it runs straight to (the upper one of a branch)
    hub_pins = {}
    for n, ss in hubnets.items():
        s = branch[n][0] if n in branch else next(iter(ss - {HUB}))
        hub_pins[n] = pin_y[s][("l", n)]

    # ---- the channel's rails
    xr = xb + box_w
    xc = xr + rgap
    iv, stubs = {}, {}
    for n, ss in chan.items():
        ys = [pin_y[s][("r", n)] for s in ss]
        iv[n] = (min(ys), max(ys))
        stubs[n] = ys
    # The rails' order across the channel: a stub crosses every rail nearer the column whose span covers its row, so
    # for two nets A and B, A outside B costs the stubs of A inside B's span. The order is the one a local search over
    # moves finds cheapest (from longest-outside); one track a net (sharing a track would save width, not crossings).
    def cost_out(a, b):                                     # a's stubs crossing b's rail when a stands outside b
        lo, hi = iv[b]
        return sum(1 for yy in stubs[a] if lo < yy < hi)
    seq = sorted(iv, key=lambda n: (iv[n][1] - iv[n][0], iv[n][0], n))
    C = {(a, b): cost_out(a, b) for a in seq for b in seq if a != b}
    improved = True
    while improved:
        improved = False
        for i in range(len(seq)):
            for j in range(len(seq)):
                if i == j:
                    continue
                trial = seq[:i] + seq[i + 1:]
                trial.insert(j, seq[i])
                lo, hi = min(i, j), max(i, j)
                def part(q):                                # the cost among the moved stretch only
                    return sum(C[(q[u], q[v])] for u in range(lo, hi + 1) for v in range(lo, hi + 1) if u > v)
                if part(trial) < part(seq):
                    seq = trial
                    improved = True
    track_of = {n: t for t, n in enumerate(seq)}
    tracks = seq
    xt = {n: xc + track_of[n] * G for n in iv}

    # ---- crossings, counted (a stub passing a rail whose span covers its row)
    crossings = []
    for n, ss in chan.items():
        for s in ss:
            yy = pin_y[s][("r", n)]
            for m in iv:
                if m != n and track_of[m] < track_of[n] and iv[m][0] < yy < iv[m][1]:
                    crossings.append((n, s, m))
    bcross = []                                             # the connector branches' own crossings
    bx_of = {}
    for k, n in enumerate(sorted(branch, key=lambda n: hub_pins[n])):
        bx_of[n] = xb - 2 * G - k * G
    for n, (up, lo) in branch.items():
        y_a, y_b = hub_pins[n], pin_y[lo][("l", n)]
        for m in branch:
            if m != n and min(y_a, y_b) < hub_pins[m] < max(y_a, y_b) and bx_of[n] > x0 + hub_w:
                bcross.append((m, n))
    width = xc + len(tracks) * G
    height = y - box_gap * G
    return dict(order=order, boxes=boxes, hub_box=hub_box, left=left, right=right, pin_y=pin_y, hub_pins=hub_pins,
                branch=branch, bx_of=bx_of, iv=iv, xt=xt, xr=xr, xc=xc, ntracks=len(tracks), crossings=crossings,
                bcross=bcross, width=width, height=height, chan=chan, hubnets=hubnets, vert=vert, vx=vx, gaps=gaps,
                box_gap=box_gap)


def _wrap(s, width, size):
    """Lines of s no wider than width mm at this size (kisch's own widths)."""
    import kisch
    out, line = [], ""
    for w in s.split():
        t = (line + " " + w).strip()
        if line and kisch.text_w(t, size) > width:
            out.append(line)
            line = w
        else:
            line = t
    return out + ([line] if line else [])


def draw(root, P, shapes, titles, says, pages, page_of_hub, label_size=0.8, cap_size=1.0):
    """Put plan P on the kisch.Sch root. shapes: {(sheet, net): the hierarchical label's shape}. Returns the problems
    found: text that would run into a wire or a box (each is checked against the room it has)."""
    import kisch
    x0, y0, hw, hh = P["hub_box"]
    xr, xc = P["xr"], P["xc"]
    xf = x0 + hw
    named = set()
    bad = []

    def name(x, y, net):
        """The net's one root label: a small global label on a leader standing on the wire at (x, y)."""
        if net in named:
            return
        named.add(net)
        root.wire(x, y, x, y - G / 2)
        root.glabel(x, y - G / 2, net, shape="passive", rot=0, size=label_size)

    def name_up(x, y, net):
        """The same for a vertical wire: a leader to the right, the label reading up beside the wire."""
        if net in named:
            return
        named.add(net)
        root.wire(x, y, x + G / 2, y)
        root.glabel(x + G / 2, y, net, shape="passive", rot=90, size=label_size)

    def fits(what, x, y, s, size, xmax):
        if x + kisch.text_w(s, size) > xmax:
            bad.append("root: %s %r runs %.1f mm past its room" % (what, s, x + kisch.text_w(s, size) - xmax))

    # every box's pins: left (to the connector), right (to the channel), top and bottom (to its neighbours)
    pins = {s: [] for s in P["order"]}
    for s in P["order"]:
        bx, by, bw, bh = P["boxes"][s]
        for side, rows in (("l", P["left"][s]), ("r", P["right"][s])):
            for k, (t, v) in enumerate(rows):
                yy = by + (k + 1) * G
                if t == "net":
                    pins[s].append((v, shapes.get((s, v), "passive"), side, (k + 1) * G))
                elif side == "l":                           # a bundle's caption, in the field before the column
                    root.text(xf + 10 * G, yy, v, size=cap_size)
                    fits("caption", xf + 10 * G, yy, v, cap_size, bx - 5 * G)
                else:                                       # ... or in the gap before the channel
                    root.text(xr + G, yy, v, size=cap_size)
                    fits("caption", xr + G, yy, v, cap_size, xc - G)
    for gp in P["gaps"]:
        ub, lb = P["boxes"][gp["upper"]], P["boxes"][gp["lower"]]
        for cap, j, names in gp["rows"]:
            for n in names:
                pins[gp["upper"]].append((n, shapes.get((gp["upper"], n), "passive"), "b", P["vx"][n]))
                pins[gp["lower"]].append((n, shapes.get((gp["lower"], n), "passive"), "t", P["vx"][n]))
    hub_pins = [(n, shapes.get((HUB, n), "passive"), "r", P["hub_pins"][n] - y0) for n in sorted(P["hub_pins"])]
    root.sheet(x0, y0, hw, hh, titles[HUB], HUB + ".kicad_sch", page_of_hub, pins=hub_pins)
    for i, line in enumerate(reversed(_wrap(says.get(HUB, ""), hw + 8 * G, 1.0))):
        root.text(x0, y0 - 2 * G - i * 1.6, line, size=1.0)
    for s in P["order"]:
        bx, by, bw, bh = P["boxes"][s]
        root.sheet(bx, by, bw, bh, titles[s], s + ".kicad_sch", pages[s], pins=pins[s])
        fits("sheet name", bx, by, titles[s], 1.524, bx + VX0)
        for i, line in enumerate(reversed(_wrap(says.get(s, ""), VX0 - 2 * G, 1.0))):
            root.text(bx, by - 2 * G - i * 1.6, line, size=1.0)
        if len(_wrap(says.get(s, ""), VX0 - 2 * G, 1.0)) > 3:
            bad.append("root: %s's note takes more than three lines" % s)
    # the neighbours' straight wires, each named beside itself in the gap
    for gp in P["gaps"]:
        ub, lb = P["boxes"][gp["upper"]], P["boxes"][gp["lower"]]
        y_a, y_b = ub[1] + ub[3], lb[1]
        last = None
        for k, (cap, j, names) in enumerate(gp["rows"]):
            for n in names:
                x = ub[0] + P["vx"][n]
                root.wire(x, y_a, x, y_b)
                name_up(x, y_b - G / 2, n)
                if kisch.text_w(n, label_size) + 2.5 > (y_b - G / 2) - y_a:
                    bad.append("root: the label %s does not fit the gap above %s" % (n, gp["lower"]))
                last = x
            root.text(last + 2 * G, y_a + (k + 2) * G, cap, size=cap_size)
            fits("caption", last + 2 * G, y_a, cap, cap_size, xc - G)
    # the connector's lines: straight across; a branch drops to the lower sheet beside the column
    for n, y in P["hub_pins"].items():
        if n in P["branch"]:
            up, lo = P["branch"][n]
            yl = P["pin_y"][lo][("l", n)]
            bx = P["bx_of"][n]
            root.wire(xf, y, P["boxes"][up][0], y)
            root.wire(bx, y, bx, yl)
            root.wire(bx, yl, P["boxes"][lo][0], yl)
        else:
            s = next(iter(P["hubnets"][n] - {HUB}))
            root.wire(xf, y, P["boxes"][s][0], y)
        name(xf + 2 * G, y, n)
    # the channel: stubs into each net's rail, the rail between its first and last stub
    for n, ss in P["chan"].items():
        x = P["xt"][n]
        ys = sorted(P["pin_y"][s][("r", n)] for s in ss)
        for yy in ys:
            root.wire(xr, yy, x, yy)
        root.wire(x, ys[0], x, ys[-1])
        name(xr + 2 * G, ys[0], n)
    missing = set(P["hubnets"]) | set(P["chan"]) | set(P["vert"])
    if missing - named:
        bad.append("root: nets with no name on the root: %s" % " ".join(sorted(missing - named)))
    return bad


def cross_from_files(hw):
    """{net: sheets} for the nets two or more of the saved sheets share (their hierarchical labels; global ones too,
    for sheets drawn before the root was a block diagram)."""
    import glob
    import os
    import re
    on = collections.defaultdict(set)
    for f in sorted(glob.glob(os.path.join(hw, "*.kicad_sch"))):
        name = os.path.basename(f)[:-len(".kicad_sch")]
        txt = open(f).read()
        if re.search(r"^\s*\(sheet\b", txt, re.M):
            continue                                        # the root itself: the one file with sheet boxes
        for n in set(re.findall(r'\((?:hierarchical|global)_label "([^"]+)"', txt)):
            on[n].add(name)
    return {n: ss for n, ss in on.items() if len(ss) > 1}


def search(cross, budget=900.0):
    """A local search over each sheet's right-side bundle order (moves of one bundle), for ORDER: prints the
    crossings it reaches and a RIGHT_ORDER to paste."""
    import time
    global RIGHT_ORDER
    RIGHT_ORDER = {}
    P = plan(cross)
    score = lambda Q: len(Q["crossings"]) + len(Q["bcross"])
    best = score(P)
    print("start: %d stubs cross a rail" % best)
    for s in P["order"]:
        rows = P["right"][s]
        RIGHT_ORDER[s] = [rows[k + 1][1] for k, (t, v) in enumerate(rows) if t == "cap"]
    t0, improved = time.time(), True
    while improved and time.time() - t0 < budget:
        improved = False
        for s in P["order"]:
            L = RIGHT_ORDER[s]
            for i in range(len(L)):
                for j in range(len(L)):
                    if i == j:
                        continue
                    T = L[:i] + L[i + 1:]
                    T.insert(j, L[i])
                    RIGHT_ORDER[s] = T
                    sc = score(plan(cross))
                    if sc < best:
                        best, L, improved = sc, T, True
                    else:
                        RIGHT_ORDER[s] = L
            RIGHT_ORDER[s] = L
    print("found: %d" % best)
    print("RIGHT_ORDER = %r" % {s: v for s, v in RIGHT_ORDER.items() if v})


if __name__ == "__main__":
    import os
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
    hw = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hardware")
    cross = cross_from_files(hw)
    if "--search" in sys.argv:
        search(cross)
    else:
        P = plan(cross)
        print("%d nets: %d from the connector, %d between neighbours, %d on rails; %d stubs cross a rail"
              % (len(cross), len(P["hubnets"]), len(P["vert"]), len(P["chan"]), len(P["crossings"]) + len(P["bcross"])))
