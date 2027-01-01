#!/usr/bin/env python3
"""S2: the 12 V draw with every part at its data sheet's maximum supply current, against the FMC's 1 A.

    python3 sim/budget_max.py

The circuit model (gen/build_model.py) carries typical currents. Each part's current is scaled by its own sheet's
maximum over typical (MAXIMUM below; a part not listed by DEFAULT, and the model's pending loads too), and the rails
are summed up through the regulators by the model's own tree (a linear regulator passes its current, a buck its
power over its efficiency). Read 2026-12-08 from datasheets/txt.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))

# value -> (maximum / typical, where it was read)
MAXIMUM = {
    "MAX2871": (200 / 165.0, "both outputs on: 165 typ, 200 max"),
    "TLV3801": (26.6 / 20.0, "per comparator, -40 to +125 C: 20 typ, 26.6 max"),
    "ADL5375-05": (203 / 194.0, "194 typ, 203 max"),
    "PMA3-83LN+": (94 / 77.0, "77 typ, 94 max"),
    "PMA3-83MP+": (175 / 144.0, "144 typ, 175 max"),
    "ADL5380": (1.10, "no maximum published: 10 % assumed"),
    "THS4541": (11 / 10.1, "10.1 typ, 11 max"),
    "CDCLVD1204": (58 / 40.0, "at 100 MHz: 40 typ, 58 max"),
    "AD9251-80": (72.9 / 69.0, "AVDD at 80 MSPS: 69.0 typ, 72.9 max"),
    # rev C's parts, read 2026-12-28 (sim/circuit/power_heat.py, from datasheets/revC and datasheets/txt)
    "Si549": (121 / 83.0, "LVDS: 83 typ, 121 max"),
    "TPS7A9401": (22 / 15.0, "its own current: 15 typ, 22 max"),
    "NB7L1008": (269 / 219.0, "219 typ, 269 max, with both loaded pairs"),
    "OPA2388": (2.6 / 1.9, "per amplifier: 1.9 typ, 2.6 max"),
    "LMK1D1204": (72 / 60.0, "60 typ, 72 max"),
}
DEFAULT = 1.25
LIMIT = 1000.0


def main():
    import build_model
    c = build_model.build()
    typ = c.tree(build_model.PENDING_LOADS)["12V_BUS"]["total"]
    # without a fan on the header (J1400): its rail's estimate taken out (Prompt 63)
    bare = {r: v for r, v in build_model.PENDING_LOADS.items() if r != "FAN_12V"}
    typ0 = c.tree(bare)["12V_BUS"]["total"]
    seen = {}
    for inst in c.parts.values():
        t = inst.type
        if id(t) in seen or not t.current:
            continue
        k = MAXIMUM.get(inst.value, (DEFAULT, ""))[0]
        seen[id(t)] = dict(t.current)
        for s in t.current:
            t.current[s] = t.current[s] * k if t.current[s] else t.current[s]
    pend = {r: [(w, ma * DEFAULT) for w, ma in v] for r, v in build_model.PENDING_LOADS.items()}
    mx0 = c.tree({r: [(w, ma * DEFAULT) for w, ma in v] for r, v in bare.items()})["12V_BUS"]["total"]
    tree = c.tree(pend)
    mx = tree["12V_BUS"]["total"]
    print("12 V, no fan: %.0f mA typical, %.0f mA with every part at its maximum" % (typ0, mx0))
    print("12 V: %.0f mA typical, %.0f mA with every part at its maximum (the FMC's limit %d mA)" % (typ, mx, LIMIT))
    for rail in ("8V0_PA", "5V5_SW", "3V8_SW", "5V0_RX", "5V0_TX", "3V3_PLL_RX", "3V3_PLL_TX", "3V3_CMP"):
        if rail in tree:
            print("   %-11s %6.0f mA" % (rail, tree[rail]["total"]))
    print("budget_max: %s" % ("within the FMC's 1 A" if mx <= LIMIT else "OVER the FMC's 1 A by %.0f mA: the DC jack" % (mx - LIMIT)))


if __name__ == "__main__":
    main()
