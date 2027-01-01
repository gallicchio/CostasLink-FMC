#!/usr/bin/env python3
"""Assemble the model, check it in every state of the board, and write what comes from it.

    python3 gen/build_model.py

Writes build/model.json, build/model.net (KiCad's netlist format) and docs/MODEL_CHECKS.md. Exits 1 on an error.
"""
import collections
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import blocks2  # noqa: E402
import blocks                                                           # noqa: E402
import model                                                            # noqa: E402

# The states of the board each rule is checked in (docs/METHOD.md 2.2).
STATES = [
    dict(name="ZCU102, VADJ 1.8 V", set={"VADJ": (1.71, 1.89)}, off=("12V_JACK",)),
    dict(name="ZC706 or ZedBoard, VADJ 2.5 V", set={"VADJ": (2.375, 2.625)}, off=("12V_JACK",)),
    dict(name="ZCU102 with a blank EEPROM: VADJ off", off=("VADJ", "12V_JACK")),
    dict(name="the auxiliary 3.3 V alone", off=("VADJ", "12P0V", "3P3V", "12V_JACK")),
    # the jack may bring 15 V and 5 % more; the bus is then the jack less its diode
    dict(name="on the jack, no carrier", off=("VADJ", "12P0V", "3P3V", "3P3VAUX"), on=("12V_BUS",),
         set={"12V_BUS": (9.4, 15.75)}),
    dict(name="ZCU102 with the jack powered too", set={"VADJ": (1.71, 1.89), "12V_BUS": (9.4, 15.75)}),
    # the wrong supply in the jack: its eFuse stays off, and the carrier feeds the bus
    dict(name="a 20 V laptop supply in the jack", set={"VADJ": (1.71, 1.89), "12V_JACK": (20.0, 20.0)}),
    # power-up: the TPS7A20s' 3.3 and 1.8 V are up in about a millisecond, the TPS7A94s' 5 V rails take some 11 ms
    # (5.1 V x 4.7 uF / (0.15 + 2.1 mA), tps7a94.txt equation 3): for that while, 3.3 V parts drive 5 V parts
    # that are not up yet. The FPGA is not configured that early (it takes hundreds of ms after the carrier's power):
    # its pins float, and the nets that must rest low do (the rest-low rule proves it in every state)
    dict(name="power-up, the 5 V regulators still rising", set={"VADJ": (1.71, 1.89)},
         off=("12V_JACK", "5V0_A", "5V0_RX", "5V0_TX"), configured=False),
    # rev C: as the board wakes, and as it stands during position verification: the station clock and the tone unpowered
    dict(name="ZCU102, station clock and tone off", set={"VADJ": (1.71, 1.89)}, off=("12V_JACK", "3V3_ST", "3V3_TONE")),
    dict(name="ZCU102, VADJ off, station clock and tone off", off=("VADJ", "12V_JACK", "3V3_ST", "3V3_TONE")),
]


# Loads of blocks that are not in the model yet, so that the power tree means something now (typical mA, from
# the data sheets: docs/DESIGN_NOTES.md section 10). Each line goes when its block is modelled.
# Every block is in the model, and its loads come from the parts' own figures; these are the currents the
# definitions do not give (estimates, each with its reason)
PENDING_LOADS = {
    # counted from the netlist on 2026-12-28: U1000, U1010, U1020, U1040, U1050, U1060 and U650; U1001, U1021, U1041,
    # U1061 and U652. Until then this said four and two, left from before the inputs grew to six and REF IN's
    # comparator moved to this rail (found by sim/circuit/power_heat.py)
    "N2V5": [("seven TLV3801 on -2.5 V: their supply current returns through VEE (20 mA each, est from VCC)", 140),
             ("five OPA2388 on -2.5 V (two amplifiers of 1.9 mA each)", 19)],
    "3V3_PLL_RX": [("the MAX2871's supply pins other than VCC_VCO (est; rev A's rail carried about 175 mA)", 50)],
    "3V3_PLL_TX": [("the MAX2871's supply pins other than VCC_VCO (est; rev A's rail carried about 175 mA)", 50)],
    "5V0_A": [("the two arms into the fast ADC's dividers: four legs of 2.4 V over 324 ohm", 30)],
    "3V3_D": [("seven LEDs at about 1.3 mA (yellow-green, 2.0 V, through 1 k)", 9)],
    "FAN_12V": [("a 60 to 80 mm 12 V fan (est: the quiet ones draw 0.05 to 0.1 A)", 80)],
}
FMC_12V_MA = 1000          # docs/research/FMC_FACTS.md section 2


def build():
    c = model.Circuit("CostasLink-FMC")
    blocks.rails(c)
    blocks.fmc(c)
    blocks.power(c)
    blocks.power2(c)
    blocks.power3(c)
    blocks.io(c)
    for blk in blocks2.ALL:
        blk(c)
    return c


def main():
    c = build()
    found = c.check(STATES)
    tree = c.tree(PENDING_LOADS)                 # adds a finding for each regulator over its rating
    if tree["12P0V"]["total"] > FMC_12V_MA:
        c.say("note", "FMC 12 V", "the module draws %.0f mA from the 12 V bus by typical figures: over the FMC's %d mA, "
              "so full power needs the jack" % (tree["12P0V"]["total"], FMC_12V_MA))
    found = c.findings
    waiting = [f for f in found if f[0] == "waiting" or (f[1] == "one-pin net" and " reaches only J101 " in f[2])]
    found = [f for f in found if f not in waiting]
    errors = [f for f in found if f[0] == "error"]
    notes = [f for f in found if f[0] != "error"]
    os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
    c.dump(os.path.join(ROOT, "build", "model.json"))
    c.netlist_kicad(os.path.join(ROOT, "build", "model.net"))

    import arrays                                                               # counted as on the board: an array of four resistors is one part
    n_parts = len(arrays.fold(c.parts))
    by_block = collections.Counter(c.parts[r].block for r in c.parts if r not in arrays.AT)
    by_block.update(c.parts[ms[0]].block for ms in arrays.F.ARRAYS.values())
    by_block = collections.OrderedDict((b, by_block[b]) for b in collections.OrderedDict((i.block, 1) for i in c.parts.values()))
    L = ["# The model's checks", "",
         "Generated by `gen/build_model.py`; do not edit. docs/METHOD.md section 2.2 says what is checked.", "",
         "%d parts, %d nets. Blocks: %s." % (n_parts, len([n for n in c.nets if c.nets[n]]),
                                             ", ".join("%s %d" % kv for kv in by_block.items())), "",
         "States checked: " + "; ".join(s["name"] for s in STATES) + ".", "",
         "## Errors", ""]
    L += ["| rule | what |", "|---|---|"] + ["| %s | %s |" % (r, t) for _, r, t in errors] if errors else ["None."]
    L += ["", "## Waiting", "",
          "%d nets end on one pin because the block that takes them is not in the model yet (connector signals, and "
          "lines a block has declared as leaving it)." % len(waiting), "",
          "| net | to come |", "|---|---|"] + ["| %s | %s |" % tuple((t.split(" reaches only ")[0], t.split("to come: ")[-1]
                                                                   if "to come: " in t else "its sheet")) for _, r, t in waiting] + [
          "", "## Notes", ""]
    L += ["| rule | what |", "|---|---|"] + ["| %s | %s |" % (r, t) for _, r, t in notes] if notes else ["None."]
    L += ["", "## The power tree", "",
          "Typical currents in mA, from the parts' data sheets; a rail's total is what its own parts draw plus what "
          "the rails made from it draw from it (a buck converter at its efficiency). Loads in italics are blocks not "
          "yet in the model.", "", "| rail | made by | volts | its own parts | feeds | total | rated |", "|---|---|---|---|---|---|---|"]
    pend = {k: sum(m for _, m in v) for k, v in PENDING_LOADS.items()}
    for rail, t in tree.items():
        g = c.regs.get(rail, {})
        r = c.rails[rail]
        if not t["total"] and not g:
            continue
        own = "%.0f" % t["own"] + (" (*%d pending*)" % pend[rail] if rail in pend else "")
        L.append("| %s | %s | %.2f to %.2f | %s | %s | **%.0f** | %s |" % (
            rail, g.get("ref", "the carrier"), r.lo, r.hi, own,
            ", ".join("%s %.0f" % f for f in t["feeds"]) or "", t["total"], "%d" % g["imax"] if g.get("imax") else ""))
    watts = sum(t["total"] * c.rails[r].nom / 1000.0 for r, t in tree.items() if r in ("12P0V",))
    L += ["", "From the 12 V bus: %.0f mA, %.1f W, against the FMC's %d mA and the standard's 10 W for a module."
          % (tree["12P0V"]["total"], watts, FMC_12V_MA), ""]
    open(os.path.join(ROOT, "docs", "MODEL_CHECKS.md"), "w").write("\n".join(L))
    print("12 V: %.0f mA, %.1f W" % (tree["12P0V"]["total"], watts))
    print("%d parts, %d nets; %d errors, %d waiting for their sheets, %d notes" % (
        n_parts, len([n for n in c.nets if c.nets[n]]), len(errors), len(waiting), len(notes)))
    for _, r, t in errors:
        print("ERROR  %-22s %s" % (r, t))
    for _, r, t in notes:
        print("note   %-22s %s" % (r, t))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
