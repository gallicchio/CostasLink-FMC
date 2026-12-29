#!/usr/bin/env python3
"""The root sheet as a block diagram: each box is a sheet, and the boxes stand as the signal runs. The wave comes in
at the top left, runs through the receiver to the FPGA on the right, and leaves through the transmitter at the
bottom left. (Jason, Prompt 69: "a block diagram would be the top sheet, where each block is another sheet";
Prompt 146: laid out nicely, with what each section does and why. DESIGN_NOTES.md 19.7.)

What a reader follows is drawn as wires, straight from one box to the next, in captioned bundles: WIRES. What only
keeps house (selects, the SPI bus, enables, readings) would cross everything, and joins by name: a flag at the
box's edge, sorted by the sheet it goes to.

The sheets join each net by a hierarchical label. The root names every net with a global label, on its wire or at
its pins, so that KiCad's name for it stays the model's (a net joined only by sheet pins would be named "/NAME",
and the board's nets are named "NAME"). Supplies are power symbols on every sheet and are not drawn here.

    python3 gen/sch_root.py            a preview from the sheets saved in hardware/: build/sch_preview/root.png
"""
import collections

G = 2.54
HUB = "fmc"
PAPER = (775.0, 540.0)
RXC, TXC, CLK, SLOW, PLAIN = (255, 244, 224), (255, 244, 224), (232, 240, 252), (240, 240, 236), (250, 250, 246)
FAST = (255, 222, 173)

# name: x, y, w, h, colour, the heading, what it does (the heading's place is below the names of pins on the top edge)
BOX = {
    "rx": (55.88, 63.5, 411.48, 76.2, RXC, "THE RECEIVER", "Turns a wave into nine answers, yes or no: where in the I/Q plane does it stand?"),
    "dac": (55.88, 172.72, 76.2, 76.2, SLOW, "THRESHOLDS", "Quiet voltages set by software: where each comparator decides."),
    "radio": (172.72, 172.72, 76.2, 104.14, PLAIN, "CHOICES AND CHECKS", "Which clock serves whom; one antenna or two; a tone that times the receiver, and a monitor that times the transmitter."),
    "clocks": (284.48, 172.72, 76.2, 91.44, CLK, "CLOCKS", "A fixed oscillator for what we send; a steered one that follows the station we hear."),
    "adc": (396.24, 172.72, 71.12, 76.2, SLOW, "A SLOW LOOK", "80 MS/s of I and Q for the loops, the calibration and the eye."),
    "tx": (55.88, 309.88, 411.48, 76.2, TXC, "THE TRANSMITTER", "Turns eight pairs of wires into a wave: they are the point in the I/Q plane."),
    "fmc": (513.08, 63.5, 76.2, 322.58, (255, 250, 238), "THE FPGA'S SIDE", "Through the FMC connector to the FPGA board. The FPGA looks up which message the nine answers spell, and sends the reply at once."),
    "inputs": (635.0, 63.5, 91.44, 101.6, PLAIN, "TRIGGERS IN", "Photon detectors, a 1 pps, any logic: six jacks, each with its own threshold."),
    "station": (635.0, 200.66, 91.44, 73.66, CLK, "STATION CLOCK", "250 MHz that software shifts in steps of a ten-billionth; clean CLK and 1 PPS jacks."),
    "outputs": (635.0, 309.88, 91.44, 76.2, PLAIN, "TRIGGERS OUT", "5 V into 50 ohm: Pockels cells, lasers, oscilloscopes."),
    "power": (55.88, 419.1, 121.92, 78.74, SLOW, "POWER", "12 V in; two switchers; a quiet regulator for everything that must not hear its neighbour."),
    "hk": (274.32, 419.1, 248.92, 93.98, SLOW, "HOUSEKEEPING", "Switches, lamps, voltages, temperatures: whatever may take a millisecond."),
    "io": (561.34, 419.1, 76.2, 78.74, SLOW, "SLOW LINES", "The FPGA's SPI and enables, brought to 3.3 V, and the selects."),
}
SHORT = {k: v[5] for k, v in BOX.items()}
UNDER = {"rx": 70.0, "radio": 36.0, "fmc": 8.0, "dac": 43.0}      # how far along the lower edge the file's and the sheet's name start: clear of the wires there
PAGES = ["rx", "fmc", "tx", "clocks", "radio", "station", "adc", "dac", "inputs", "outputs", "hk", "io", "power"]      # the order of reading


def _pairs(fmt, ks):
    return [fmt % k + "_" + l for k in ks for l in "PN"]


# (from, to, "h": the first's right edge to the second's left, "v": its bottom to the other's top; where the first
# wire runs (y or x), the pitch in grid steps, the nets, the caption, is it the fast path)
WIRES = [
    ("rx", "fmc", "h", 81.28, 1, _pairs("IW%d", (1, 2, 3, 4)) + _pairs("QW%d", (1, 2, 3, 4)) + ["SGN_I_P", "SGN_I_N"], "nine answers, as pairs", True),
    ("tx", "fmc", "h", 330.2, 1, _pairs("TXI%d", range(4)) + _pairs("TXQ%d", range(4)), "the reply, eight pairs", True),
    ("adc", "fmc", "h", 187.96, 1, ["ADC_DCO"] + ["ADC_D%d" % k for k in range(4, 12)], "samples", False),
    ("clocks", "fmc", "h", 256.54, 1, ["REF_CLK_P", "REF_CLK_N"], "reference", False),
    ("radio", "fmc", "h", 271.78, 1, ["CAL_ON"], "the tone's gate", False),
    ("fmc", "inputs", "h", 81.28, 1, _pairs("IN%d", (0, 1, 2, 4, 5, 6)), "six triggers", False),
    ("fmc", "station", "h", 218.44, 1, ["GBTCLK_P", "GBTCLK_N", "ST_SCL", "ST_SDA"], "250 MHz, and its bus", False),
    ("fmc", "outputs", "h", 330.2, 1, ["OUT%d" % k for k in range(6)], "six triggers", False),
    ("station", "outputs", "v", 662.94, 3, ["OUT4_3V3", "OUT5_3V3"], "the patterns for CLK and PPS", False),
    ("rx", "dac", "v", 68.58, 2, ["TH_IW%d" % k for k in (1, 2, 3, 4)] + ["TH_QW%d" % k for k in (1, 2, 3, 4)] + ["TH_SGN_I"], "thresholds", False),
    ("rx", "radio", "v", 205.74, 2, ["INJ_LINE"], "tone, or our own signal", False),
    ("rx", "clocks", "v", 297.18, 2, ["REF_RX", "VMID"], "25 MHz, middle level", False),
    ("rx", "adc", "v", 408.94, 2, ["Q_AMPP", "Q_AMPN", "I_AMPP", "I_AMPN"], "I and Q", False),
    ("dac", "tx", "v", 78.74, 2, ["TRIM_IP", "TRIM_IN", "TRIM_QP", "TRIM_QN"], "trims", False),
    ("radio", "tx", "v", 193.04, 2, ["ST_LINE", "TX_MUTE", "OUT_EN"], "self-test, mute, enable", False),
    ("clocks", "tx", "v", 322.58, 2, ["REF_TX"], "25 MHz", False),
    ("radio", "clocks", "h", 195.58, 1, ["TCXO_OUT", "VCXO_OUT", "REFIN_SQ", "REF_TX_SRC", "REF_RX_SRC", "REFOUT_SRC"], "which clock?", False),
    ("tx", "hk", "v", 350.52, 2, ["LD_TX", "TXDET_V", "ST_V1", "ST_V2", "MAST_TX_EN", "ILM_MTX", "FLT_N"], "state, switches", False),
    ("fmc", "hk", "v", 515.62, 1, ["FMC_SCL", "FMC_SDA"], "", False),
    ("fmc", "io", "v", 563.88, 1, ["SPI_SCLK", "SPI_MOSI", "SPI_MISO", "SPI_CS_STROBE", "TX_ENABLE", "TX_ON"], "SPI, transmit", False),
    ("power", "hk", "h", 441.96, 1, ["ILM_20", "ILM_35", "PA_EN"], "currents, the PA's switch", False),
    ("hk", "io", "h", 441.96, 1, ["CS_A0", "CS_A1", "CS_A2", "CS_TELEM_N", "MISO_M"], "selects, answer", False),
]
# a third sheet on a wired net: the net, the sheet, the x of its pin on that sheet's top edge, the y of the branch
BRANCH = [("Q_AMPP", "clocks", 353.06, 147.32), ("Q_AMPN", "clocks", 347.98, 152.4)]
# the edge that carries a box's flags, and the first one's distance from the top (left or right edge)
FLAGS = {"rx": ("l", 5 * G), "dac": ("l", 7 * G), "radio": ("l", 3 * G), "clocks": ("l", 17 * G), "adc": ("l", 7 * G), "tx": ("l", 5 * G),
         "inputs": ("r", 5 * G), "station": ("r", 4 * G), "outputs": ("r", 7 * G), "power": ("r", 16 * G), "hk": ("l", 14 * G), "io": ("r", 4 * G),
         "fmc": ("l", 60 * G)}
FLAGS2 = {"hk": ("r", 15 * G, {"clocks", "radio", "SPI"})}      # a second list on another edge, for these groups
# a chain of blocks inside a box: what the signal passes (drawn, not wired)
CHAIN = {"rx": (95.25, 100.33, 1, ["RX jack\n5.8 GHz", "amplifier\n+21 dB", "attenuator\n0 to 32 dB", "amplifier\n+21 dB", "demodulator\nI and Q", "amplifiers\nx 1.8", "nine\ncomparators"]),
         "tx": (95.25, 350.52, -1, ["TX jack\n+20 dBm", "power\namplifier", "driver\n+21 dB", "attenuator\n0 to 32 dB", "modulator\n5.8 GHz", "resistors\nfive levels"])}
GROUPS = {("clocks", "dac", "hk", "io", "rx", "tx"): "SPI", ("dac", "hk", "io"): "SPI", ("adc", "fmc", "io"): "SPI"}


def _wrap(s, width, size):
    """Lines of s no wider than width mm at this size (kisch's own widths)."""
    import kisch
    out, line = [], ""
    for w in s.split():
        t = (line + " " + w).strip()
        if line and kisch.text_w(t, size) * 1.05 > width:
            out.append(line)
            line = w
        else:
            line = t
    return out + ([line] if line else [])


def draw(root, cross, shapes, titles, pages):
    """Put the block diagram on the kisch.Sch root. cross: {net: the sheets that share it}; shapes: {(sheet, net): the
    hierarchical label's shape}. Returns the problems found."""
    import kisch
    bad, pins, done_ = [], {s: [] for s in BOX}, collections.defaultdict(set)
    for s in sorted({s for ss in cross.values() for s in ss} - set(BOX)):
        bad.append("root: the sheet %s has no box" % s)
    sh = lambda s, n: shapes.get((s, n), "passive")                            # noqa: E731
    taken = collections.defaultdict(dict)                                       # (box, edge) -> {offset: net}

    def pin(s, n, side, off):
        x, y, w, h = BOX[s][:4]
        off = round(off / 1.27) * 1.27
        room = h if side in "lr" else w
        if not 1.27 < off < room - 1.27:
            bad.append("root: %s's pin %s stands off its edge" % (s, n))
        for o, m in taken[(s, side)].items():
            if abs(o - off) < G - 0.01:
                bad.append("root: %s: %s and %s share a place" % (s, m, n))
        taken[(s, side)][off] = n
        pins[s].append((n, sh(s, n), side, off))
        done_[n].add(s)

    # ---- the wires, the band behind the fast ones first
    for a, b, way, at, pitch, nets, cap, fast in WIRES:
        A, B = BOX[a], BOX[b]
        nets = [n for n in nets if n in cross]
        if not nets:
            continue
        p = pitch * G
        if way == "h":
            xa, xb = A[0] + A[2], B[0]
            if fast:
                root.band(xa, at - 2.2, xb - xa, (len(nets) - 1) * p + 3.4, FAST)
            for i, n in enumerate(nets):
                y = at + i * p
                pin(a, n, "r", y - A[1])
                pin(b, n, "l", y - B[1])
                root.wire(xa, y, xb, y)
                root.wire(xa + 5.08, y, xa + 5.08, y - G / 2)
                root.glabel(xa + 5.08, y - G / 2, n, shape="passive", rot=0, size=0.9)
            if cap:
                cw = xb - xa - 4
                lines = _wrap(cap, cw, 1.8)
                for i, t in enumerate(lines):
                    root.text(xa + 2.0, at - 3.6 - (len(lines) - 1 - i) * 3.0, t, size=1.8, italic=True, bold=fast)
        else:
            ya, yb = A[1] + A[3], B[1]
            for i, n in enumerate(nets):
                x = at + i * p
                pin(a, n, "b", x - A[0])
                pin(b, n, "t", x - B[0])
                root.wire(x, ya, x, yb)
                yl = yb - 2.54
                root.wire(x, yl, x + G / 2 if pitch == 1 else x + G, yl)
                root.glabel(x + (G / 2 if pitch == 1 else G), yl, n, shape="passive", rot=90, size=0.9)
            if cap:
                xt = at + (len(nets) - 1) * p + 7.0
                for i, t in enumerate(_wrap(cap, 34.0, 1.8)):
                    root.text(xt, (ya + yb) / 2.0 + 6.0 + i * 3.0, t, size=1.8, italic=True)
    for n, s, x, y in BRANCH:
        if n not in cross:
            continue
        x0 = next(at + nets.index(n) * pitch * G for a, b, way, at, pitch, nets, cap, fast in WIRES if n in nets)
        pin(s, n, "t", x - BOX[s][0])
        root.wire(x0, y, x, y)
        root.wire(x, y, x, BOX[s][1])
        root.junction(x0, y)

    # ---- the flags: each box's other nets, sorted by the sheet at their far end
    order = list(BOX)
    for s in BOX:
        rest = collections.OrderedDict()
        for n in sorted(n for n, ss in cross.items() if s in ss and s not in done_[n]):
            ss = tuple(sorted(cross[n]))
            far = [t for t in order if t in ss and t != s]
            key = GROUPS.get(ss) or "+".join(far)
            rest.setdefault(key, []).append(n)
        if not rest:
            continue
        lists = [(FLAGS[s][0], FLAGS[s][1], [k for k in rest if not (s in FLAGS2 and set(k.split("+")) <= FLAGS2[s][2])])]
        if s in FLAGS2:
            lists.append((FLAGS2[s][0], FLAGS2[s][1], [k for k in rest if set(k.split("+")) <= FLAGS2[s][2]]))
        x, y, w, h = BOX[s][:4]
        for side, off, keys in lists:
            for k in sorted(keys, key=lambda k: (k == "SPI", [order.index(t) for t in k.split("+") if t in order])):
                cap = "the SPI bus" if k == "SPI" else ", ".join(SHORT[t].lower() for t in k.split("+"))
                xp, d = (x, -1) if side == "l" else (x + w, 1)
                cw = kisch.text_w(cap, 1.3) * 1.05
                root.text(xp - cw - 1.5 if d < 0 else xp + 1.5, y + off - 0.6, cap, size=1.3, italic=True)
                off += G
                for n in rest[k]:
                    pin(s, n, side, off)
                    yy = y + round(off / 1.27) * 1.27
                    root.wire(xp, yy, xp + d * G, yy)
                    root.glabel(xp + d * G, yy, n, shape=sh(s, n), rot=180 if d < 0 else 0, size=1.0)
                    off += G
                off += G

    # ---- the boxes, and what stands in them
    for s, (x, y, w, h, colour, head, says) in BOX.items():
        xn = x + UNDER.get(s, 0.0)
        root.sheet(x, y, w, h, titles[s], s + ".kicad_sch", pages[s], pins=pins[s], fill=colour, name_at=(xn + 0.5, y + h + 5.2), name_size=1.3, file_at=(xn, y + h + 0.8))
        nl = max([kisch.text_w(n, 1.27) for n, _, side, _ in pins[s] if side == "l"] + [1.0]) + 3.5
        nr = max([kisch.text_w(n, 1.27) for n, _, side, _ in pins[s] if side == "r"] + [1.0]) + 3.5
        nt = max([kisch.text_w(n, 1.27) for n, _, side, _ in pins[s] if side == "t"] + [0.0]) + 2.5
        room = w - nl - nr
        yy = y + nt + 5.0
        big = 5.0 if s in ("rx", "tx") else 3.8
        for t in _wrap(head, room, big):
            root.text(x + nl, yy + 2.0, t, size=big, bold=True)
            yy += 7.62 if big > 4 else 6.35
        yy = round(yy / 1.27) * 1.27 + 0.27
        for t in _wrap(says, room, 2.4):
            root.text(x + nl, yy + 1.0, t, size=2.4)
            yy += 3.81
        root.text(x + nl, yy + 1.6, "page %s" % pages[s], size=1.8, italic=True)
        nb = max([kisch.text_w(n, 1.27) for n, _, side, _ in pins[s] if side == "b"] + [0.0]) + 1.5
        if yy + 1.2 > y + h - nb:
            bad.append("root: the words in %s run %.0f mm into its lower edge" % (s, yy + 1.2 - (y + h - nb)))
    for s, (x, y, d, words) in CHAIN.items():
        w, gap, h = 38.1, 10.16, 16.51
        for i, t in enumerate(words):
            xx = x + i * (w + gap)
            root.rect(xx, y, w, h, style="solid", width=0.35)
            for k, line in enumerate(t.split("\n")):
                root.text(xx + (w - kisch.text_w(line, 2.2) * 1.03) / 2.0, y + 7.2 + k * 4.6, line, size=2.2)
            if i:
                a, b = (xx - gap + 1, xx - 1) if d > 0 else (xx - 1, xx - gap + 1)
                ym = y + h / 2.0
                root.line(a, ym, b, ym, width=0.5)
                for e in (-1.3, 1.3):
                    root.line(b - d * 2.6, ym + e, b, ym, width=0.5)
    for n, ss in sorted(cross.items()):
        if done_[n] != set(ss):
            bad.append("root: %s is not drawn at %s" % (n, " ".join(sorted(set(ss) - done_[n]))))
    return bad


def heading(root, name):
    root.text(25.4, 30.48, name + ": the block diagram", size=6.0, bold=True)
    root.text(25.4, 38.1, "A wave comes in at the top left. Its answer leaves at the bottom left, twelve nanoseconds later. Between the two there is no clock and no "
              "converter: the orange bands are the whole of the way.", size=2.5)
    root.note(513.08, 20.32, "WHY NO CLOCK ON THE WAY\nA fast converter and a clocked FPGA need some hundred nanoseconds for an answer, and light runs 30 m in that time. "
              "Here nine comparators give the message itself, the FPGA looks it up in a table, and resistors make the reply. That takes 12 ns, in which light runs 3.6 m.", size=2.2, cols=88, color=(214, 232, 255))
    root.text(25.4, 44.45, "Each box is a page. Lines are signals; what only keeps house joins by name, on flags sorted by the page they lead to. Supplies are not drawn here.", size=2.0)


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


def preview():
    """The root alone, from the sheets saved in hardware/, into build/sch_preview."""
    import glob
    import os
    import shutil
    import subprocess
    import sys
    top = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path[:0] = [os.path.join(top, "tools"), os.path.join(top, "gen")]
    import kienv
    import kisch
    hw, out = os.path.join(top, "hardware"), os.path.join(top, "build", "sch_preview", "rootdir")
    os.makedirs(out, exist_ok=True)
    for f in glob.glob(os.path.join(hw, "*.kicad_sch")):
        shutil.copy(f, out)
    root = kisch.Sch("CostasLink-FMC", "CostasLink-FMC.kicad_sch", paper=PAPER, title="the block diagram", rev="C", date="", company="",
                     comments=[])
    heading(root, "CostasLink-FMC")
    bad = draw(root, cross_from_files(hw), {}, {s: s for s in BOX}, {s: i + 2 for i, s in enumerate(PAGES)})
    path = root.save(out, is_root=True)
    kienv.run_cli(["sch", "export", "pdf", "--pages", "1", "-o", os.path.join(out, "..", "root.pdf"), path])
    subprocess.run(["pdftoppm", "-r", "150", "-png", "-singlefile", os.path.join(out, "..", "root.pdf"), os.path.join(out, "..", "root")], check=True)
    for b in bad:
        print("  " + b)
    print("%d problems" % len(bad))


if __name__ == "__main__":
    preview()
