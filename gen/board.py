#!/usr/bin/env python3
"""Make hardware/CostasLink-FMC.kicad_pcb from the model and the floorplan.

    python3 gen/board.py            placement, then the copper (gen/copper.py), the fills, DRC
    python3 gen/board.py --place    placement only (and a picture of it)
    python3 gen/board.py --input    only build/board_input.json: the model's parts, values and nets, for the release

Two processes: this one (the system's Python) builds the model and writes what the board needs to
build/board_input.json; the same file then runs inside KiCad's own Python (--inside), where pcbnew is.

Placement (docs/METHOD.md): every chip and connector at its anchor in gen/floorplan.py; every two-pin part at the pin
it serves, as the rules of CLAUDE_PCB.md section 5 say: a shunt stands at its pin with its signal pad toward the
chip, a decoupling capacitor at a supply pin of the chip the model declared it with, a series part on the line
between its two ends; a part on a node that no chip touches hangs off the part already placed on that node. Then
everything not fixed is pushed apart until no two courtyards on one face come within GAP of each other.
"""
import json
import math
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
INPUT = os.path.join(ROOT, "build", "board_input.json")


def outer():
    import subprocess
    import kienv
    import build_model
    import draw
    c = build_model.build()
    supplies = sorted(set(c.rails) | set(c.derived) | {"GND"})
    parts = {}
    for i, (ref, inst) in enumerate(c.parts.items()):
        parts[ref] = dict(fp=draw.foot(inst.type), value=inst.value, block=inst.block, dnp=inst.dnp, order=i,
                          lcsc=inst.type.lcsc, mpn=inst.type.mpn, prefix=inst.type.prefix, pkg=inst.type.footprint,
                          pins={n: net for n, net in inst.net.items()}, npins=len(inst.type.pins),
                          names={p.num: p.name for p in inst.type.pins})
    # The resistor arrays (floorplan.ARRAYS): four of the model's two-pin resistors in one package on the board. The
    # model and its rules keep the four; the schematic (gen/arrays.py: RN700A to D), the board, the BOM and the placement list have the array.
    import floorplan as FP
    for arr, members in getattr(FP, "ARRAYS", {}).items():
        pins, names, first = {}, {}, parts[members[0]]
        for m, (leg, node) in zip(members, FP.ARRAY_PINS):
            r = parts.pop(m)
            pins[str(leg)], pins[str(node)] = r["pins"]["1"], r["pins"]["2"]
            names[str(leg)], names[str(node)] = m + ".1", m + ".2"
        parts[arr] = dict(fp=FP.ARRAY_PART["fp"], value=FP.ARRAY_PART["value"], block=first["block"], dnp=False,
                          order=first["order"], lcsc=FP.ARRAY_PART["lcsc"], mpn=FP.ARRAY_PART["mpn"], prefix="RN",
                          pkg="0402x4", pins=pins, npins=8, names=names, packs=list(members))
    json.dump(dict(parts=parts, supplies=supplies, pairs=c.pairs), open(INPUT, "w"), indent=0)
    if "--input" in sys.argv:                            # the model's parts and nets for the release, no board
        print("board: wrote %s (%d parts)" % (os.path.relpath(INPUT, ROOT), len(parts)))
        return 0
    p = subprocess.Popen(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:], cwd=ROOT, text=True,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=1,
                         env=dict(os.environ, PYTHONHASHSEED="0", PYTHONUNBUFFERED="1"))
    for line in p.stdout:
        if "Font '" not in line:
            sys.stdout.write(line)
            sys.stdout.flush()
    return p.wait()


if __name__ == "__main__" and "--inside" not in sys.argv:
    sys.exit(outer())

import pcbnew                                                           # noqa: E402
import board_info as BI                                                 # noqa: E402
import floorplan as F                                                   # noqa: E402
import netclass as NCL                                                  # noqa: E402
import stack as ST                                                      # noqa: E402

OUT_PCB = os.path.join(os.environ["COSTASLINK_OUT"], BI.NAME + ".kicad_pcb") if os.environ.get("COSTASLINK_OUT") else BI.PCB
BAND = 1.6                  # mm beyond a fine-pitch chip's courtyard kept for its fan-out vias
GAP = 0.25                  # mm between courtyards (JLCPCB places 0402s 0.2 mm apart, pad to pad; courtyards are
                            # already 0.15 to 0.25 beyond the pads)
SHARE = os.path.join(os.path.dirname(os.path.dirname(pcbnew.__file__)) if False else "", "")


def mm(v):
    return pcbnew.FromMM(v)


def P(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


def B(v):
    return (pcbnew.ToMM(v.x), pcbnew.ToMM(v.y))


def fp_path(name):
    import kienv
    lib, fn = name.split(":")
    if lib == BI.NAME:
        return os.path.join(BI.HW, "lib", BI.NAME + ".pretty")
    return os.path.join(kienv.share(), "footprints", lib + ".pretty")


_CACHE = {}


def load_fp(name):
    lib, fn = name.split(":")
    fp = pcbnew.FootprintLoad(fp_path(name), fn)
    if fp is None:
        raise SystemExit("board: footprint %s not found" % name)
    return fp


# ---------------------------------------------------------------------------------------------------------------
class Part:
    """A footprint's geometry at the origin, for each of the four rotations: its courtyard box and its pads."""

    def __init__(self, ref, d, fp):
        self.ref, self.d, self.fp = ref, d, fp
        self.side = "F"
        self.x = self.y = 0.0
        self.rot = 0
        self.fixed = False
        self.home = None
        self.geo = {}
        fp.SetPosition(P(0, 0))
        for rot in (0, 90, 180, 270):
            fp.SetOrientationDegrees(rot)
            cy = fp.GetCourtyard(pcbnew.F_CrtYd)
            if cy.OutlineCount():
                bb = cy.BBox()
                box = (pcbnew.ToMM(bb.GetX()), pcbnew.ToMM(bb.GetY()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()))
            else:
                bb = fp.GetBoundingBox(False)
                box = (pcbnew.ToMM(bb.GetX()), pcbnew.ToMM(bb.GetY()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()))
            pads = {}
            for pad in fp.Pads():
                if pad.GetNumber():
                    pads.setdefault(pad.GetNumber(), B(pad.GetPosition()))
                pb = pad.GetBoundingBox()                 # a leg past the courtyard (rev A's SMA): the box grows
                box = (min(box[0], pcbnew.ToMM(pb.GetX()) - 0.1), min(box[1], pcbnew.ToMM(pb.GetY()) - 0.1),
                       max(box[2], pcbnew.ToMM(pb.GetRight()) + 0.1), max(box[3], pcbnew.ToMM(pb.GetBottom()) + 0.1))
            self.geo[rot] = (box, pads)
        fp.SetOrientationDegrees(0)
        self.th = any(p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH for p in fp.Pads())   # occupies both faces
        pts = list(self.geo[0][1].values())
        near = min((math.hypot(a[0] - b[0], a[1] - b[1]) for i, a in enumerate(pts) for b in pts[i + 1:]), default=9)
        # a fine-pitch chip owns a band beyond its courtyard for its fan-out (CLAUDE_PCB.md section 5)
        self.band = BAND if (len(pts) >= 8 and near <= 0.66 and ref != "J101") else 0.0
        # a small chip at that pitch (an SC70's five or six pads): no band, but its pins' via places are kept clear of
        # two-pin parts on both faces like a larger chip's (2026-11-27: a pull-up and a bypass capacitor on the back
        # stood where a five-pin inverter's two signal pins put their vias, and both pins went without)
        self.fine = (4 <= len(pts) < 8 and near <= 0.66)

    def box(self):
        (x0, y0, x1, y1), _ = self.geo[self.rot]
        if self.side == "B":
            y0, y1 = -y1, -y0                     # pcbnew's flip mirrors y (CLAUDE_PCB.md section 5)
        return (self.x + x0, self.y + y0, self.x + x1, self.y + y1)

    def pad(self, num):
        _, pads = self.geo[self.rot]
        px, py = pads[num]
        if self.side == "B":
            py = -py
        return (self.x + px, self.y + py)

    def pads(self):
        return list(self.geo[self.rot][1])

    def faces(self):
        return {"F", "B"} if self.th else {self.side}


def rf_corridors(pl, half=0.9):
    """The straight 50 ohm runs between fixed parts (the RF chains, the anchored receive end) as keep-outs for every
    other part: a line is not a part, and the annealer and the legalizer had put the RF detector on the line between
    the last gain stage and the balun, which then went round it at 0.15 mm (2026-11-26). Each net's fixed pads in order
    along the run's longer axis; a pair whose box is under 2 mm across is a run, the rest are left to the router."""
    out = []
    for net in sorted(NCL.RF_NETS):
        pts = sorted(pl.parts[r].pad(n) for r, n in pl.net_pins.get(net, []) if pl.parts[r].fixed)
        if len(pts) < 2:
            continue
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        if max(ys) - min(ys) > max(xs) - min(xs):
            pts.sort(key=lambda q: q[1])
        for a, b in zip(pts, pts[1:]):
            x0, x1 = sorted((a[0], b[0]))
            y0, y1 = sorted((a[1], b[1]))
            if min(x1 - x0, y1 - y0) < 2.0 and max(x1 - x0, y1 - y0) > 0.8:
                out.append((x0 - half, y0 - half, x1 + half, y1 + half))
    return out


def overlap(a, b, gap=GAP):
    return not (a[2] + gap <= b[0] or b[2] + gap <= a[0] or a[3] + gap <= b[1] or b[3] + gap <= a[1])


class Placer:
    def __init__(self, data, parts):
        self.data = data
        self.parts = parts
        self.supplies = set(data["supplies"])
        self.order = sorted(parts, key=lambda r: data["parts"][r]["order"])
        self.net_pins = {}
        for ref, d in data["parts"].items():
            for num, net in d["pins"].items():
                if net:
                    self.net_pins.setdefault(net, []).append((ref, num))
        self.placed = set()
        self.keep = []                            # rectangles no part may enter (holes, fiducials)

    def is_chip(self, ref):
        d = self.data["parts"][ref]
        return d["npins"] > 2 or d["prefix"] in ("J", "T")       # a jack is what its parts hang off

    def chip_pins(self, net, exclude=()):
        return [(r, n) for r, n in self.net_pins.get(net, []) if self.is_chip(r) and r in self.placed and r not in exclude]

    def centre(self, ref):
        b = self.parts[ref].box()
        return ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)

    # ---- the anchored parts, then the chips the floorplan leaves to the placer ----
    def anchor(self):
        for ref, (x, y, rot, side) in F.A.items():
            if ref not in self.parts:
                continue
            p = self.parts[ref]
            p.x, p.y, p.rot, p.side = x, y, rot, side
            p.fixed = ref in F.FIXED
            self.placed.add(ref)
        loose = [r for r in self.order if self.is_chip(r) and r not in self.placed]
        for _ in range(3):
            for ref in loose:
                if ref in self.placed:
                    continue
                pts = []
                for num, net in self.data["parts"][ref]["pins"].items():
                    if net and net not in self.supplies:
                        pts += [self.parts[r].pad(n) for r, n in self.chip_pins(net)]
                if pts:
                    p = self.parts[ref]
                    p.x = sum(q[0] for q in pts) / len(pts)
                    p.y = sum(q[1] for q in pts) / len(pts)
                    self.placed.add(ref)
        for ref in loose:
            if ref not in self.placed:
                print("   PLACER: %s has no anchor and no placed neighbour" % ref)
                self.parts[ref].x, self.parts[ref].y = F.L / 2, F.W / 2
                self.placed.add(ref)

    # ---- the RF chains, in a line ----
    def pin_of(self, ref, name):
        """A pin's number from its number or its name."""
        d = self.data["parts"][ref]
        if name in d["pins"]:
            return name
        names = d.get("names", {})
        for num, nm in names.items():
            if nm == name:
                return num
        raise KeyError("%s has no pin %s" % (ref, name))

    def chains(self):
        laid = 0
        for name, ch in F.CHAINS.items():
            dirn = ch["dir"]
            if ch.get("anchor"):
                ref, pin, (ax, ay) = ch["anchor"]
                p = self.parts[ref]
                px, py = p.pad(pin)
                cx, cy = px, py
            else:
                cx, cy = ch["start"]
            for it in ch["items"]:
                if it[0] == "g":
                    cx += dirn * it[1]
                    continue
                if it[0] == "c":                          # ("c", ref, its pin, after ref, after pin)
                    _, ref, a, bref, bpin = it
                    if ref not in self.parts or bref not in self.parts:
                        print("   CHAIN %s: no part %s or %s" % (name, ref, bref))
                        continue
                    p, q = self.parts[ref], self.parts[bref]
                    a, bpin = self.pin_of(ref, a), self.pin_of(bref, bpin)
                    qx, qy = q.pad(bpin)
                    qc = self.centre(bref)
                    ux, uy = qx - qc[0], qy - qc[1]
                    if abs(ux) >= abs(uy):
                        ux, uy = (1 if ux >= 0 else -1), 0
                    else:
                        ux, uy = 0, (1 if uy >= 0 else -1)
                    self.orient(ref, a, ux, uy)
                    box, pads = p.geo[p.rot]
                    qb = q.box()
                    edge = (qb[2] if ux > 0 else qb[0]) if ux else (qb[3] if uy > 0 else qb[1])
                    if ux:
                        p.x = edge + ux * 0.05 - (box[0] if ux > 0 else box[2])
                        p.y = qy - pads[a][1]
                    else:
                        p.y = edge + uy * 0.05 - (box[1] if uy > 0 else box[3])
                        p.x = qx - pads[a][0]
                    p.fixed = True
                    self.placed.add(ref)
                    laid += 1
                    continue
                kind, ref, a = it[0], it[1], it[2]
                if ref not in self.parts:
                    print("   CHAIN %s: no part %s" % (name, ref))
                    continue
                p = self.parts[ref]
                a = self.pin_of(ref, a)
                if kind == "s":
                    b = self.pin_of(ref, it[3])
                    # the rotation that puts pin b further along the line than pin a
                    best = None
                    for rot in (0, 90, 180, 270):
                        _, pads = p.geo[rot]
                        dx = (pads[b][0] - pads[a][0]) * dirn
                        dy = abs(pads[b][1] - pads[a][1])
                        sc = dx - 2 * dy
                        if best is None or sc > best[0]:
                            best = (sc, rot)
                    p.rot = best[1]
                    _, pads = p.geo[p.rot]
                    box = p.geo[p.rot][0]
                    # its near courtyard edge at the cursor, pin a on the line
                    p.x = cx - (box[0] if dirn > 0 else box[2])
                    p.y = cy - pads[a][1]
                    # step past the part's far courtyard edge so the next one does not overlap
                    bb = p.box()
                    cx = (bb[2] if dirn > 0 else bb[0]) + dirn * 0.15
                else:
                    side = it[3]
                    far = "2" if a == "1" else "1"
                    self.orient(ref, a, 0, side)                # its far pad away from the line, +Y or -Y
                    _, pads = p.geo[p.rot]
                    box = p.geo[p.rot][0]
                    half_w = (box[2] - box[0]) / 2
                    p.x = cx + dirn * (half_w + 0.05) - (box[0] + box[2]) / 2
                    edge = box[1] if side > 0 else box[3]       # the courtyard edge toward the line
                    p.y = cy + side * 0.45 - edge
                    bb = p.box()
                    cx = (bb[2] if dirn > 0 else bb[0]) + dirn * 0.15
                p.fixed = True
                self.placed.add(ref)
                laid += 1
        return laid

    # ---- the cells placed by hand: a chip's own parts at the pins they serve, the same for each chip of a kind ----
    def cells(self):
        """floorplan.CELLS: chip -> {ref: (the pad that faces what it serves, the direction its other pad points, its
        centre from the chip's, its face)}. The baseband amplifiers' resistors and the comparators' bypass and threshold
        parts (2026-11-26: placed by the generic rule they stood outside every chip's fan-out band, and in a cluster
        the bands join: the amplifiers' resistors were 4 to 8 mm from their pins and the comparators' bypass capacitors
        8 to 12 mm from theirs)."""
        n = 0
        for u, cell in getattr(F, "CELLS", {}).items():
            if u not in self.parts:
                continue
            cx, cy = self.centre(u)
            for ref, spec in cell.items():
                near, ux, uy, dx, dy = spec[:5]
                side = spec[5] if len(spec) > 5 else "F"
                if ref not in self.parts:
                    print("   CELL %s: no part %s" % (u, ref))
                    continue
                p = self.parts[ref]
                p.side = side
                # (Until 2026-11-27 the y direction was turned over for a part on the back, "the back mirrors y".
                # The part's pads are already taken on its own face: every back-side part of a cell with a north or
                # south direction stood reversed, among them the amplifiers' common-mode resistors and the
                # modulator's 124 ohm; tools/cell_pads.py reads each cell part's pads back from the board.)
                self.orient(ref, near, ux, uy)
                b = p.box()
                p.x += cx + dx - (b[0] + b[2]) / 2
                p.y += cy + dy - (b[1] + b[3]) / 2
                p.fixed = True
                p.home = (u, None)
                self.placed.add(ref)
                n += 1
        return n

    # ---- the two-pin parts ----
    def two_pins(self):
        todo = [r for r in self.order if not self.is_chip(r) and r not in self.placed]
        first = list(getattr(F, "HANG", {}))        # the hung parts first, in the floorplan's order
        todo = [r for r in first if r in todo] + [r for r in todo if r not in first]
        used = {}                                  # (chip, pin) -> how many parts already hang there
        for _ in range(8):
            left = []
            for ref in todo:
                if not self.place_two(ref, used):
                    left.append(ref)
            if not left or len(left) == len(todo):
                todo = left
                break
            todo = left
        for ref in todo:
            print("   PLACER: %s found no home" % ref)
            self.parts[ref].x, self.parts[ref].y = F.L / 2, F.W / 2
            self.placed.add(ref)

    def last_chip_before(self, ref, nets):
        """The chip declared nearest before `ref` in the model with a pin on one of `nets` (its decoupling's owner)."""
        i = self.order.index(ref)
        for r in reversed(self.order[:i]):
            if self.is_chip(r) and r in self.placed and any(net in nets for net in self.data["parts"][r]["pins"].values()):
                return r
        for r in self.order[i:]:
            if self.is_chip(r) and r in self.placed and any(net in nets for net in self.data["parts"][r]["pins"].values()):
                return r
        return None

    def place_two(self, ref, used):
        d = self.data["parts"][ref]
        n1, n2 = d["pins"].get("1"), d["pins"].get("2")
        s1, s2 = n1 in self.supplies, n2 in self.supplies
        p = self.parts[ref]
        hang = getattr(F, "HANG", {}).get(ref)    # the floorplan names the pin it stands at (the transmit drive's
        if hang and hang[0] in self.placed:       # resistors at the modulator's baseband pins), as a block four wide
            return self.stand(ref, hang[0], self.pin_of(hang[0], hang[1]), hang[2], used, block=True, shift=hang[3])
        if s1 and s2:                              # decoupling: at a supply pin of its chip, the ground pad outward
            rail = n2 if n1 == "GND" else n1
            chip = self.last_chip_before(ref, {rail})
            if chip is None:
                chip = self.last_chip_before(ref, {n1, n2})
            if chip is None:                       # a feed between two derived nodes: off whatever is placed there
                return self.hang(ref, n1, "1") or self.hang(ref, n2, "2")
            pins = [n for n, net in self.data["parts"][chip]["pins"].items() if net == rail] or \
                   [n for n, net in self.data["parts"][chip]["pins"].items() if net in (n1, n2)]
            pin = self.bypass_pin(chip, rail, pins, d["value"])
            near = "1" if n1 == rail else "2"
            if self.to_back(ref, chip):
                return self.under(ref, chip, pin, near, used)
            return self.stand(ref, chip, pin, near, used)
        if s1 != s2:                               # a shunt: at a chip pin of its signal net, the signal pad nearer
            sig, near = (n2, "2") if s1 else (n1, "1")
            cand = self.chip_pins(sig)
            if cand:
                cand.sort(key=lambda rn: abs(self.data["parts"][rn[0]]["order"] - d["order"]))
                return self.stand(ref, cand[0][0], cand[0][1], near, used)
            return self.hang(ref, sig, near)
        # a series part: between the chip pins of its two nets, or hanging off what is placed on either
        c1, c2 = self.chip_pins(n1), self.chip_pins(n2)
        if c1 and c2:
            a = min(c1, key=lambda rn: abs(self.data["parts"][rn[0]]["order"] - d["order"]))
            b = min(c2, key=lambda rn: abs(self.data["parts"][rn[0]]["order"] - d["order"]))
            pa, pb = self.parts[a[0]].pad(a[1]), self.parts[b[0]].pad(b[1])
            if math.hypot(pa[0] - pb[0], pa[1] - pb[1]) < 8.0:
                return self.between(ref, pa, pb)
            near_a = abs(self.data["parts"][a[0]]["order"] - d["order"]) <= abs(self.data["parts"][b[0]]["order"] - d["order"])
            return self.stand(ref, *(a + ("1",)) if near_a else b + ("2",), used=used)
        if c1:
            return self.stand(ref, c1[0][0], c1[0][1], "1", used)
        if c2:
            return self.stand(ref, c2[0][0], c2[0][1], "2", used)
        for net, near in ((n1, "1"), (n2, "2")):
            if self.hang(ref, net, near):
                return True
        return False

    @staticmethod
    def _farads(v):
        """A capacitor's value from its name (100p, 4u7, 10u), for comparing two of them; 0 if it does not read."""
        m = re.match(r"^(\d+)([pnu])(\d*)$", v or "")
        if not m:
            return 0.0
        return float(m.group(1) + "." + (m.group(3) or "0")) * {"p": 1e-12, "n": 1e-9, "u": 1e-6}[m.group(2)]

    def bypass_pin(self, chip, rail, pins, value):
        """Which of a chip's pins on one rail the next bypass capacitor goes to. The model declares them pin by pin,
        each pin's from the smallest up (100 pF, 100 nF, 10 uF): a capacitor larger than the one before it shares that
        one's pin, and any other starts at the next pin, the first unused one at least 0.9 mm from every pin already
        served. (2026-11-26: every capacitor went to the chip's first pin on the rail, because the count of what a pin
        already had was kept under another key: the ADC's four 100 nF stood in a line out from pin 49, 3 to 9 mm from
        it, and seven of its eight supply pins had none.)"""
        st = self.__dict__.setdefault("_bypass", {})
        used, last = st.setdefault((chip, rail), ([], None))
        v = self._farads(value)
        if last is not None and v > last[1] > 0:
            pin = last[0]
        else:
            c = self.parts[chip]
            free = [n for n in pins if n not in used]
            far = [n for n in free if all(math.hypot(c.pad(n)[0] - c.pad(u)[0], c.pad(n)[1] - c.pad(u)[1]) >= 0.9
                                          for u in used)]
            pin = (far or free or [min(pins, key=used.count)])[0]
        used.append(pin)
        st[(chip, rail)] = (used, (pin, v))
        return pin

    BACK_PKGS = ("0402", "0603")
    FLIP_PKGS = ("0402", "0603", "0805", "1206")   # what may take the back when the top's free spot is further: the
                                                   # regulators' 10 uF capacitors too (1.8 mm tall, under the 4.7 mm
                                                   # the carrier's side allows)
    KEEP_TOP = {"U320", "U330", "J101"}            # the bucks' hot loops stay on the top with their chip

    def to_back(self, ref, chip):
        """A small decoupling capacitor goes on the back, under the pin it serves: the top then keeps every chip's
        escape open (the modulator's baseband pins were walled in by their own capacitors on the top)."""
        d = self.data["parts"][ref]
        return d["prefix"] == "C" and d.get("pkg") in self.BACK_PKGS and chip not in self.KEEP_TOP and \
            self.parts[chip].side == "F" and not self.parts[ref].fixed

    def under(self, ref, chip, pin, near, used):
        """On the back face, just outside the pin's tip, its long axis pointing out from the chip."""
        p, c = self.parts[ref], self.parts[chip]
        px, py = c.pad(pin)
        bx = c.box()
        dists = {(-1, 0): px - bx[0], (1, 0): bx[2] - px, (0, -1): py - bx[1], (0, 1): bx[3] - py}
        ux, uy = min(dists, key=dists.get)
        p.side = "B"
        self.orient(ref, near, ux, uy)           # pads taken on the part's own face (rev B: "-uy" turned half over)
        k = used.get((chip, pin, "B"), 0)
        used[(chip, pin, "B")] = k + 1
        box = p.box()
        w, h = box[2] - box[0], box[3] - box[1]
        p.x, p.y = 0.0, 0.0
        b0 = p.box()
        cx0, cy0 = (b0[0] + b0[2]) / 2, (b0[1] + b0[3]) / 2
        half = (w if ux else h) / 2
        dist = 2.4 + half + k * (2 * half + GAP)      # past the fan-out's two rows of vias (gen/copper.plan_fan)
        side_off = (k % 2) * 0.0
        p.x = px + ux * dist - cx0 + (0 if ux else side_off)
        p.y = py + uy * dist - cy0
        p.home = (chip, pin)
        p.dec = True                              # a bypass capacitor under its pin: first to its place (legalize)
        self.placed.add(ref)
        return True

    def orient(self, ref, near, ux, uy):
        """Turn a two-pin part so that its pad `near` faces -u (toward what it serves) and the other +u."""
        p = self.parts[ref]
        best = None
        for rot in (0, 90, 180, 270):
            _, pads = p.geo[rot]
            far = "2" if near == "1" else "1"
            ax, ay = pads[far][0] - pads[near][0], pads[far][1] - pads[near][1]
            score = ax * ux + ay * uy
            if best is None or score > best[0]:
                best = (score, rot)
        p.rot = best[1]

    def stand(self, ref, chip, pin, near, used, block=False, shift=0.0):
        """Put `ref` outside `chip`'s courtyard straight out from `pin`, the pad `near` toward the pin. With `block`,
        the parts at one pin fill rows four wide instead of one line outward (eleven parts stand at each of the
        modulator's baseband pins: in a line the last was 12 mm from the pin)."""
        p, c = self.parts[ref], self.parts[chip]
        px, py = c.pad(pin)
        cx, cy = self.centre(chip)
        bx = c.box()
        dx, dy = px - cx, py - cy
        # the side the pin is on: the courtyard edge it is nearest
        dists = {(-1, 0): px - bx[0], (1, 0): bx[2] - px, (0, -1): py - bx[1], (0, 1): bx[3] - py}
        if c.side == "B" or len(self.data["parts"][chip]["pins"]) > 60:
            ux, uy = (1, 0) if dx >= 0 else (-1, 0)     # the connector (on the back): out toward the board
            if chip == "J101":
                ux, uy = (1, 0)
        else:
            ux, uy = min(dists, key=dists.get)
        self.orient(ref, near, ux, uy)
        k = used.get((chip, pin), 0)
        used[(chip, pin)] = k + 1
        box, pads = p.geo[p.rot]
        half = (box[2] - box[0]) / 2 if ux else (box[3] - box[1]) / 2
        if c.side == "B":                         # on the back the part above is free: sit on top beside the pin
            edge = 0.0
        else:
            edge = dists[(ux, uy)] + (0.0 if block else getattr(c, "band", 0.0))
        dist = edge + GAP + half + 0.05 + k * (2 * half + GAP)
        ox = (box[0] + box[2]) / 2
        oy = (box[1] + box[3]) / 2
        lat = 0.0
        if block:
            wide = (box[3] - box[1]) if ux else (box[2] - box[0])
            dist = edge + GAP + half + 0.05 + (k // 4) * (2 * half + GAP)
            lat = ((k % 4) - 1.5) * (wide + GAP) + shift
        p.x = px + ux * dist - ox + (0.0 if ux else lat)
        p.y = py + uy * dist - oy + (lat if ux else 0.0)
        if c.side == "B":                         # the connector: east of its pad field, level with the pin
            p.x = F.CONN_CLEAR_X + 1.0 + 1.2 * k - ox
            p.y = py - oy
        p.home = (chip, pin)
        self.placed.add(ref)
        return True

    def between(self, ref, pa, pb):
        p = self.parts[ref]
        ux, uy = pb[0] - pa[0], pb[1] - pa[1]
        n = math.hypot(ux, uy) or 1.0
        ux, uy = ux / n, uy / n
        if abs(ux) >= abs(uy):
            ux, uy = (1 if ux > 0 else -1), 0
        else:
            ux, uy = 0, (1 if uy > 0 else -1)
        self.orient(ref, "1", ux, uy)
        box, _ = p.geo[p.rot]
        p.x = (pa[0] + pb[0]) / 2 - (box[0] + box[2]) / 2
        p.y = (pa[1] + pb[1]) / 2 - (box[1] + box[3]) / 2
        self.placed.add(ref)
        return True

    def hang(self, ref, net, near):
        """Off the pad of a part already placed on `net`, continuing away from that part's own centre."""
        for r, n in self.net_pins.get(net, []):
            if r == ref or r not in self.placed:
                continue
            q = self.parts[r]
            qx, qy = q.pad(n)
            cx, cy = self.centre(r)
            ux, uy = qx - cx, qy - cy
            if abs(ux) >= abs(uy):
                ux, uy = (1 if ux >= 0 else -1), 0
            else:
                ux, uy = 0, (1 if uy >= 0 else -1)
            p = self.parts[ref]
            self.orient(ref, near, ux, uy)
            box, _ = p.geo[p.rot]
            half = (box[2] - box[0]) / 2 if ux else (box[3] - box[1]) / 2
            p.x = qx + ux * (half + 0.45) - (box[0] + box[2]) / 2
            p.y = qy + uy * (half + 0.45) - (box[1] + box[3]) / 2
            self.placed.add(ref)
            return True
        return False

    FLIP_COST = 0.8                                 # mm: what a part's via to the back is worth against distance

    def may_flip(self, ref):
        """A small resistor, capacitor, inductor or bead on no 50 ohm net may take the back face where the front's free
        spot is further away (Prompt 13: use both sides; 2026-11-26: 155 two-pin parts had been pushed more than 5 mm
        from anything on their own nets, 26 of them more than 20 mm, on the front alone). LEDs and the like stay on top."""
        d = self.data["parts"][ref]
        p = self.parts[ref]
        return (d["npins"] == 2 and d["prefix"] in ("R", "C", "L", "FB") and d.get("pkg") in self.FLIP_PKGS and
                not p.fixed and p.side == "F" and not p.th and
                not any(n in NCL.RF_NETS for n in d["pins"].values()))

    # ---- legalizing: the nearest free spot to where the rules put each part ----
    def legalize(self):
        """Chips first (fixed parts are obstacles), then the passives in the model's order: each moves to the free
        spot nearest its target, searching outward on a 0.2 mm spiral, trying its other axis too. Returns the
        parts that found no spot within reach."""
        occ = {"F": {}, "B": {}}
        S = 2.0

        def cells(b):
            return [(gx, gy) for gx in range(int(math.floor(b[0] / S)), int(math.floor(b[2] / S)) + 1)
                    for gy in range(int(math.floor(b[1] / S)), int(math.floor(b[3] / S)) + 1)]

        bands = []
        lanes = {}                                # cell -> the via places kept clear (see below)
        hung = list(getattr(F, "HANG", {}))

        def free(p, b):
            if b[0] < F.EDGE_KEEP or b[1] < F.EDGE_KEEP or b[2] > F.L - F.EDGE_KEEP or b[3] > F.W - F.EDGE_KEEP:
                return False
            if not self.is_chip(p.ref) and p.ref not in hung:
                # A two-pin part keeps out of every fine-pitch chip's fan-out band on the top, and out of its own
                # chip's on both faces (its vias go through both). On the back it may stand in another chip's band:
                # that chip's pins keep their way out on the top and lose only a via's place. (2026-11-26: with every
                # band closed to every part on both faces, the bands of a cluster joined and its parts were thrown
                # out of it: bypass capacitors 8 to 20 mm from their pins, a feedback divider 10 mm from its
                # regulator. The hung parts are their chip's own, at its pins.)
                own = p.home[0] if p.home else None
                for owner, bb in bands:
                    if p.side == "B" and own is not None and owner != own:
                        continue
                    if overlap(b, bb, 0.0):
                        return False
            if not self.is_chip(p.ref):
                # ... and no two-pin part, hung or not, on either face, stands where a fine-pitch chip's supply or
                # signal pin puts its via (2026-11-27: on the first board routed with the bands open on the back, 17
                # nets were left in pieces, nine of them at a pin that had been given no via and was then walled in
                # on the top: the modulator's supply pin among its own drive resistors, a detector comparator's)
                for c in cells(b):
                    for lb in lanes.get(c, ()):
                        if overlap(b, lb, 0.0):
                            return False
            why = p.ref == os.environ.get("COSTASLINK_WHY") and not getattr(p, "_told", False)
            for kb in self.keep:
                if overlap(b, kb, 0.1):
                    if why:             # (COSTASLINK_WHY=ref: what refused the part its first place)
                        p._told = True
                        print("   WHY %s: the keep-out %s" % (p.ref, ["%.2f" % v for v in kb]))
                    return False
            for face in p.faces():
                for c in cells(b):
                    for ob in occ[face].get(c, ()):
                        if overlap(b, ob):
                            if why:
                                p._told = True
                                print("   WHY %s: a part's courtyard %s on %s" % (p.ref, ["%.2f" % v for v in ob], face))
                            return False
            return True

        def put(p):
            b = p.box()
            for face in p.faces():
                for c in cells(b):
                    occ[face].setdefault(c, []).append(b)

        fixed = [r for r in self.parts if self.parts[r].fixed or r == "J101"]
        for r in fixed:
            put(self.parts[r])
        def area(r):
            b = self.parts[r].box()
            return (b[2] - b[0]) * (b[3] - b[1])
        # the big chips first, so they keep their anchors and the small ones flow round them
        chips = sorted([r for r in self.order if self.is_chip(r) and r not in fixed], key=lambda r: -area(r))
        twos = [r for r in self.order if not self.is_chip(r) and r not in fixed]
        dec = [r for r in twos if getattr(self.parts[r], "dec", False)]
        # the bypass capacitors take their places first, then the hung parts, then the rest (the modulator's bypass
        # capacitors were 8 to 14 mm from its pins once its drive network had taken the room)
        def local(r):                             # a part of a net of three pads or fewer with a chip's pin on it:
            for n in self.data["parts"][r]["pins"].values():      # a feedback divider, a loop filter's part, a
                if n and n != "GND" and n not in self.supplies and len(self.net_pins.get(n, ())) <= 3 and \
                        any(self.is_chip(c) for c, _ in self.net_pins[n]):       # reference's capacitor
                    return True
            return False
        first = dec + [r for r in hung if r in twos and r not in dec]
        loc = [r for r in twos if r not in first and local(r)]
        twos = first + loc + [r for r in twos if r not in first and r not in loc]
        failed = []
        ring = []
        for k in range(1, 200):                  # spiral offsets, nearest first, out to 40 mm
            rr = 0.2 * k
            n = max(8, int(2 * math.pi * rr / 0.2))
            ring += [(rr * math.cos(2 * math.pi * i / n), rr * math.sin(2 * math.pi * i / n)) for i in range(n)]
        before = {r: (self.parts[r].x, self.parts[r].y) for r in chips}
        for r in chips + twos:
            p = self.parts[r]
            if r == twos[0] if twos else False:
                # a passive's target was worked out from its chip's anchor: where the chip has been moved, it follows
                # (2026-11-26: U1201 went 9 mm and its pull-ups stayed, 29 mm from it)
                for t in twos:
                    q = self.parts[t]
                    home = q.home[0] if q.home else None
                    if home not in before:
                        nets = [n for n in self.data["parts"][t]["pins"].values() if n and n not in self.supplies]
                        homes = [c for n in nets for c, _ in self.chip_pins(n) if c in before]
                        home = homes[0] if homes else None
                    if home is not None:
                        q.x += self.parts[home].x - before[home][0]
                        q.y += self.parts[home].y - before[home][1]
                for c in chips + fixed:                 # once the chips are down: their bands
                    q = self.parts[c]
                    if (getattr(q, "band", 0) or getattr(q, "fine", False)) and q.side == "F":
                        b = q.box()
                        if getattr(q, "band", 0):
                            bands.append((c, (b[0] - q.band, b[1] - q.band, b[2] + q.band, b[3] + q.band)))
                        for num, net in self.data["parts"][c]["pins"].items():
                            if not net or net == "GND" or net in NCL.RF_NETS or NCL.is_fast(net) or \
                                    len(self.net_pins.get(net, ())) < 2:
                                continue                # no via of its own: ground goes to the paddle, a 50 ohm or a
                            try:                        # latency net stays on the top
                                px, py = q.pad(num)
                            except KeyError:
                                continue
                            dd = {(-1, 0): px - b[0], (1, 0): b[2] - px, (0, -1): py - b[1], (0, 1): b[3] - py}
                            ux, uy = min(dd, key=dd.get)
                            if dd[(ux, uy)] > 1.0:
                                continue                # an exposed pad
                            ex, ey = px + ux * dd[(ux, uy)], py + uy * dd[(ux, uy)]
                            # from just inside the courtyard's edge to past the fan-out's second row of vias
                            lb = (min(ex - ux * 0.3, ex + ux * 1.65) if ux else px - 0.3,
                                  min(ey - uy * 0.3, ey + uy * 1.65) if uy else py - 0.3,
                                  max(ex - ux * 0.3, ex + ux * 1.65) if ux else px + 0.3,
                                  max(ey - uy * 0.3, ey + uy * 1.65) if uy else py + 0.3)
                            for cc in cells(lb):
                                lanes.setdefault(cc, []).append(lb)
                            self.__dict__.setdefault("lane_boxes", []).append((c, num, net, lb))
            x0, y0, rot0 = p.x, p.y, p.rot
            if self.to_pin(p, r, free, ring):
                put(p)
                continue
            rots = [rot0] if self.is_chip(r) else [rot0, (rot0 + 180) % 360] if False else [rot0, (rot0 + 90) % 360]
            flip = self.may_flip(r)
            back = None                                  # the back's nearest free spot: (radius, x, y, rot)
            done = False
            for dx, dy in [(0.0, 0.0)] + ring:
                rr = math.hypot(dx, dy)
                if back is not None and rr > back[0] + self.FLIP_COST:
                    p.side, p.x, p.y, p.rot = "B", back[1], back[2], back[3]
                    done = True
                    self.flipped = getattr(self, "flipped", 0) + 1
                    break
                for rot in rots:
                    p.x, p.y, p.rot = x0 + dx, y0 + dy, rot
                    if free(p, p.box()):
                        done = True
                        break
                if done:
                    break
                if flip and back is None:
                    # the same spot on the back: the back mirrors y, so the mirrored turn keeps each pad where it was
                    p.side = "B"
                    for rot in rots:
                        p.x, p.y, p.rot = x0 + dx, y0 + dy, (360 - rot) % 360
                        if free(p, p.box()):
                            back = (rr, p.x, p.y, p.rot)
                            break
                    p.side = "F"
            if not done:
                p.side, p.x, p.y, p.rot = "F", x0, y0, rot0
                failed.append(r)
            put(p)
        return failed

    def to_pin(self, p, r, free, ring):
        """A two-pin part that serves one pin of a chip goes to the free spot nearest that pin, on either face, its
        serving pad toward the pin: the search runs outward from the pin itself. (2026-11-26: the search had run
        outward from a target worked out before anything else was placed, a place in a line of the pin's other parts;
        where that was taken the part went to whatever was free near the target, not near the pin, and
        tools/pin_distance.py found 239 of 411 such parts over 4 to 6 mm on the boards routed until then.) A bypass
        capacitor prefers the back, any other part the top; the other face wins only if it is 0.8 mm nearer."""
        if self.is_chip(r) or p.th or not p.home or p.home[1] is None or p.home[0] not in self.parts:
            return False
        try:
            hx, hy = self.parts[p.home[0]].pad(p.home[1])
        except KeyError:
            return False
        pins = self.data["parts"][r]["pins"]
        hnet = self.data["parts"][p.home[0]]["pins"].get(p.home[1])
        near = "1" if pins.get("1") == hnet else "2"
        dec = getattr(p, "dec", False)
        sides = ["B", "F"] if (dec or p.side == "B") else (["F", "B"] if self.may_flip(r) else ["F"])
        best = None                                      # (cost, side, x, y, rot)
        for dx, dy in ring:
            rr = math.hypot(dx, dy)
            if rr < 0.6:
                continue
            if best is not None and rr > best[0]:
                break
            if rr > 16.0:
                break
            ux, uy = ((1 if dx >= 0 else -1), 0) if abs(dx) >= abs(dy) else (0, (1 if dy >= 0 else -1))
            for k, side in enumerate(sides):
                cost = rr + (self.FLIP_COST if k else 0.0)
                if best is not None and cost >= best[0]:
                    continue
                p.side = side
                # the pads are taken on the part's own face, so the back needs no turning over (rev B: with y turned
                # over here, 58 of 132 back-side bypass parts stood with their ground pad toward the pin; the cells
                # were mended on 2026-11-27, this path was not; tools/cell_pads.py now judges these too)
                self.orient(r, near, ux, uy)
                p.x = p.y = 0.0
                b = p.box()
                p.x = hx + dx - (b[0] + b[2]) / 2
                p.y = hy + dy - (b[1] + b[3]) / 2
                if free(p, p.box()):
                    best = (cost, side, p.x, p.y, p.rot)
        if best is None:
            return False
        _, p.side, p.x, p.y, p.rot = best
        if best[1] == "B":
            self.flipped = getattr(self, "flipped", 0) + 1
        return True

    # ---- pushing apart ----
    def resolve(self, rounds=400):
        refs = list(self.parts)
        prio = {r: (2 if self.parts[r].fixed else 1 if self.is_chip(r) else 0) for r in refs}
        for it in range(rounds):
            moved = 0
            grid = {}
            boxes = {r: self.parts[r].box() for r in refs}
            for r in refs:
                b = boxes[r]
                for gx in range(int(b[0] // 4), int(b[2] // 4) + 1):
                    for gy in range(int(b[1] // 4), int(b[3] // 4) + 1):
                        grid.setdefault((gx, gy), []).append(r)
            seen = set()
            for cell in grid.values():
                for i in range(len(cell)):
                    for j in range(i + 1, len(cell)):
                        a, b = cell[i], cell[j]
                        if (a, b) in seen:
                            continue
                        seen.add((a, b))
                        pa, pb = self.parts[a], self.parts[b]
                        if not (pa.faces() & pb.faces()):
                            continue
                        ba, bb = boxes[a], boxes[b]
                        if not overlap(ba, bb):
                            continue
                        mover, other = (a, b) if prio[a] < prio[b] else (b, a) if prio[b] < prio[a] else \
                            ((a, b) if (ba[2] - ba[0]) * (ba[3] - ba[1]) <= (bb[2] - bb[0]) * (bb[3] - bb[1]) else (b, a))
                        if prio[mover] == 2:
                            continue
                        m, o = boxes[mover], boxes[other]
                        # the smallest move that clears it, along x or y
                        cands = [(o[2] + GAP - m[0], 0), (o[0] - GAP - m[2], 0), (0, o[3] + GAP - m[1]), (0, o[1] - GAP - m[3])]
                        mx, my = min(cands, key=lambda v: abs(v[0]) + abs(v[1]))
                        step = 1.02 if it < rounds - 50 else 1.0
                        self.parts[mover].x += mx * step
                        self.parts[mover].y += my * step
                        boxes[mover] = self.parts[mover].box()
                        moved += 1
            # keep inside the board and out of the keep-outs
            for r in refs:
                p = self.parts[r]
                if p.fixed or r == "J101":
                    continue
                b = p.box()
                k = F.EDGE_KEEP
                if b[0] < k:
                    p.x += k - b[0]
                if b[2] > F.L - k:
                    p.x -= b[2] - (F.L - k)
                if b[1] < k:
                    p.y += k - b[1]
                if b[3] > F.W - k:
                    p.y -= b[3] - (F.W - k)
                for kb in self.keep:
                    b = p.box()
                    if overlap(b, kb, 0.1):
                        cands = [(kb[2] + 0.15 - b[0], 0), (kb[0] - 0.15 - b[2], 0), (0, kb[3] + 0.15 - b[1]), (0, kb[1] - 0.15 - b[3])]
                        mx, my = min(cands, key=lambda v: abs(v[0]) + abs(v[1]))
                        p.x += mx
                        p.y += my
                        moved += 1
            if not moved:
                return it
        return -1

    def overlaps(self):
        out = []
        refs = list(self.parts)
        boxes = {r: self.parts[r].box() for r in refs}
        for i, a in enumerate(refs):
            for b in refs[i + 1:]:
                if self.parts[a].faces() & self.parts[b].faces() and overlap(boxes[a], boxes[b], 0.0):
                    out.append((a, b))
        return out

    def on_keepouts(self):
        """Parts whose courtyard enters a hole's or a fiducial's keep-out: a fixed part is never moved off one, so
        a hand anchor on a hole stays there (2026-11-27: two LEDs on a mounting hole's pad through a whole route)."""
        out = []
        for r, p in self.parts.items():
            if p.d["prefix"] == "J" and p.d["npins"] > 100:
                continue                               # the FMC connector, whose own two holes these are
            b = p.box()
            for kb in getattr(self, "hard_keep", self.keep):
                # the keep-out is round (a hole's pad, a fiducial's ring): the box's nearest point to its centre
                cx, cy, rad = (kb[0] + kb[2]) / 2, (kb[1] + kb[3]) / 2, (kb[2] - kb[0]) / 2
                qx, qy = min(max(cx, b[0]), b[2]), min(max(cy, b[1]), b[3])
                if math.hypot(qx - cx, qy - cy) < rad - 1e-6:
                    out.append("%s on the keep-out at (%.1f, %.1f)" % (r, cx, cy))
                    break
        return out


# ---------------------------------------------------------------------------------------------------------------
def setup(board):
    board.SetCopperLayerCount(ST.N)
    ds = board.GetDesignSettings()
    ds.SetBoardThickness(mm(1.6))
    ds.m_MinClearance = mm(0.09)
    ds.m_HoleClearance = mm(0.2)
    ds.m_HoleToHoleMin = mm(0.25)
    ds.m_CopperEdgeClearance = mm(0.3)
    ds.m_TrackMinWidth = mm(0.1)
    ds.m_ViasMinSize = mm(0.3)
    ds.m_MinThroughDrill = mm(0.15)
    ds.m_SolderMaskMinWidth = mm(0.0)
    ds.m_SolderMaskExpansion = mm(0.0)
    # vias tented both sides: an open via beside a pad is a solder-mask bridge (DRC of build/trialE7, 30 of them)
    ds.m_TentViasFront = True
    ds.m_TentViasBack = True
    for name in ST.INNER:
        board.SetLayerType(board.GetLayerID(name), pcbnew.LT_SIGNAL)
    ds.SetAuxOrigin(P(0, F.W))                    # the drill and placement origin: the board's bottom-left corner
    ds.SetGridOrigin(P(0, F.W))
    try:
        pi = pcbnew.PAGE_INFO("A4")
        board.SetPageSettings(pi)
    except Exception:
        pass


def outline(board):
    r = 1.0
    pts = [(0, 0), (F.L, 0), (F.L, F.W), (0, F.W)]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(P(x0, y0))
        s.SetEnd(P(x1, y1))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(mm(0.1))
        board.Add(s)


def face_pins(parts):
    """Every two-pin shunt to ground that is not in a cell (the cells set their own way round), with its other pad
    within 6 mm of a chip pin on that pad's net: if its ground pad is the nearer one to that pin, turn it half round
    in place. Read from the footprints as KiCad has them: the placer's own model of a part on the back mirrors y
    where KiCad mirrors x and then turns it, so a back-side part at 0 or 180 degrees stood the other way round from
    what the placer meant (rev B: 58 of 132 bypass parts on the back; tools/cell_pads.py judges the same rule)."""
    mm = pcbnew.ToMM
    in_cells = {r for cell in F.CELLS.values() for r in cell}
    pins = {}
    for ref, p in parts.items():
        if ref.startswith("U") and len(p.d["pins"]) >= 3:
            for pad in p.fp.Pads():
                n = p.d["pins"].get(pad.GetNumber())
                if n and n != "GND":
                    pins.setdefault(n, []).append((mm(pad.GetPosition().x), mm(pad.GetPosition().y)))
    turned = 0
    for ref, p in parts.items():
        if ref in in_cells or ref[:1] not in "CR" or len(p.d["pins"]) != 2 or getattr(p, "fixed", False):
            continue
        pads = {pad.GetNumber(): pad for pad in p.fp.Pads() if pad.GetNumber()}
        nets = {k: p.d["pins"].get(k) for k in pads}
        g = [k for k, n in nets.items() if n == "GND"]
        sg = [k for k, n in nets.items() if n and n != "GND"]
        if len(g) != 1 or len(sg) != 1 or nets[sg[0]] not in pins:
            continue
        sx, sy = mm(pads[sg[0]].GetPosition().x), mm(pads[sg[0]].GetPosition().y)
        gx, gy = mm(pads[g[0]].GetPosition().x), mm(pads[g[0]].GetPosition().y)
        d, (qx, qy) = min((math.hypot(sx - x, sy - y), (x, y)) for x, y in pins[nets[sg[0]]])
        if d > 6.0:
            continue
        if d > math.hypot(gx - qx, gy - qy) + 0.05:
            p.rot = (p.rot + 180) % 360
            p.fp.SetOrientationDegrees(p.fp.GetOrientationDegrees() + 180)
            turned += 1
    return turned


def marks(board):
    """Fiducials as netless graphics (CLAUDE_PCB.md section 5): a 1 mm copper dot in a 3 mm mask opening, on both
    sides (rev B: 345 parts are assembled on the back, and the back had none; the CLAUDE_PCB.md audit)."""
    for layer, d, pts in ((pcbnew.F_Cu, 1.0, F.FIDUCIALS), (pcbnew.F_Mask, 3.0, F.FIDUCIALS),
                          (pcbnew.B_Cu, 1.0, F.FIDUCIALS_B), (pcbnew.B_Mask, 3.0, F.FIDUCIALS_B)):
        for x, y in pts:
            s = pcbnew.PCB_SHAPE(board)
            s.SetShape(pcbnew.SHAPE_T_CIRCLE)
            s.SetCenter(P(x, y))
            s.SetEnd(P(x + d / 2, y))
            s.SetFilled(True)
            s.SetLayer(layer)
            s.SetWidth(0)
            board.Add(s)


def holes(board, netinfo):
    """The FMC's four mounting holes and the overhang's three, plated and grounded (rule 3.23)."""
    out = []
    for k, (x, y) in enumerate(F.HOLES_STD + F.HOLES_OVER):
        fp = load_fp(BI.NAME + ":MountingHole_2.7mm_Pad4.6")
        fp.SetReference("H%d" % (k + 1))
        fp.SetValue("2.7 mm, grounded")
        fp.SetPosition(P(x, y))
        fp.SetExcludedFromBOM(True)
        fp.SetExcludedFromPosFiles(True)
        for pad in fp.Pads():
            pad.SetNet(netinfo["GND"])
        board.Add(fp)
        out.append((x - 3.0, y - 3.0, x + 3.0, y + 3.0))
    return out


def labels(board, parts):
    """Every external connector's name, direction and limit (gen/jack_labels.py, which finds each a place beside its
    connector, on its own face); the board's name and revision on the back, where there is room."""
    import jack_labels

    def text(s, x, y, size=1.2, rot=0, layer=pcbnew.F_SilkS):
        t = pcbnew.PCB_TEXT(board)
        t.SetText(s)
        t.SetPosition(P(x, y))
        t.SetLayer(layer)
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(size * 0.15))
        t.SetTextAngleDegrees(rot)
        if layer == pcbnew.B_SilkS:
            t.SetMirrored(True)
        board.Add(t)
    text("%s  rev %s  %s" % (BI.NAME, BI.REV, BI.DATE), F.bx(92.0), 66.8, 1.0, layer=pcbnew.B_SilkS)
    # The board's identity on the top, over the FMC connector, read along it: where there is room, the name first and
    # largest, then the designer, the date, the repository (Jason, Prompt 55; the date comes first only where room is
    # short, as on the back). That field holds no part, only the connector's vias, which may show through the ink;
    # between the connector's two locating holes (y 7.3 and 61.7).
    for s_, x_, size in ((BI.NAME, 5.0, 2.0), (BI.DESIGNER, 8.2, 1.6), (BI.DATE, 11.0, 1.3), (BI.URL, 13.5, 1.0)):
        text(s_, x_, 34.5, size, rot=90)
    # the LEDs' legend, in the row's order, on the strip between the op-amps and the edge west of the row
    text("PWR RX TX LINK SIGNAL", 43.6, F.W - 0.85, 0.8)
    for r in jack_labels.place(board, pcbnew, (0.0, 0.0, F.L, F.W)):
        if r[0] == "hidden":
            print("labels: %d reference designators give way to the jacks' labels" % r[1])
        else:
            print("labels: %-6s %s" % (r[0], r[4]))
    import pin_marks
    print("labels: " + pin_marks.silkscreen(board, pcbnew, keep_hidden=set(jack_labels.JACKS)))


def verify_jacks(parts):
    """Room for a torque wrench (Jason, Prompt 12): every SMA's centre pin at least its pitch from every other jack's;
    every vertical jack in a row of at most two, so each has an open side. (The fan's pin header, J1400, is no jack:
    its plug is pushed on, no wrench.)"""
    probs = []
    jacks = [(r, p) for r, p in parts.items() if p.d["prefix"] == "J" and r not in ("J101", "J1400")]
    for i, (a, pa) in enumerate(jacks):
        for b, pb in jacks[i + 1:]:
            vert = "Vertical" in pa.d["fp"] and "Vertical" in pb.d["fp"]
            need = F.JACK_PITCH if vert else F.EDGE_PITCH - 0.3
            # an SMA's axis is its centre pin; the DC jack's is its footprint's origin (its pins are off the axis)
            ax, ay = pa.pad("1") if "SMA" in pa.d["fp"] else (pa.x, pa.y)
            bx, by = pb.pad("1") if "SMA" in pb.d["fp"] else (pb.x, pb.y)
            d = math.hypot(ax - bx, ay - by)
            if d < need - 0.01:
                probs.append("jacks %s and %s are %.1f mm apart: a torque wrench needs %.1f" % (a, b, d, need))
    return probs


def verify_connector(fps):
    """The FMC connector's pads where the standard puts them (FMC_FACTS.md 4, via the JLCPCB-built template)."""
    probs = []
    j = fps["J101"]
    got = {p.GetNumber(): B(p.GetPosition()) for p in j.Pads() if p.GetNumber()}
    want = {"C01": F.std(5.725, 9.735), "C40": F.std(5.725, 59.265), "H01": F.std(12.075, 9.735),
            "H40": F.std(12.075, 59.265), "D01": F.std(6.995, 9.735), "G40": F.std(10.805, 59.265)}
    for n, (x, y) in want.items():
        gx, gy = got[n]
        if abs(gx - x) > 0.01 or abs(gy - y) > 0.01:
            probs.append("J101 pad %s at (%.3f, %.3f), the standard puts it at (%.3f, %.3f)" % (n, gx, gy, x, y))
    if j.GetLayer() != pcbnew.B_Cu:
        probs.append("J101 is not on the back face")
    return probs


def main():
    t0 = time.time()
    args = sys.argv[1:]
    data = json.load(open(INPUT))
    board = pcbnew.CreateEmptyBoard()
    setup(board)
    outline(board)
    marks(board)
    netinfo = {}
    nets = sorted({n for d in data["parts"].values() for n in d["pins"].values() if n})
    for name in nets:
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        netinfo[name] = ni
    keep = holes(board, netinfo)
    parts, fps = {}, {}
    for ref, d in sorted(data["parts"].items()):
        if not d["fp"]:
            raise SystemExit("board: %s has no footprint" % ref)
        fp = load_fp(d["fp"])
        fp.SetReference(ref)
        fp.SetValue(d["value"])
        if d["dnp"]:
            fp.SetDNP(True)
            fp.SetExcludedFromPosFiles(True)
            fp.SetExcludedFromBOM(True)
        parts[ref] = Part(ref, d, fp)
        fps[ref] = fp
    pl = Placer(data, parts)
    pl.keep = keep + [(x - 1.6, y - 1.6, x + 1.6, y + 1.6) for x, y in F.FIDUCIALS + F.FIDUCIALS_B] + F.KEEP
    pl.anchor()
    print("placer: %d parts laid in the RF chains" % pl.chains())
    print("placer: %d parts placed by hand in their chips' cells" % pl.cells())
    # the holes and the fiducials: what on_keepouts() tests (not the connector's own area, nor the corridors)
    pl.hard_keep = keep + [(x - 1.6, y - 1.6, x + 1.6, y + 1.6) for x, y in F.FIDUCIALS + F.FIDUCIALS_B]
    cor = rf_corridors(pl)
    pl.keep += cor
    print("placer: %d corridors kept for the 50 ohm lines between fixed parts" % len(cor))
    # The annealing of the chips' places is off unless asked for (COSTASLINK_SA=1): every board routed since
    # 2026-11-27 03:08, the shipped one among them, was placed without it, and until 2026-11-27 that setting lived
    # only in the trial log (build/, not in git): the generator run plain placed 334 parts elsewhere.
    if os.environ.get("COSTASLINK_SA", "0") == "1":
        import chip_place
        chip_place.anneal(pl, moves=int(os.environ.get("COSTASLINK_SA_MOVES", "90000")))
    pl.two_pins()
    failed = pl.legalize()
    left = pl.overlaps()
    # a chip the placer moved off the floorplan's anchor: the anchor did not fit, and where the chip went was nobody's
    # decision (2026-11-27: the I2C buffer, anchored between two jacks 0.5 mm narrower than its pads, had been dropped
    # 3.8 mm into the trigger drivers' row for days)
    in_chain = {st[1] for ch in F.CHAINS.values() for st in ch["items"]
                if st and st[0] in ("s", "p", "c")}                    # an RF chain's parts are laid from its start
    moved = sorted(((math.hypot(parts[r].x - a[0], parts[r].y - a[1]), r) for r, a in F.A.items()
                    if r in parts and r not in in_chain and math.hypot(parts[r].x - a[0], parts[r].y - a[1]) > 0.3),
                   reverse=True)
    if moved:
        print("placer: %d anchored parts moved off their anchors: %s" % (
            len(moved), " ".join("%s %.1f mm" % (r, dd) for dd, r in moved[:30])))
    # an anchor is a decision: one moved far means another part took its place, and the route that follows is of a
    # board nobody chose (rev B, 2026-12-01: a comment at the end of a floorplan line hid two anchors, and the chips
    # they placed pushed U932 12.6 mm into a regulator's pins; MISO_M ended two routes in pieces before it was seen)
    far = [(dd, r) for dd, r in moved if dd > 5.0]
    if far and "--place" not in sys.argv and os.environ.get("COSTASLINK_OVERLAPS_OK") != "1":
        raise SystemExit("board: %d anchored parts more than 5 mm off their anchors (%s): not routed"
                         % (len(far), " ".join("%s %.1f mm" % (r, dd) for dd, r in far)))
    print("placer: %d two-pin parts moved to the back where the front's free spot was further" % getattr(pl, "flipped", 0))
    print("placer: %d parts; %d found no free spot within 24 mm%s; %d overlaps left%s" % (
        len(parts), len(failed), (" (" + " ".join(failed[:20]) + ")") if failed else "", len(left),
        (": " + " ".join("%s/%s" % ab for ab in left[:30])) if left else ""))
    # a chip (on either face: a via goes through both) standing where another chip's pin puts its via. The legalizer
    # keeps two-pin parts out of these places and moves no anchored chip for them (2026-11-27: a clock driver anchored
    # below its source stood in the I2C expander's rows, four of that chip's pins got no via, and only the list of
    # pins without one showed it, after the planned copper was laid)
    in_lane = {}
    for (c, num, net, lb) in getattr(pl, "lane_boxes", []):
        for r, q in parts.items():
            if r == c or not pl.is_chip(r) or q.d["prefix"] in ("J", "T"):
                continue
            if overlap(q.box(), lb, 0.0):
                in_lane.setdefault((r, c), []).append(num)
    if in_lane:
        print("placer: %d chips stand where another chip's pins put their vias: %s" % (
            len(in_lane), "; ".join("%s in %s's (pins %s)" % (r, c, " ".join(sorted(set(nn), key=lambda t: (len(t), t))))
                                    for (r, c), nn in sorted(in_lane.items()))))
    on_keep = pl.on_keepouts()
    if on_keep:
        print("placer: %d parts on a hole or a fiducial: %s" % (len(on_keep), "; ".join(on_keep[:20])))
    if (left or on_keep) and "--place" not in args and os.environ.get("COSTASLINK_OVERLAPS_OK") != "1":
        raise SystemExit("board: %d courtyards overlap and %d parts stand on a hole or fiducial: not routed "
                         "(COSTASLINK_OVERLAPS_OK=1 routes it all the same)" % (len(left), len(on_keep)))
    missing_pads = []
    for ref, p in parts.items():
        fp = p.fp
        board.Add(fp)
        fp.SetPosition(P(p.x, p.y))
        if p.side == "B":
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(p.rot)
        for pad in fp.Pads():
            num = pad.GetNumber()
            if not num:
                continue
            net = p.d["pins"].get(num)
            if num not in p.d["pins"]:
                missing_pads.append("%s.%s" % (ref, num))
            if net:
                pad.SetNet(netinfo[net])
    for ref, p in parts.items():                   # the model's pins that no pad carries
        have = {pad.GetNumber() for pad in p.fp.Pads()}
        for num in p.d["pins"]:
            if num not in have:
                missing_pads.append("%s.%s (model only)" % (ref, num))
    if missing_pads:
        print("   PADS WITHOUT A PIN OR PINS WITHOUT A PAD: " + " ".join(missing_pads[:40]))
    print("placer: %d shunts to ground turned to face their pins, read on the written board" % face_pins(parts))
    # every through-hole SMA's centre pin without its rings on the inner layers (CLAUDE_PCB.md section 14: the stock
    # pad carries its full ring on every layer; tools/launch_check.py found them in the gerbers of build/trialE7)
    for ref, p in parts.items():
        fpid = p.fp.GetFPIDAsString()
        if "SMA" in fpid and "EndLaunch" not in fpid and "D_SMA" not in fpid:
            for pad in p.fp.Pads():
                if pad.GetNumber() == "1" and pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
                    pad.Padstack().SetUnconnectedLayerMode(pcbnew.UNCONNECTED_LAYER_MODE_REMOVE_EXCEPT_START_AND_END)
    # Samtec's stencil for the FMC connector: 0.89 mm apertures on its 0.64 mm pads (FMC_FACTS.md 5; PLAN.md 3.2)
    for pad in fps["J101"].Pads():
        if pad.GetNumber():
            pad.SetLocalSolderPasteMargin(mm((0.89 - 0.64) / 2))
    labels(board, parts)
    probs = verify_connector(fps) + verify_jacks(parts)
    for pr in probs:
        print("   PLACEMENT: " + pr)
    os.makedirs(os.path.dirname(OUT_PCB), exist_ok=True)
    board.Save(OUT_PCB)
    if probs:
        raise SystemExit("board: the connector or a jack is not where it must be")
    json.dump({r: dict(x=p.x, y=p.y, rot=p.rot, side=p.side, home=p.home) for r, p in parts.items()},
              open(os.path.join(os.path.dirname(OUT_PCB) if os.environ.get("COSTASLINK_OUT") else os.path.join(ROOT, "build"),
                                "placement.json"), "w"), indent=0)
    if "--place" not in args:
        import copper
        import tidy
        copper.build(board, fps, data)
        if os.environ.get("COSTASLINK_PLANNED") or os.environ.get("COSTASLINK_FASTONLY") == "1" \
                or os.environ.get("COSTASLINK_STOP_AT"):
            board.Save(OUT_PCB)
            print("board: planned copper saved for tools/freeroute.py -> %s" % os.path.relpath(OUT_PCB, ROOT))
            return 0
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        j, r = tidy.tidy(board)
        print("tidy: %d near misses joined, %d dead stubs and vias removed" % (j, r))
        if j or r:
            pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        # a ground via in every island of a ground fill that holds a ground pad and no via (2026-11-27: three such
        # on build/trialX5, DRC's "unconnected" between two ground zones; the pass was in tidy.py and never called)
        ns = tidy.stitch_islands(board)
        if ns:
            print("tidy: %d ground vias in fill islands that had a pad and no via" % ns)
            pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        # ground vias in every chip's paddle that has fewer than four, where they clear every other net (2026-12-08:
        # the PA's paddle had none; tools/post_fixups.py does the same to a board routed before this)
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import paddle_vias
        npv = paddle_vias.add(board, log=lambda s: None)
        if npv:
            print("tidy: %d ground vias added in paddles (tools/paddle_vias.py)" % npv)
            pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        board.Save(OUT_PCB)
    print("board: %d footprints -> %s (%.0f s)" % (len(parts), os.path.relpath(OUT_PCB, ROOT), time.time() - t0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
