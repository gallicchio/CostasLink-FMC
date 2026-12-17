#!/usr/bin/env python3
"""Dump power pins, jack nets, DNP caps and non-FMC pair walks from the model."""
import os
import sys
import json
import re

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "project")
sys.path.insert(0, os.path.join(ROOT, "gen"))
import build_model as BM  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "audit_model.txt")

PWR_NAME = re.compile(
    r"(VCC|VDD|VEE|VSS|AVDD|DVDD|DRVDD|VIO|VREF|VBIAS|BIAS|VPOS|VNEG|VIN|PVIN|SW|FB|NR|EN|UVLO|PG|PGOOD|PAD|EP|GND|VOUT|OUT)",
    re.I,
)


def main():
    c = BM.build()
    lines = []
    w = lines.append

    w("=== RAILS ===")
    for name, r in c.rails.items():
        w("%-16s nom=%s lo=%s hi=%s parent=%s src=%s" % (name, r.nom, r.lo, r.hi, r.parent, r.source))

    w("\n=== IC POWER-ISH PINS ===")
    n_ic = 0
    missing_kind = []
    for ref, inst in sorted(c.parts.items(), key=lambda kv: (len(kv[0]), kv[0])):
        pins = inst.type.pins
        if len(pins) <= 2 and not ref.startswith("U"):
            continue
        if not ref.startswith("U") and not ref.startswith("J"):
            continue
        n_ic += 1
        val = getattr(inst.type, "value", "")
        w("\n%s  %s  mpn=%s  pins=%d" % (ref, val, getattr(inst.type, "mpn", ""), len(pins)))
        for p in pins:
            net = inst.net.get(p.num)
            interesting = p.kind in ("pwr", "gnd") or (p.name and PWR_NAME.search(p.name) and p.kind not in ("ana", "in", "out", "io", "lvds_in", "lvds_out", "cmos_in", "cmos_out"))
            # always list pwr/gnd and any pin whose name looks like a supply but kind is not pwr
            name_hit = bool(p.name and re.search(r"VCC|VDD|VEE|VSS|AVDD|DVDD|DRVDD|VIO|VREF|BIAS|VPOS|VNEG|PVIN|VIN|VOUT|PAD|EP|NR/SS|NRSS", p.name, re.I))
            if p.kind in ("pwr", "gnd") or name_hit or p.num in ("EP", "0", "PAD"):
                rail = c.rails.get(net)
                rng = ""
                if rail:
                    rng = " rail %.3f..%.3f nom %.3f" % (rail.lo, rail.hi, rail.nom)
                w("  pin %-4s %-16s kind=%-8s net=%s%s" % (p.num, p.name, p.kind, net, rng))
                if name_hit and p.kind not in ("pwr", "gnd", "nc") and "OUT" not in (p.name or "").upper():
                    missing_kind.append((ref, p.num, p.name, p.kind, net))

    w("\n=== NAME LOOKS LIKE SUPPLY BUT KIND IS NOT pwr/gnd ===")
    for row in missing_kind:
        w("  %s" % (row,))

    w("\n=== JACKS ===")
    for ref, inst in sorted(c.parts.items()):
        if not ref.startswith("J"):
            continue
        w("%s %s mpn=%s" % (ref, getattr(inst.type, "value", ""), getattr(inst.type, "mpn", "")))
        for p in inst.type.pins:
            w("  pin %s %s -> %s" % (p.num, p.name, inst.net.get(p.num)))

    w("\n=== DNP TWO-PIN PARTS ===")
    for ref, inst in sorted(c.parts.items()):
        dnp = getattr(inst, "dnp", None)
        if dnp is None:
            dnp = getattr(inst, "flags", None)
        # try common attributes
        if getattr(inst, "fitted", True) is False or getattr(inst, "dnp", False):
            nets = [(p.num, p.name, inst.net.get(p.num)) for p in inst.type.pins]
            w("%s fitted=%s dnp=%s %s" % (ref, getattr(inst, "fitted", "?"), getattr(inst, "dnp", "?"), nets))

    # also search parts whose value is the DNP caps by ref
    w("\n=== NAMED DNP REFS ===")
    for ref in ("C775", "C860", "C861", "C862", "C870", "C871", "C872"):
        inst = c.parts.get(ref)
        if not inst:
            w("%s NOT IN MODEL" % ref)
            continue
        w("%s value=%s attrs=%s" % (ref, getattr(inst.type, "value", ""), [a for a in dir(inst) if not a.startswith("_")]))
        for p in inst.type.pins:
            w("  pin %s -> %s" % (p.num, inst.net.get(p.num)))

    text = "\n".join(lines) + "\n"
    open(OUT, "w").write(text)
    print("wrote", OUT, "lines", len(lines), "ics", n_ic)


if __name__ == "__main__":
    main()
