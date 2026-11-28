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
import kisch                                                            # noqa: E402
import sexp                                                             # noqa: E402
import build_model                                                      # noqa: E402
from model import PWR, GND, IN, OUT, IO, OD, PAS, ANA, NC, LVDS_IN, LVDS_OUT   # noqa: E402

NAME = "CostasLink-FMC"
HW = os.path.join(ROOT, "hardware")
kisch.POWER_LIB = NAME
ETYPE = {PWR: "power_in", GND: "power_in", IN: "input", LVDS_IN: "input", OUT: "output", LVDS_OUT: "output",
         IO: "bidirectional", OD: "open_collector", PAS: "passive", ANA: "passive", NC: "no_connect"}
# KiCad's own two-pin symbols, copied into the project's library under the project's name, so that the project
# opens on a machine whose KiCad has no library tables set up (every symbol the sheets use is in hardware/lib).
STOCK_FROM = {"R": "Device:R", "C": "Device:C", "L": "Device:L", "FB": "Device:FerriteBead", "D": "Device:D",
              "LED": "Device:LED", "TH": "Device:Thermistor_NTC", "J": "Connector:Conn_Coaxial"}
STOCK = {k: "%s:%s" % (NAME, v.split(":")[1]) for k, v in STOCK_FROM.items()}
# a two-pin part's package -> KiCad's footprint
FOOT = {("R", "0402"): "Resistor_SMD:R_0402_1005Metric", ("R", "0603"): "Resistor_SMD:R_0603_1608Metric",
        ("C", "0402"): "Capacitor_SMD:C_0402_1005Metric", ("C", "0603"): "Capacitor_SMD:C_0603_1608Metric",
        ("C", "0805"): "Capacitor_SMD:C_0805_2012Metric", ("C", "1206"): "Capacitor_SMD:C_1206_3216Metric",
        ("FB", "0603"): "Inductor_SMD:L_0603_1608Metric", ("FB", "0402"): "Inductor_SMD:L_0402_1005Metric",
        ("L", "0402"): "Inductor_SMD:L_0402_1005Metric", ("L", "0603"): "Inductor_SMD:L_0603_1608Metric",
        ("L", "4020"): "Inductor_SMD:L_Changjiang_FNR4020S",       # a shielded 4 x 4 x 2 mm power inductor
        ("D", "SMA"): "Diode_SMD:D_SMA", ("L", "1008"): "Inductor_SMD:L_1008_2520Metric",
        ("R", "0805"): "Resistor_SMD:R_0805_2012Metric", ("LED", "0603"): "LED_SMD:LED_0603_1608Metric",
        ("TH", "0402"): "Resistor_SMD:R_0402_1005Metric"}
PROJECT_FP = os.path.join(HW, "lib", NAME + ".pretty")   # footprints this board brings (rev A's, GPSDO's, drawn)


def foot(ptype):
    """The footprint's full name: a two-pin part's from its package, an IC's as its definition gives it."""
    fp = ptype.footprint or ""
    return fp if ":" in fp or not fp else FOOT[(ptype.prefix, fp)]
TITLES = {"fmc": "the FMC connector and the identity EEPROM", "power": "power: every rail from the 12 V bus",
          "io": "where the FPGA's slow lines cross into the module", "synth": "the two synthesizers",
          "clocks": "references, the VCXO's loops, 1 pps, the ADC's clock", "tx": "the transmitter",
          "rx": "the receiver and its arms", "cmp": "the window and sign comparators", "adc": "the fast ADC",
          "dac": "the threshold and trim DACs", "det": "the detector inputs", "trig": "the trigger outputs",
          "hk": "expanders, telemetry, LEDs", "ant": "the antenna jacks and their mast feeds"}
PAPER = {"fmc": "A2", "power": "A0", "io": "A1", "synth": "A1", "clocks": "A0", "tx": "A0", "rx": "A0", "cmp": "A1",
         "adc": "A1", "dac": "A2", "det": "A1", "trig": "A1", "hk": "A0", "ant": "A1"}
ROWPITCH = {"fmc": 142.24}      # the height a row of cells takes; the connector's units are tall
PITCH = 116.84
STUB = 5.08


UNIT_OF = {}                    # a symbol's lib id -> {pin number: unit}
SIDE_OF = {}                    # a symbol's lib id -> {pin number: the side of the box it is on}
SOURCES = set()                 # (part type's value, pin name): a regulator's output, drawn as a power output
DIR = {"left": (-1, 0), "right": (1, 0), "top": (0, -1), "bottom": (0, 1)}
# outputs that release their line: a serial bus's data-out shared by several parts (the model's tristate_out), and
# the LMG1025's OUTH, which is open while OUTL pulls low (its truth table), joined to OUTL as its data sheet says
TRISTATE = {("LMG1025-Q1", "OUTH")}
FLAGGED = set()                 # derived nodes already given a PWR_FLAG: one flag for the whole schematic


def lib_id(ptype):
    return "%s:%s" % (NAME, re.sub(r"[^A-Za-z0-9_+.-]", "_", ptype.value))


def define(ptype):
    """A box symbol for an IC; for a connector, one unit per row of the connector, pins in position order."""
    lid = lib_id(ptype)
    if kisch.SYMS.has(lid):
        return lid, UNIT_OF[lid]
    unit_of = {}
    if ptype.prefix == "J":
        rows = collections.OrderedDict()
        for p in ptype.pins:
            rows.setdefault(re.match(r"[A-Za-z]*", p.num).group(0), []).append(p)
        units = []
        for ui, (row, pins) in enumerate(rows.items(), 1):
            units.append(dict(right=[(p.num, p.name, "no_connect" if p.kind == NC else "passive") for p in pins]))
            for p in pins:
                unit_of[p.num] = ui
        SIDE_OF[lid] = {p.num: "right" for p in ptype.pins}
    else:
        side = {"left": [], "right": [], "top": [], "bottom": []}
        src = set()                         # a regulator's output drives its rail: one pin says so, its twins are passive
        for p in ptype.pins:
            where = ("top" if p.kind == PWR else "bottom" if p.kind == GND else
                     "left" if p.kind in (IN, LVDS_IN, ANA, PAS) else "right")
            et = "tri_state" if (ptype.value, p.name) in TRISTATE else ETYPE[p.kind]
            if (ptype.value, p.name) in SOURCES:
                et = "passive" if p.name in src else "power_out"
                src.add(p.name)
            side[where].append((p.num, p.name, et))
            unit_of[p.num] = 1
            SIDE_OF.setdefault(lid, {})[p.num] = where
        units = [side]
    kisch.make_box(lid, units, ref=ptype.prefix, value=ptype.value)
    UNIT_OF[lid] = unit_of
    return lid, unit_of


def flag():
    lid = NAME + ":PWR_FLAG"
    if not kisch.SYMS.has(lid):
        kisch.SYMS.define(lid, "\n".join([
            '(symbol "PWR_FLAG"', '(power)', '(pin_numbers (hide yes))', '(pin_names (offset 0) (hide yes))',
            '(exclude_from_sim no) (in_bom yes) (on_board yes)',
            '(property "Reference" "#FLG" (at 0 1.905 0) (effects (font (size 1.27 1.27)) (hide yes)))',
            '(property "Value" "PWR_FLAG" (at 0 3.81 0) (effects (font (size 1.27 1.27))))',
            '(property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
            '(property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
            '(symbol "PWR_FLAG_0_0" (pin power_out line (at 0 0 90) (length 0) (name "pwr" (effects (font (size 1.27 1.27)))) '
            '(number "1" (effects (font (size 1.27 1.27))))))',
            '(symbol "PWR_FLAG_0_1" (polyline (pts (xy 0 0) (xy 0 1.27) (xy -1.016 1.905) (xy 0 2.54) (xy 1.016 1.905) (xy 0 1.27)) '
            '(stroke (width 0) (type default)) (fill (type none))))',
            '(embedded_fonts no)', ')']))
    return lid


class Drawer:
    def __init__(self, c, block, paper="A2"):
        paper = PAPER.get(block, paper)
        self.c, self.block = c, block
        self.s = kisch.Sch(NAME, block + ".kicad_sch", paper=paper,
                           title="%s: %s" % (NAME, TITLES.get(block, block)), rev="A", date="2026-11-25",
                           company="Jason Gallicchio with Claude",
                           comments=["Drawn by gen/draw.py from the model (gen/blocks.py): a view, not the source",
                                     "CERN-OHL-P-2.0"])
        self.inst = [i for i in c.parts.values() if i.block == block]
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
            if net in self.c.derived and net not in FLAGGED and inline is None:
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


def main():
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
    root = kisch.Sch(NAME, NAME + ".kicad_sch", paper="A3", title=NAME + ": one low-latency radio link on an FMC card",
                     rev="A", date="2026-11-25", company="Jason Gallicchio with Claude",
                     comments=["Drawn by gen/draw.py from the model: a view, not the source", "CERN-OHL-P-2.0"])
    root.text(25.4, 25.4, NAME + ": the circuit, one sheet per block (drawn from the model, gen/blocks.py)", size=2.5, bold=True)
    pinmaps = {}
    for k, b in enumerate(blocks):
        d = Drawer(c, b)
        s = d.run()
        def home(r):                                     # the sheet a rail's mark goes on: its regulator's
            g = c.regs.get(r)
            return c.parts[g["ref"]].block if g and g["ref"] in c.parts else "power"
        marks = carrier if b == "fmc" else [r for r in unmade if home(r) == b]
        if marks:                                        # a "driven" mark for each rail that starts on this sheet
            for j, r in enumerate(marks):
                fx, fy = 40.64 + j * 30.48, 33.02
                s.wire(fx, fy, fx + 7.62, fy)
                s.power(r, fx, fy)
                s.sym(flag(), fx + 7.62, fy, ref="#FLG%s%02d" % ("" if b == "fmc" else "P%d" % k, j + 1), value="PWR_FLAG")
            if b == "fmc":
                fx = 40.64 + len(marks) * 30.48
                s.wire(fx, 33.02, fx + 7.62, 33.02)
                s.sym(flag(), fx + 7.62, 33.02, ref="#FLG00", value="PWR_FLAG")
                s.power("GND", fx, 33.02)
            s.text(40.64, 20.32, "the carrier's supplies enter here (the marks tell KiCad's ERC they are driven)" if b == "fmc"
                   else "rails that arrive from outside, are made through an inductor, or are fed by two parts at once: marked as driven", size=1.27)
        # which of this sheet's resistors share a package on the board (floorplan.ARRAYS: the model and this drawing
        # keep the four resistors; the board, the BOM and the placement list have the array)
        import floorplan as _FP
        packed = [(a, m) for a, m in sorted(getattr(_FP, "ARRAYS", {}).items()) if m[0] in c.parts and c.parts[m[0]].block == b]
        if packed:
            s.text(40.64, 12.7, "On the board these are fitted as 0402 x 4 arrays (%s, %s): %s" % (
                _FP.ARRAY_PART["value"], _FP.ARRAY_PART["mpn"],
                ";  ".join("%s = %s" % (a, " ".join(m)) for a, m in packed)), size=1.27)
        s.save(HW, is_root=False)
        pinmaps.update(d.pinmap)
        root.sheet(25.4 + (k % 5) * 76.2, 50.8 + (k // 5) * 63.5, 63.5, 38.1, TITLES.get(b, b), b + ".kicad_sch", k + 2)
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
    for b in bad[:12]:
        print("  DIFF  " + b)
    print("ERC: %d items, %d waiting labels, others: %s" % (len(items), len(waiting), dict(cnt)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
