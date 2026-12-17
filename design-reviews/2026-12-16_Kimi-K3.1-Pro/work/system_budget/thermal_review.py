#!/usr/bin/env python3
"""Independent driver for the supplied plate estimate; no design files are written.

Corrects the 168 mm outline, includes the six switching output drivers, scales currents
with sim/budget_max.py's assumptions, and uses a 15 V jack / 1.4 W PA stress case.
The result is still an estimate, not a thermal certification.
"""
import collections
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "project"))
sys.path.insert(0, os.path.join(ROOT, "sim"))
sys.path.insert(0, os.path.join(ROOT, "gen"))
sys.path.insert(0, os.path.join(ROOT, "mfg"))
import thermal as th
import build_model
import budget_max


def scaled_dissipation(jack=15.0, pa=1.4, output_internal_ma=50.0, output_duty=0.5):
    c = build_model.build()
    seen = {}
    for inst in c.parts.values():
        t = inst.type
        if id(t) in seen or not t.current:
            continue
        k = budget_max.MAXIMUM.get(inst.value, (budget_max.DEFAULT, ""))[0]
        seen[id(t)] = True
        for s in t.current:
            t.current[s] = t.current[s] * k if t.current[s] else t.current[s]
    # At 8.4 V the specified voltage coefficient adds 8 mA to the 175 mA table maximum.
    c.parts["U770"].type.current["RF-OUT & VDD"] = 183.0
    load_ma = 4.98 / (50.0 + 2.0 + 0.52) * 1000.0
    per_output_ma = output_internal_ma + output_duty * load_ma
    pend = {r: [(w, ma * budget_max.DEFAULT) for w, ma in v]
            for r, v in build_model.PENDING_LOADS.items()}
    pend["5V0_OUT"] = [("six drivers, 30 MHz estimate plus 50-ohm load", 6 * per_output_ma)]
    tree = c.tree(pend)
    made = {(g["ref"], g["pin"]) for g in c.regs.values()} | c.also_made
    P = collections.defaultdict(float)
    for inst in c.parts.values():
        if inst.dnp:
            continue
        for sname, ma in inst.type.current.items():
            if (inst.ref, sname) in made or not ma:
                continue
            net = inst.net[inst.type.by_name[sname][0].num]
            v = th.volts(c, net)
            if v:
                P[inst.ref] += v * ma / 1000.0
    vin = {}
    for rail, g in c.regs.items():
        vin[rail] = jack if g["parent"] == "12V_BUS" else (
            c.rails[g["parent"]].nom if g["parent"] in c.rails else None)
    inductor = {"5V5_SW": "L320", "3V8_SW": "L330"}
    for rail, g in c.regs.items():
        i = tree.get(rail, {}).get("total", 0.0) / 1000.0
        vo = abs(c.rails[rail].nom)
        if g["kind"] == "ldo":
            P[g["ref"]] += max(0.0, (vin[rail] or vo) - vo) * i
        elif g["kind"] in ("buck", "inverter"):
            loss = vo * i * (1.0 / g["eff"] - 1.0)
            if rail in inductor:
                P[g["ref"]] += 0.75 * loss
                P[inductor[rail]] += 0.25 * loss
            else:
                P[g["ref"]] += loss
        elif g["kind"] == "switch":
            P[g["ref"]] += g["dropout"] * i
    P["U770"] = pa
    # Supply power minus power delivered to the 50-ohm cables and series resistors.
    for k in range(6):
        ref = "U%d" % (1101 + 10 * k)
        P[ref] = 5.0 * output_internal_ma / 1000.0 + (load_ma / 1000.0) ** 2 * 0.52 * output_duty
    return dict(P), tree, per_output_ma


def run(P, parts, case, ta):
    T, films = th.solve(P, parts, case, ta)
    rows = []
    for ref, what, w, nv, tb, tj, tjmax, tbmax in th.junctions(T, P, parts):
        rows.append(dict(ref=ref, power_w=w, board_or_lead_c=tb, junction_c=tj,
                         tj_limit=tjmax, board_limit=tbmax))
    # Output drivers are absent from the supplied THETA dictionary.
    for k in range(6):
        ref = "U%d" % (1101 + 10 * k)
        if ref not in parts:
            continue
        x0, x1, y0, y1, nv = parts[ref]
        tb = float(T[int(y0 / th.CELL):int(y1 / th.CELL) + 1,
                     int(x0 / th.CELL):int(x1 / th.CELL) + 1].mean())
        w = P.get(ref, 0.0)
        rows.append(dict(ref=ref, power_w=w, board_or_lead_c=tb,
                         junction_c=tb + 30.8 * w, tj_limit=125, board_limit=None))
    return dict(board_mean_c=float(T.mean()), board_max_c=float(T.max()), films=films, parts=rows)


def main():
    pcb = os.path.join(os.path.dirname(__file__), "board_f66d640.kicad_pcb")
    parts = th.board_parts(pcb)
    outside = {r: v for r, v in parts.items() if v[0] < 0 or v[1] > th.W or v[2] < 0 or v[3] > th.H}
    print("supplied plate: %.1f x %.1f mm; parts outside it: %d" % (th.W, th.H, len(outside)))
    print("key parts outside:", ", ".join(r for r in th.THETA if r in outside))
    th.W = 168.0
    P0, total0, _ = th.dissipation()
    typical = {}
    for name, velocity, ta in [("typical_still_25", 0, 25), ("typical_still_40", 0, 40),
                               ("typical_2ms_25", 2, 25), ("typical_2ms_40", 2, 40)]:
        typical[name] = run(P0, parts, velocity, ta)
    P, tree, per_output = scaled_dissipation()
    stress = {}
    for name, velocity, ta in [("stress_still_25", 0, 25), ("stress_still_40", 0, 40),
                               ("stress_still_60", 0, 60), ("stress_2ms_25", 2, 25),
                               ("stress_2ms_40", 2, 40), ("stress_2ms_60", 2, 60),
                               ("stress_3ms_25", 3, 25), ("stress_4ms_25", 4, 25),
                               ("stress_6ms_25", 6, 25), ("stress_4ms_40", 4, 40),
                               ("stress_6ms_40", 6, 40)]:
        stress[name] = run(P, parts, velocity, ta)
    result = dict(outline_mm=[168.0, 68.5], supplied_plate_mm=[120.0, 68.5],
                  outside_parts=outside, typical=typical, stress=stress,
                  stress_input_ma=tree["12V_BUS"]["total"], per_output_ma=per_output,
                  assumptions=dict(jack_v=15, pa_w=1.4, output_internal_ma=50,
                                   output_duty=0.5, output_thermal_rjb_c_per_w=30.8))
    out = os.path.join(os.path.dirname(__file__), "thermal_review.json")
    with open(out, "w") as f:
        json.dump(result, f, indent=1)
    for group, cases in (("TYPICAL", typical), ("STRESS", stress)):
        for name, r in cases.items():
            shown_ma = tree["12V_BUS"]["total"] if group == "STRESS" else total0 / 12.0 * 1000.0
            print("%s %s: mean %.1f C max %.1f C; input %.0f mA" %
                  (group, name, r["board_mean_c"], r["board_max_c"], shown_ma))
            for p in sorted(r["parts"], key=lambda p: p["junction_c"], reverse=True)[:8]:
                print("  %-6s P=%.3f W board/lead=%.1f C Tj=%.1f C" %
                      (p["ref"], p["power_w"], p["board_or_lead_c"], p["junction_c"]))


if __name__ == "__main__":
    main()
