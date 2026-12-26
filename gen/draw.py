#!/usr/bin/env python3
"""Draw the model as KiCad sheets, read them back through KiCad, and compare with the model.

    python3 gen/draw.py

The schematic is a view of the model (docs/METHOD.md 2.1). Each block becomes a sheet of cells: an IC with a
labelled stub on every pin, a part that hangs on one pin alone drawn in line with it, the decoupling capacitors in
a row beside it. Nets are joined by global labels, so a wire is never the only thing that says two pins are
connected. Then KiCad upgrades the files, runs its ERC and exports its netlist, and that netlist is compared with
the model's, pin by pin: a drawing slip is an error here, not a circuit fault.

This is the first style of drawing: correct and legible, not yet drawn the way a hand would draw each stage. Each
block's drawing is raised to that standard without touching the circuit.

Writes hardware/*.kicad_sch, hardware/checks/erc.json, hardware/checks/netlist.net, docs/SCHEMATIC_CHECKS.md.
"""
import collections
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import kienv                                                            # noqa: E402
import board_info as BI                                                 # noqa: E402
import kisch                                                            # noqa: E402
import sexp                                                             # noqa: E402
import build_model                                                      # noqa: E402
from model import PWR, GND, IN, OUT, IO, OD, PAS, ANA, NC, LVDS_IN, LVDS_OUT   # noqa: E402

import sch                                                              # noqa: E402
import sch_sym                                                          # noqa: E402,F401  (fills sch.ARR)
import sheet_io                                                         # noqa: E402
import sheet_rx                                                         # noqa: E402
import sheet_tx                                                         # noqa: E402
import sheet_clocks                                                     # noqa: E402
import sheet_adc                                                        # noqa: E402
import sheet_dac                                                        # noqa: E402
import sheet_inputs                                                     # noqa: E402
import sheet_outputs                                                    # noqa: E402
import sheet_hk                                                         # noqa: E402
import sheet_power                                                      # noqa: E402
import sheet_fmc                                                        # noqa: E402
import sheet_station                                                    # noqa: E402
import sheet_radio                                                      # noqa: E402
import sch_root                                                         # noqa: E402

NAME = sch.NAME
HW = os.path.join(ROOT, "hardware")
kisch.POWER_LIB = NAME
ETYPE, STOCK_FROM, STOCK, FOOT, foot, lib_id = sch.ETYPE, sch.STOCK_FROM, sch.STOCK, sch.FOOT, sch.foot, sch.lib_id
PROJECT_FP = os.path.join(HW, "lib", NAME + ".pretty")   # footprints this board brings (rev A's, GPSDO's, drawn)
# the root sheet, a block diagram (gen/sch_root.py lays it out): what each sheet holds, written above its box
ROOT_SAYS = {"fmc": "The carrier's connector: every signal and supply, and the identity EEPROM.",
             "io": "The FPGA's slow lines into the module at 3.3 V; the SPI select decoder.",
             "clocks": "TCXO or REF IN (through a comparator) for the transmitter; the VCXO the receiver's loop steers; REF_CLK; VMID.",
             "power": "12 V from the carrier or the jack; two switchers; a quiet regulator for every rail.",
             "tx": "16 FPGA lines through the resistor network into the modulator; LO; PA; antenna; self-test tap.",
             "rx": "Antenna, LNA, attenuator, demodulator and its LO, I/Q amplifiers, nine comparators to the FPGA.",
             "adc": "Both baseband arms sampled at 80 MS/s for the FPGA's slow loops and for looking.",
             "outputs": "Six single-ended outputs: 5 V into 50 ohm in about a nanosecond, on their own regulator.",
             "inputs": "Seven single-threshold inputs, 50 ohm or AC terminated, LVDS to the FPGA; three pairs join for LVDS.",
             "dac": "The comparators' thresholds and the modulator's carrier trims.",
             "station": "The Si549 at 250 MHz, its buffer, the 125 MHz, the clean CLK and 1 PPS jacks.",
             "radio": "Reference choice, the T/R switch and the mute, the tone, the watches, two more expanders.",
             "hk": "I2C expanders (LEDs, selects, the inputs' switches), the 16-channel telemetry ADC."}
# The sheets drawn by hand (gen/sheet_*.py with gen/sch.py's toolbox): name -> module. Whatever part of the model
# none of them draws is drawn the first way, block by block, by Drawer below, until its sheet is written.
NEW = collections.OrderedDict([("fmc", sheet_fmc), ("power", sheet_power), ("io", sheet_io), ("tx", sheet_tx), ("rx", sheet_rx), ("clocks", sheet_clocks), ("adc", sheet_adc), ("dac", sheet_dac), ("inputs", sheet_inputs), ("outputs", sheet_outputs), ("hk", sheet_hk), ("station", sheet_station), ("radio", sheet_radio)])


TITLES = {"fmc": "the FMC connector and the identity EEPROM", "power": "power: every rail from the 12 V bus",
          "io": "where the FPGA's slow lines cross into the module", "synth": "the two synthesizers",
          "clocks": "references, the VCXO's loops, the ADC's clock", "tx": "the transmitter",
          "rx": "the receiver and its arms", "cmp": "the window and sign comparators", "adc": "the fast ADC",
          "dac": "the threshold and trim DACs", "inputs": "the single-threshold inputs", "outputs": "the single-ended outputs",
          "hk": "expanders, telemetry, LEDs", "ant": "the antenna jacks and their mast feeds"}
PAPER = {"fmc": "A2", "power": "A0", "io": "A1", "synth": "A1", "clocks": "A0", "tx": "A0", "rx": "A0", "cmp": "A1",
         "adc": "A1", "dac": "A2", "inputs": "A1", "outputs": "A2", "hk": "A0", "ant": "A1"}
ROWPITCH = {"fmc": 142.24}      # the height a row of cells takes; the connector's units are tall
PITCH = 116.84
STUB = 5.08


UNIT_OF, SIDE_OF, SOURCES, TRISTATE = sch.UNIT_OF, sch.SIDE_OF, sch.SOURCES, sch.TRISTATE
DIR = {"left": (-1, 0), "right": (1, 0), "top": (0, -1), "bottom": (0, 1)}
FLAGGED = set()                 # derived nodes already given a PWR_FLAG: one flag for the whole schematic
flag = sch.flag_sym


def define(ptype):
    """The symbol and which unit each pin is in (gen/sch.py makes it)."""
    lid = sch.define_connector(ptype) if ptype.prefix == "J" else sch.define(ptype)
    return lid, UNIT_OF[lid]


class Drawer:
    def __init__(self, c, block, paper="A2"):
        paper = PAPER.get(block, paper)
        self.c, self.block = c, block
        self.s = kisch.Sch(NAME, block + ".kicad_sch", paper=paper,
                           title="%s: %s" % (NAME, TITLES.get(block, block)), rev=BI.REV, date=BI.DATE,
                           company="Jason Gallicchio with Claude",
                           comments=["Drawn by gen/draw.py from the model (gen/blocks.py): a view, not the source",
                                     "CERN-OHL-P-2.0"])
        self.inst = [i for i in c.parts.values() if i.block == block and i.ref not in sch.DRAWN]
        self.is_supply = lambda n: n == "GND" or n in c.rails      # a node behind a ferrite is a labelled net
        self.drawn = set()
        self.flagged = set()        # filtered supply nodes already marked as driven (through their ferrite)
        self.clear = 0.0            # how far a part drawn in line must stand off to clear its neighbours' labels

    # the end of a pin: a supply symbol, an open mark, or a labelled stub; a part hanging on this pin alone in line
    def end(self, x, y, net, dx, dy, inline=None, extra=0.0):
        s = self.s
        if net is None:
            s.nc(x, y)
            return
        reach = STUB + extra if inline is None else STUB + extra + self.clear
        x2, y2 = x + dx * reach, y + dy * reach
        s.wire(x, y, x2, y2)
        if inline is not None:
            part, far = inline
            cx, cy = x2 + dx * 3.81, y2 + dy * 3.81
            rot = 90 if dx else 0
            h = s.sym(STOCK[part.type.prefix], cx, cy, rot=rot, ref=part.ref, value=part.value,
                      footprint=foot(part.type), dnp=part.dnp)
            ends = [h.pin("1"), h.pin("2")]
            near = min(ends, key=lambda p: abs(p[0] - x2) + abs(p[1] - y2))
            other = ends[1] if near is ends[0] else ends[0]
            if (round(near[0], 2), round(near[1], 2)) != (round(x2, 2), round(y2, 2)):
                s.wire(x2, y2, near[0], near[1])
            # which of the part's pins is the near one decides which net is which: both orders are the same part
            self.pinmap[part.ref] = {"near": net, "far": far}
            self.drawn.add(part.ref)
            x, y, net = other[0], other[1], far
            x2, y2 = x + dx * STUB, y + dy * STUB
            s.wire(x, y, x2, y2)
        if self.is_supply(net):
            if net == "GND":
                s.power(net, x2, y2)
            else:
                s.power(net, x2, y2)
        else:
            rot = {(1, 0): 0, (-1, 0): 180, (0, -1): 90, (0, 1): 270}[(dx, dy)]
            s.glabel(x2, y2, net, shape="passive", rot=rot)
            if net in self.c.derived and net not in FLAGGED and net not in sch.FLAGS and inline is None:
                FLAGGED.add(net)            # a node behind a ferrite: KiCad cannot see through the ferrite
                s.sym(flag(), x2, y2, ref="#FLGD%02d" % len(FLAGGED), value="PWR_FLAG")   # once, on one sheet

    def run(self):
        c, s = self.c, self.s
        self.pinmap = {}
        twos = [i for i in self.inst if len(i.type.pins) == 2]
        ics = [i for i in self.inst if len(i.type.pins) > 2]
        # a two-pin part one of whose nets reaches only it and one IC pin of this block: drawn in line on that pin
        inline = {}
        for t in twos:
            nets = [t.net["1"], t.net["2"]]
            for k in (0, 1):
                n = nets[k]
                if n is None or self.is_supply(n):
                    continue
                nodes = [x for x in c.nets[n] if x[0] != t.ref]
                if len(nodes) == 1 and len(c.parts[nodes[0][0]].type.pins) > 2 and c.parts[nodes[0][0]].block == self.block \
                        and nodes[0] not in inline:
                    inline[nodes[0]] = (t, nets[1 - k])
                    break
        used = {v[0].ref for v in inline.values()}
        decaps = [t for t in twos if t.ref not in used and t.type.prefix == "C"
                  and self.is_supply(t.net["1"]) and self.is_supply(t.net["2"])]
        rest = [t for t in twos if t.ref not in used and t not in decaps]

        x = 30.48
        ytop = 60.96
        for inst in ics:
            lid, unit_of = define(inst.type)
            units = sorted(set(unit_of.values()))
            for u in units:
                pins = [p for p in inst.type.pins if unit_of[p.num] == u]
                longest = max([len(inst.net.get(p.num) or "") for p in pins] + [8])
                left = [p for p in pins if p.kind in (IN, LVDS_IN, ANA, PAS)] if inst.type.prefix != "J" else []
                room_l = (STUB + 12.7 + longest * 1.5 + 12.7) if left else 20.32
                has_inline = any((inst.ref, p.num) in inline for p in pins)
                if left and any((inst.ref, p.num) in inline for p in left):
                    room_l += 53.34
                room_l = kisch.snap(room_l)
                need = room_l + 25.4 + STUB + kisch.snap(longest * 1.5 + 5.08) + 45.72 + (66.04 if has_inline else 0)
                if x + need > kisch.PAPER[self.s.paper][0] - 15.24 and x > 31:     # no room: start a new row of cells
                    x, ytop = 30.48, ytop + ROWPITCH.get(self.block, PITCH)
                h = s.sym(lid, x + room_l, ytop + 60.96, ref=inst.ref, value=inst.value,
                          footprint=foot(inst.type), unit=u, dnp=inst.dnp, lcsc=inst.type.lcsc or None)
                bx = x + room_l
                self.clear = kisch.snap(longest * 1.5 + 5.08)
                gnd_y = []
                nth = collections.Counter()              # pins on the top and bottom stand 2.54 mm apart: their
                for p in pins:                           # ends are staggered so that no two symbols share a place
                    px, py = h.pin(p.num)
                    where = SIDE_OF[lid][p.num]
                    dx, dy = DIR[where]
                    net = inst.net.get(p.num)
                    extra = 0.0
                    if where in ("top", "bottom") and net is not None:
                        extra = 7.62 * (nth[where] % 4)
                        nth[where] += 1
                    elif (inst.ref, p.num) in inline:    # parts in line on neighbouring pins stand at three distances
                        extra = 20.32 * (nth[where] % 3)
                        nth[where] += 1
                    elif net is not None and self.is_supply(net) and inst.type.prefix != "J":
                        extra = self.clear               # a supply's glyph and name rise above its pin's row: beyond
                                                         # the labels on the neighbouring pins
                    if inst.type.prefix == "J" and net is not None and self.is_supply(net):
                        if net == "GND":
                            xb = kisch.snap(px + STUB + self.clear + 17.78)
                            s.wire(px, py, xb, py)
                            gnd_y.append(py)
                        else:
                            xs = kisch.snap(px + STUB + self.clear + 7.62)
                            s.wire(px, py, xs, py)
                            s.power(net, xs, py)
                        continue
                    self.end(px, py, net, dx, dy, inline.get((inst.ref, p.num)), extra=extra)
                if gnd_y:
                    s.wire(xb, min(gnd_y), xb, max(gnd_y) + 5.08)
                    s.power("GND", xb, max(gnd_y) + 5.08)
                x = bx + 25.4 + STUB + self.clear + (38.1 if inst.type.prefix == "J" else 20.32) \
                    + (66.04 if any((inst.ref, p.num) in inline for p in pins) else 0)
                x = kisch.snap(x)
            self.drawn.add(inst.ref)
        # decoupling capacitors: a row, each between its rail and ground
        dx0 = 40.64
        for i, t in enumerate(decaps):
            h = s.sym(STOCK["C"], dx0 + 220.98 + i * 15.24, ytop - 20.32, ref=t.ref, value=t.value,
                      footprint=foot(t.type), dnp=t.dnp)
            for num in ("1", "2"):
                px, py = h.pin(num)
                s.power(t.net[num], px, py)
            self.drawn.add(t.ref)
        if decaps:
            s.text(dx0 + 213.36, ytop - 35.56, "decoupling, each at its part's supply pin", size=1.27)
        # every other two-pin part: a row of its own, labelled at both ends
        for i, t in enumerate(rest):
            # below the last row of cells, never among them
            cx, cy = 60.96 + (i % 8) * 71.12, ytop + ROWPITCH.get(self.block, PITCH) + 25.4 + (i // 8) * 10.16
            if cy > kisch.PAPER[self.s.paper][1] - 25.4:
                raise SystemExit("sheet %s: the page is too small for its parts" % self.block)
            h = s.sym(STOCK[t.type.prefix], cx, cy, rot=90, ref=t.ref, value=t.value, footprint=foot(t.type),
                      dnp=t.dnp)
            a, b = h.pin("1"), h.pin("2")
            la, lb = (a, b) if a[0] < b[0] else (b, a)
            na, nb = (t.net["1"], t.net["2"]) if a[0] < b[0] else (t.net["2"], t.net["1"])
            self.end(la[0], la[1], na, -1, 0)
            self.end(lb[0], lb[1], nb, 1, 0)
            self.drawn.add(t.ref)
        missing = [i.ref for i in self.inst if i.ref not in self.drawn]
        if missing:
            raise SystemExit("not drawn: %s" % missing)
        return s


def kicad_nets(path):
    """{(ref, pin): net name} from a netlist KiCad exported."""
    out = {}
    tree = sexp.parse(open(path).read())[0]
    for nets in sexp.kids(tree, "nets"):
        for net in sexp.kids(nets, "net"):
            name = sexp.val(sexp.kid(net, "name"))
            for node in sexp.kids(net, "node"):
                out[(sexp.val(sexp.kid(node, "ref")), sexp.val(sexp.kid(node, "pin")))] = name
    return out


def main(only=None):
    c = build_model.build()
    os.makedirs(os.path.join(HW, "checks"), exist_ok=True)
    share = kienv.share()
    for k, lid in STOCK.items():                         # KiCad's own R, C, L: read from its library
        node = kisch.SYMS.stock(STOCK_FROM[k], os.path.join(share, "symbols"))
        kisch.SYMS._sym[lid] = (node, kisch._pins_of(node))
    flag()
    joined = {c.parts[ref].type.value for ref, pin in c.also_made}     # part types that share a rail with another
    for rail, g in c.regs.items():                       # a regulator's output pin drives its rail
        if g["ref"] in c.parts and c.parts[g["ref"]].type.value not in joined:
            SOURCES.add((c.parts[g["ref"]].type.value, g["pin"]))
    # what the FMC connector brings; and any other rail that arrives from outside (the jack)
    carrier = [r for r in c.rails if r not in c.regs and any(ref == "J101" for ref, n in c.nets[r])]
    outside = [r for r in c.rails if r not in c.regs and r not in carrier]
    def direct(rail, g):                                 # is the regulator's output pin on the rail itself?
        inst = c.parts.get(g["ref"])
        return inst is not None and any(inst.net.get(p.num) == rail for p in inst.type.by_name.get(g["pin"], []))
    # rails KiCad cannot see a source for: made through an inductor, or by parts not yet in the model
    unmade = outside + [r for r, g in c.regs.items() if not direct(r, g) or c.parts[g["ref"]].type.value in joined]
    for n in ["GND"] + list(c.rails) + list(c.derived):  # a power symbol for every supply net
        kisch.make_power(kisch.power_lib_id(n), n, down=(n == "GND"))
    for ref, pin in c.tristate:
        TRISTATE.add((c.parts[ref].type.value, pin))
    blocks = list(collections.OrderedDict((i.block, 1) for i in c.parts.values()))
    pinmaps = {}
    problems = []
    drawn_new = {}
    # the nets KiCad's ERC would find no source for: the carrier's and the jack's supplies, whatever is made through
    # an eFuse, an inductor or a ferrite, and ground; the hand-drawn sheets flag each once (gen/sch.py drive_flags())
    sourced = {inst.net.get(p.num) for inst in c.parts.values() for p in inst.type.pins
               if (inst.type.value, p.name) in SOURCES}
    powered = {inst.net.get(p.num) for inst in c.parts.values() for p in inst.type.pins if p.kind == PWR}
    sch.NEED = ({"GND"} | set(c.rails) | set(c.derived) | sch.FLAG_AS_RAIL | powered) - sourced - {None}
    for name, mod in NEW.items():                        # the sheets drawn by hand, first: they say which parts are theirs
        s = kisch.Sch(NAME, name + ".kicad_sch", paper=mod.PAPER, title="%s: %s" % (NAME, mod.TITLE), rev=BI.REV,
                      date=BI.DATE, company="Jason Gallicchio with Claude",
                      comments=["Drawn by gen/sheet_%s.py from the model (gen/blocks.py): a view, not the source" % name,
                                "CERN-OHL-P-2.0"])
        sch.begin(s, c, name)
        mod.draw(c)
        flip = sch.reversed_parts()
        if flip:                                         # draw it again with those parts' pin 1 at their pin-1 net
            for r in [r for r, sh in sch.DRAWN.items() if sh == name]:
                del sch.DRAWN[r]
            sch.FLIP |= flip
            s = kisch.Sch(NAME, name + ".kicad_sch", paper=mod.PAPER, title="%s: %s" % (NAME, mod.TITLE), rev=BI.REV,
                          date=BI.DATE, company="Jason Gallicchio with Claude",
                          comments=["Drawn by gen/sheet_%s.py from the model (gen/blocks.py): a view, not the source"
                                    % name, "CERN-OHL-P-2.0"])
            sch.begin(s, c, name)
            mod.draw(c)
            left = sch.reversed_parts()
            if left:
                problems.append("%s: drawn turned round and still the other way: %s" % (name, " ".join(sorted(left))))
        problems += sch.done()
        drawn_new[name] = s
        TITLES[name] = mod.TITLE
    if only:
        return drawn_new, problems
    blocks = [b for b in blocks if b in drawn_new or any(i.block == b and i.ref not in sch.DRAWN for i in c.parts.values())]
    blocks = [b for b in NEW if b in blocks] + [b for b in blocks if b not in NEW]
    # (the first style of drawing, Drawer below, drew a block no hand-drawn sheet covered; every block has had its own
    # sheet since rev B's redraw, and the root's block diagram needs every sheet's labels: a block without one stops here)
    undrawn = [b for b in blocks if b not in drawn_new]
    if undrawn:
        raise SystemExit("gen/draw.py: blocks with no hand-drawn sheet: %s" % " ".join(undrawn))
    # The root is a block diagram (gen/sch_root.py; DESIGN_NOTES.md 19.7): every net that two sheets share is joined
    # on the root by a wire between their sheet pins, so each sheet's labels of such a net become hierarchical; the
    # root names each net once with a global label, so that KiCad's name for it is the model's.
    on = collections.defaultdict(set)
    for b, s in drawn_new.items():
        for n in s.glabel_names():
            on[n].add(b)
    cross = {n: ss for n, ss in on.items() if len(ss) > 1}
    shapes = {}
    for b, s in drawn_new.items():
        for n, sh in s.to_hier({n for n, ss in cross.items() if b in ss}).items():
            shapes[(b, n)] = sh
    P = sch_root.plan(cross)
    if os.environ.get("ROOT_SIZE"):
        print("root needs %.0f x %.0f mm" % (P["width"] + 25.4, P["height"] + 15))
    paper = next(p for p in ("A3", "A2", "A1", "A0", "TALL")
                 if kisch.PAPER[p][0] >= P["width"] + 25.4 and kisch.PAPER[p][1] >= P["height"] + 15)
    root = kisch.Sch(NAME, NAME + ".kicad_sch", paper=paper, title=NAME + ": one low-latency radio link on an FMC card",
                     rev=BI.REV, date=BI.DATE, company="Jason Gallicchio with Claude",
                     comments=["Drawn by gen/draw.py and gen/sch_root.py from the model: a view, not the source",
                               "CERN-OHL-P-2.0"])
    root.text(25.4, 25.4, NAME + ": the block diagram. Each box is a sheet; every signal two sheets share is a wire "
              "here.", size=2.5, bold=True)
    for i, line in enumerate([
            "The FMC connector's sheet on the left; its lines run straight across to the sheet each one serves, in "
            "captioned bundles: the fast path out (16 drive lines into the transmitter), the fast path in (the "
            "receiver's nine comparators), the detectors, the triggers, the ADC, the slow lines.",
            "Two sheets that stand next to each other share straight wires between their facing edges (thresholds, "
            "status, selects). The others meet in the channel on the right: one rail a net, a dot where a sheet joins "
            "it; a line that crosses a rail without a dot does not join it.",
            "Supplies (12V_BUS, 5V5_SW, 3V8_SW, the 5 V and 3.3 V rails, 2V5, N2V5, VADJ, 3P3VAUX) are power symbols "
            "on every sheet, not drawn here. Each net's name stands once on the page, on a small flag beside one of "
            "its wires."]):
        root.text(25.4, 33.0 + i * 3.0, line, size=1.5)
    pages = {b: k + 2 for k, b in enumerate(blocks)}
    problems += sch_root.draw(root, P, shapes, TITLES, ROOT_SAYS, pages, pages[sch_root.HUB])
    print("root: %d sheets, %d nets between them: %d straight from the connector, %d between neighbours, %d on %d "
          "rails (%d stubs cross a rail); %s" % (len(blocks), len(cross), len(P["hubnets"]), len(P["vert"]),
                                                 len(P["chan"]), P["ntracks"], len(P["crossings"]) + len(P["bcross"]),
                                                 paper))
    for b in blocks:
        drawn_new[b].save(HW, is_root=False)
    root.save(HW, is_root=True)
    # the project's own library and tables: every symbol the sheets use, and where KiCad's footprints are
    os.makedirs(os.path.join(HW, "lib"), exist_ok=True)
    mine = sorted((lid.split(":", 1)[1], node) for lid, (node, pins) in kisch.SYMS._sym.items() if lid.startswith(NAME + ":"))
    open(os.path.join(HW, "lib", NAME + ".kicad_sym"), "w").write(kisch.library_text(mine))
    open(os.path.join(HW, "sym-lib-table"), "w").write(
        '(sym_lib_table\n\t(version 7)\n\t(lib (name "%s") (type "KiCad") (uri "${KIPRJMOD}/lib/%s.kicad_sym") (options "") '
        '(descr "Every symbol this board uses; written by gen/draw.py"))\n)\n' % (NAME, NAME))
    fplibs = sorted({foot(i.type).split(":")[0] for i in c.parts.values() if foot(i.type)})
    open(os.path.join(HW, "fp-lib-table"), "w").write(
        "(fp_lib_table\n\t(version 7)\n" + "".join(
            ('\t(lib (name "%s") (type "KiCad") (uri "${KIPRJMOD}/lib/%s.pretty") (options "") (descr "this board\'s"))\n'
             % (l, l)) if l == NAME else
            '\t(lib (name "%s") (type "KiCad") (uri "${KICAD10_FOOTPRINT_DIR}/%s.pretty") (options "") (descr "KiCad\'s own"))\n'
            % (l, l) for l in fplibs) + ")\n")
    pro = os.path.join(HW, NAME + ".kicad_pro")           # KiCad reads a project's own library tables only with this
    if not os.path.exists(pro):
        json.dump({"meta": {"filename": NAME + ".kicad_pro", "version": 3}, "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},
                   "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []}, "sheets": [], "text_variables": {}},
                  open(pro, "w"), indent=2)
    def fp_path(f):
        lib_, name = f.split(":")
        base = PROJECT_FP if lib_ == NAME else os.path.join(share, "footprints", lib_ + ".pretty")
        return os.path.join(base, name + ".kicad_mod")
    missing = [(i.ref, foot(i.type)) for i in c.parts.values() if foot(i.type) and not os.path.exists(fp_path(foot(i.type)))]
    top = os.path.join(HW, NAME + ".kicad_sch")
    kienv.run_cli(["sch", "upgrade", "--force", top])
    erc = os.path.join(HW, "checks", "erc.json")
    kienv.run_cli(["sch", "erc", "--format", "json", "--severity-all", "--units", "mm", "-o", erc, top], ok=(0, 5))
    net = os.path.join(HW, "checks", "netlist.net")
    kienv.run_cli(["sch", "export", "netlist", "--format", "kicadsexpr", "-o", net, top])
    txt = open(net).read()                               # KiCad records the schematic's absolute path: make it relative
    txt = re.sub(r'\(source "[^"]*"\)', '(source "%s")' % os.path.relpath(top, os.path.dirname(net)), txt, count=1)
    open(net, "w").write(txt)

    # ---- the drawing against the model, pin by pin ----
    got = kicad_nets(net)
    bad = ["%s: footprint %s is not in KiCad's libraries" % m for m in missing]
    bad += ["the drawing: " + p for p in problems]
    group = collections.defaultdict(set)                 # KiCad's net -> its pins
    for node, name in got.items():
        group[name].add(node)
    for mnet, nodes in c.nets.items():
        nodes = set(nodes)
        if not nodes:
            continue
        twopin = {n for n in nodes if len(c.parts[n[0]].type.pins) == 2}
        solid = nodes - twopin                           # a two-pin part may be drawn either way round
        names = {got.get(n) for n in solid}
        if None in names:
            bad.append("%s: %s not in KiCad's netlist" % (mnet, sorted(n for n in solid if n not in got)))
            continue
        if len(names) > 1:
            bad.append("%s is in pieces in the drawing: %s" % (mnet, sorted(names)))
            continue
        if solid:
            kn = names.pop()
            if kn != mnet and not kn.startswith("unconnected-"):
                # the board's nets carry the model's names; KiCad must give the drawn net the same one (the root's
                # global labels see to it for the nets the sheets share: gen/sch_root.py)
                bad.append("%s is named %r in KiCad's netlist" % (mnet, kn))
            extra = {n for n in group[kn] if len(c.parts[n[0]].type.pins) > 2} - solid
            if extra:
                bad.append("%s is joined in the drawing to %s" % (mnet, sorted(extra)))
            for ref in {n[0] for n in twopin}:           # the two-pin part has one end on this net
                if not any(got.get((ref, p)) == kn for p in ("1", "2")):
                    bad.append("%s: %s has no end on it in the drawing" % (mnet, ref))
    for ref, inst in c.parts.items():                    # each two-pin part joins the same two nets as in the model
        if len(inst.type.pins) != 2:
            continue
        want = sorted(str(inst.net[p]) for p in ("1", "2"))
        have = [got.get((ref, p)) for p in ("1", "2")]
        if None in have and not all(inst.net[p] is None for p in ("1", "2")):
            bad.append("%s is not in KiCad's netlist" % ref)

    e = json.load(open(erc))
    items = [(v.get("severity"), v.get("type"), v.get("description", ""), sh.get("path", ""))
             for sh in e.get("sheets", []) for v in sh.get("violations", [])]
    waiting = [i for i in items if i[1] in ("isolated_pin_label", "global_label_dangling", "label_dangling")]
    other = [i for i in items if i not in waiting]
    L = ["# The drawn schematic, checked", "",
         "Generated by `gen/draw.py`; do not edit.", "",
         "## The drawing against the model", "",
         "KiCad's exported netlist (`hardware/checks/netlist.net`, %d pins) compared with the model's, pin by pin: "
         % len(got) + ("**the same.**" if not bad else "**%d differences:**" % len(bad)), ""]
    L += ["* " + b for b in bad]
    L += ["", "## KiCad's ERC", "",
          "%d items. %d are labels with one pin, the connector signals whose sheets are not drawn yet. The other %d:"
          % (len(items), len(waiting), len(other)), ""]
    cnt = collections.Counter((s, t) for s, t, d, p in other)
    L += ["| severity | rule | count |", "|---|---|---|"] + ["| %s | %s | %d |" % (s, t, n) for (s, t), n in cnt.items()]
    L.append("")
    open(os.path.join(ROOT, "docs", "SCHEMATIC_CHECKS.md"), "w").write("\n".join(L))
    print("drawn %d sheets; KiCad's netlist has %d pins; against the model: %s" % (
        len(blocks), len(got), "the same" if not bad else "%d DIFFERENCES" % len(bad)))
    for b in bad[:int(os.environ.get("DRAW_DIFFS", "12"))]:
        print("  DIFF  " + b)
    print("ERC: %d items, %d waiting labels, others: %s" % (len(items), len(waiting), dict(cnt)))
    return 1 if bad else 0


def preview(names):
    """Draw the named hand-drawn sheets alone into build/sch_preview, print what done() found, and plot each to a PNG
    to look at (python3 gen/draw.py --only io [rx ...])."""
    import subprocess
    global NEW
    NEW = collections.OrderedDict((n, m) for n, m in NEW.items() if n in names)
    sheets, problems = main(only=names)
    out = os.path.join(ROOT, "build", "sch_preview")
    os.makedirs(out, exist_ok=True)
    for name, s in sheets.items():
        path = s.save(out, is_root=True)
        pdf = os.path.join(out, name + ".pdf")
        kienv.run_cli(["sch", "export", "pdf", "-o", pdf, path])
        subprocess.call(["pdftoppm", "-r", "110", "-png", "-singlefile", pdf, os.path.join(out, name)])
    for p in problems:
        print("  " + p)
    print("%d sheets drawn into %s; %d problems" % (len(sheets), os.path.relpath(out, ROOT), len(problems)))
    return 1 if problems else 0


if __name__ == "__main__":
    # The root sheet's plan walks sets of net names, so its wires came out in a new order on every run (the same
    # drawing, 3000 lines of diff in git). The same seed as gen/board.py's route: the same file on every run.
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, [sys.executable] + sys.argv, dict(os.environ, PYTHONHASHSEED="0"))
    if "--only" in sys.argv:
        sys.exit(preview(sys.argv[sys.argv.index("--only") + 1:]))
    sys.exit(main())
