#!/usr/bin/env python3
"""Every differential pair on the FMC connector, followed from the connector's pins through its series parts to the
chip pins it reaches: which pin each leg lands on, and FAIL where a P leg lands on a negative pin (or N on a positive)
that is not one of the board's documented swaps.

    python3 tools/pair_polarity.py

From the model (gen/build_model.py), not the board: tools/parity_check.py holds the board to the schematic and the
schematic to the model. A two-pin part passes a leg through; a 4-resistor array (RN) joins pin n to pin 9 - n.
(~/OpticsPCBs/CLAUDE_PCB.md: "every pair's polarity, connector to chip, through series parts"; DESIGN_NOTES.md 19.2
row 12.)

The documented swaps:
  - the comparators (TLV3801): the signal is on IN- and the threshold on IN+, so OUT- is high when the signal is above
    the threshold, and OUT- goes to the pair's P pin (gen/blocks2.py comparators(), Prompt 41; DESIGN_NOTES.md 18.3).
  - GBTCLK (rev C): the legs change names at C1524 and C1525, because the buffer's pin order is the mirror of the connector's and
    a crossing would cost four vias. The carrier sees the 250 MHz inverted, 2 ns, a constant (docs/REVC_PLAN.md section 7).
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "gen"))
import build_model as BM                                                # noqa: E402

CONNECTOR = "J101"
# chip type -> the pin a pair's P leg is meant to reach, where it is not the chip's positive pin
SWAPS = {"TLV3801": ("OUT-", "OUT+")}
TURNED = {"GBTCLK"}                      # pairs whose two legs both land on the other pin, on purpose


def main():
    c = BM.build()

    def pname(ref, num):
        return next((p.name for p in c.parts[ref].type.pins if p.num == str(num)), "?")

    where = {}
    for n, nodes in c.nets.items():
        for r, p in nodes:
            where[(r, str(p))] = n

    def walk(net, seen):
        """the chip pins a leg reaches: those on its own net if any, else through its series parts. A net that reaches
        a chip pin ends the walk there: past it, a two-pin part is not in series but in feedback (D+2's hysteresis
        resistors, OUT+ to IN+ at each input comparator, Prompt 84, which led the walk to the comparator's input and
        its threshold amplifier: 2026-12-16)"""
        out, series = [], []
        for ref, pin in c.nets.get(net, []):
            if ref == CONNECTOR:
                continue
            pins = c.parts[ref].type.pins
            if ref.startswith("RN") or len(pins) == 2:
                series.append((ref, pin, pins))
            else:
                out.append((ref, pname(ref, pin), getattr(c.parts[ref].type, "value", "")))
        if out:
            return out
        for ref, pin, pins in series:
            q = str(9 - int(pin)) if ref.startswith("RN") else next(p.num for p in pins if p.num != str(pin))
            nn = where.get((ref, q))
            if nn and nn not in seen and nn != "GND" and nn not in c.rails:
                seen.add(nn)
                out += walk(nn, seen)
        return out

    def sign(name):
        if re.search(r"(\+|P\d*$|^IN\+|POS)", name) and not re.search(r"-", name):
            return +1
        if re.search(r"(-|N\d*$|NEG)", name):
            return -1
        return 0

    bases = sorted({n[:-2] for n, nodes in c.nets.items() if re.search(r"_[PN]$", n) and any(r == CONNECTOR for r, _ in nodes)})
    bad = 0
    for b in bases:
        if b + "_P" not in c.nets:
            print("     %-9s single-ended: only its N pin has a net (%s), held at the module (docs/INTERFACES.md)" % (b, b + "_N"))
            continue
        P, N = walk(b + "_P", {b + "_P"}), walk(b + "_N", {b + "_N"})
        if not P or not N:
            print("     %-9s one leg reaches no chip (P: %s, N: %s)" % (b, len(P), len(N)))
            continue
        wrong = []
        for (r, name, val), want in [(x, +1) for x in P] + [(x, -1) for x in N]:
            sw = SWAPS.get(val)
            if sw:
                ok = name == (sw[0] if want > 0 else sw[1])
            else:
                s_ = sign(name)
                ok = s_ == 0 or s_ == (-want if b in TURNED else want)
            if not ok:
                wrong.append("%s.%s" % (r, name))
        bad += bool(wrong)
        print("%s %-9s P -> %-30s N -> %-30s%s" % ("FAIL" if wrong else "    ", b,
                                                   " ".join(sorted({"%s.%s" % (r, n) for r, n, v in P}))[:30],
                                                   " ".join(sorted({"%s.%s" % (r, n) for r, n, v in N}))[:30],
                                                   ("  wrong: " + " ".join(wrong)) if wrong else ""))
    print("pair_polarity: %d pairs on %s followed to their chips; %d with a leg on the wrong pin" % (len(bases), CONNECTOR, bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
