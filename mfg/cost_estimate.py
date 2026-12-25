#!/usr/bin/env python3
"""What an order of this board costs at JLCPCB ("5 PCBs, 2 assembled" by default), itemised as JLCPCB's cart is.

    python3 mfg/cost_estimate.py [--boards 5] [--assembled 2] [--refresh] [--pcb hardware/CostasLink-FMC.kicad_pcb]

The fees are the 6-layer cart of ECP5-2ADC-2DAC (2026-10-09, same stack-up JLC06161H-7628, ENIG, assembled on both
sides, through-hole parts fitted by JLCPCB), which the model reproduced to the cent (CLAUDE_PCB.md section 8;
~/pcbs/ECP5-2ADC-2DAC/mfg/release/FABRICATION_NOTES.txt). That board is 158 x 119 mm; the lines JLCPCB prices by
area or per board are scaled by this board's area, low, or kept, high, until this board's own cart gives the number.
Components come from JLCPCB's parts API (tools/jlc_api.py, cached with the time asked): each line's need for the
assembled boards (the first choice, or its stand-in of mfg/stand_ins.json when it ran out) plus its attrition (lossNumber), at least a feeder's minimum, at that quantity's price break, x 1.0066
(the cart's measured markup). Pads and through-hole joints are counted on the board. Duty: JLCPCB's DDP table, 35 % on
PCBs and assembly (tariff FAQ, September 2026). Writes build/COST_ESTIMATE.md.
"""
import argparse
import collections
import datetime
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in (os.path.join(ROOT, "tools"), os.path.join(ROOT, "gen"), os.path.join(ROOT, "sim", "aslaid"), HERE):
    sys.path.insert(0, p)
import jlc_api                                                          # noqa: E402
import board_info as BI                                                 # noqa: E402
import floorplan as F                                                   # noqa: E402

ECP5_AREA = 15.8 * 11.9                         # cm2
LAYERS = BI.PCB_LAYERS
# the lines that grow with the layer count: on eight layers the six-layer cart's figure times 1.3 (low) to 1.6 (high),
# an estimate until a cart gives the number (DroneChirp-ECP5's 8-layer comparison used the same factors). The
# stack-up's own record carries a fee of 330 with a coefficient of 55, units not stated
# (docs/research/JLC_8LAYER_STACK.md): the high figure takes it as 330 CNY.
UP = (1.3, 1.6) if LAYERS == 8 else (1.0, 1.0)
PCB_LINES = [  # (line, ECP5's cart for 5 boards, scales with area or count, grows with the layers)
    ("engineering fee (%d layers)" % LAYERS, 33.00, False, True),
    ("board", 13.20, True, True),
    ("confirm production file", 1.05, False, False),
    ("surface finish, ENIG", 19.00, True, False),
    ("stack-up fee, %s" % BI.STACKUP, 33.08, True, True),
    ("material, FR4 TG155", 3.81, True, True),
    ("4-wire Kelvin test", 17.89, True, False),
]
SMALL_VIA = 38.14                               # ECP5's 0.15 mm vias; this board's are 0.45/0.25 mm: $0 to scaled
FEES = dict(setup=51.50, stencil=16.54, markup=1.0066, feeder=2.7006, smt_pad=0.0017, smt_board=1.4873,
            hand_labour=3.61, tht_joint=0.0157, fixture=16.54, xray=1.65, packaging=0.51, special=0.12, depanel=2.32)
DUTY = 0.35
SHIPPING = (25.0, 40.0)                         # UPS Express Saver DDP (individuals; DHL for ECP5's 0.47 kg: $31.23)


def board_counts(pcb):
    """ref -> (SMD pads, through-hole joints, side) from the board file."""
    import geom as G
    B = G.load(pcb)
    out = collections.defaultdict(lambda: [0, 0, "F"])
    for p in B["pad"]:
        if not p["num"]:
            continue
        k = out[p["ref"]]
        if p["drill"]:
            if "np" not in (p.get("kind") or "").lower():
                k[1] += 1
        else:
            k[0] += 1
    for ref, f in B["fp"].items():
        out[ref][2] = "B" if "B." in (f[5] or "") else "F"
    return out


def price_at(part, qty):
    best = None
    for pr in part.get("componentPrices") or []:
        if qty >= (pr.get("startNumber") or 0):
            best = pr.get("productPrice")
    if best is None and part.get("componentPrices"):
        best = part["componentPrices"][0].get("productPrice")
    return float(best or 0.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--boards", type=int, default=5)
    ap.add_argument("--assembled", type=int, default=2)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--pcb", default=BI.PCB)
    a = ap.parse_args()
    import make_release
    parts = make_release.parts()
    _, used, _ = make_release.supply(parts)              # asked within the hour, and a stand-in in the place of a part that ran out: the lines the order would have
    for u in used:
        print("stand-in: " + u)
    counts = board_counts(a.pcb)
    lines = collections.OrderedDict()
    smd = tht = 0
    no_code, sides = [], set()
    for ref, p in sorted(parts.items()):
        if p["dnp"] or ref.startswith("H"):
            continue
        if not p["lcsc"]:
            no_code.append(ref)
            continue
        s, t, side = counts[ref]
        smd += s
        tht += t
        sides.add(side)
        lines.setdefault(p["lcsc"], dict(refs=[], value=p["value"]))["refs"].append(ref)
    comp, extended, short, missing, detail = 0.0, 0, [], [], []
    for code, ln in lines.items():
        part, ts = jlc_api.by_code(code, refresh=a.refresh)
        if part is None:
            missing.append(code)
            continue
        need = len(ln["refs"]) * a.assembled
        buy = max(need + int(part.get("lossNumber") or 0), int(part.get("leastPatchNumber") or 0),
                  int(part.get("minPurchaseNum") or 1))
        unit = price_at(part, buy)
        comp += buy * unit
        lib = jlc_api.library_type(part)
        extended += lib == "Extended"
        stock = jlc_api.free(part)                       # less what other orders hold
        if stock < buy:
            short.append((code, part.get("componentModelEn"), ln["refs"], stock, buy))
        detail.append((buy * unit, code, part.get("componentModelEn") or "", ln["value"], len(ln["refs"]), buy, unit, lib,
                       stock, ts))
    detail.sort(reverse=True)
    area = F.L * F.W / 100.0
    k = area / ECP5_AREA * a.boards / 5
    rows = []                                   # (bucket, line, low, high)
    for name, cost, scaled, grows in PCB_LINES:
        lo = cost * k if scaled else cost
        hi = cost * (a.boards / 5) if scaled else cost
        lo, hi = min(lo, hi) * (UP[0] if grows else 1.0), max(lo, hi) * (UP[1] if grows else 1.0)
        if LAYERS == 8 and name.startswith("stack-up fee"):
            hi = max(hi, 330.0 / 7.2 + 55.0 / 7.2 * area / 1e4 * a.boards)
        rows.append(("PCB", "%s (%d PCBs)" % (name, a.boards) if scaled else name, lo, hi))
    rows.append(("PCB", "small-via fee (0.25 mm drills; ECP5 paid it for 0.15 mm)", 0.0, SMALL_VIA * k))
    n = a.assembled
    rows += [
        ("PCBA", "setup fee (Standard PCBA, %s)" % ("both sides" if len(sides) > 1 else "one side"), FEES["setup"], FEES["setup"]),
        ("PCBA", "stencil", FEES["stencil"], FEES["stencil"]),
        ("PCBA", "components (%d lines at JLCPCB, attrition and minimum buys, x %.4f)" % (len(lines), FEES["markup"]),
         comp * FEES["markup"], comp * FEES["markup"]),
        ("PCBA", "feeder loading (%d Extended codes x $%.2f)" % (extended, FEES["feeder"]),
         extended * FEES["feeder"], extended * FEES["feeder"]),
        ("PCBA", "SMT assembly (%d pads x $%.4f + $%.2f, x %d)" % (smd, FEES["smt_pad"], FEES["smt_board"], n),
         (smd * FEES["smt_pad"] + FEES["smt_board"]) * n, (smd * FEES["smt_pad"] + FEES["smt_board"]) * n),
        ("PCBA", "hand-soldering labour", FEES["hand_labour"], FEES["hand_labour"]),
        ("PCBA", "manual assembly (%d through-hole joints x $%.4f, x %d)" % (tht, FEES["tht_joint"], n),
         tht * FEES["tht_joint"] * n, tht * FEES["tht_joint"] * n),
        ("PCBA", "assembly fixture", FEES["fixture"], FEES["fixture"]),
        ("PCBA", "X-ray inspection (%d x $%.2f)" % (n, FEES["xray"]), FEES["xray"] * n, FEES["xray"] * n),
        ("PCBA", "packaging and special-components fees", FEES["packaging"] + FEES["special"], FEES["packaging"] + FEES["special"]),
        ("PCBA", "depanel and edge rail", FEES["depanel"], FEES["depanel"]),
    ]
    # a short passive is swapped for another in-stock part of the same value before the order, not consigned; a short
    # chip (or a part with no code) is bought at Digi-Key and consigned: about $50 to $150 with JLCPCB's fee and the
    # shipment to Shenzhen (CostasLink-PYNQ-Z2's consignments)
    short_chips = [c for c in short if lines[c[0]]["refs"][0][:1] not in "RCLF"]
    short_pass = [c for c in short if c not in short_chips]
    cons_lo = cons_hi = 0.0
    cons_note = "none: every part has a JLCPCB code in stock for %d boards" % n
    if short_pass and not (short_chips or no_code or missing):
        cons_note = "none: the %d short passive line%s (below) take%s an in-stock part of the same value instead" % (
            len(short_pass), "s" if len(short_pass) > 1 else "", "" if len(short_pass) > 1 else "s")
    if short_chips or no_code or missing:
        cons_note = "%d chip lines short or without a code (below): Digi-Key, JLCPCB's fee and the shipment" % (
            len(short_chips) + len(no_code) + len(missing))
        cons_lo, cons_hi = 50.0, 150.0
    rows.append(("consigned", "consigned parts: " + cons_note, cons_lo, cons_hi))
    goods_lo = sum(r[2] for r in rows)
    goods_hi = sum(r[3] for r in rows)
    rows.append(("duty", "US duty, pre-collected under DDP (35 % of the goods)", goods_lo * DUTY, goods_hi * DUTY))
    rows.append(("shipping", "shipping (UPS Express Saver, DDP; about 2 weeks from order to door)", SHIPPING[0], SHIPPING[1]))
    tot_lo = sum(r[2] for r in rows)
    tot_hi = sum(r[3] for r in rows)
    when = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    asked = sorted({d[9] for d in detail if d[9]})
    L = ["# %s: what an order costs" % BI.NAME, "",
         ("%d PCBs, %d assembled. Fees from ECP5-2ADC-2DAC's 6-layer cart (2026-10-09), scaled to this board's %.0f cm2" +
          (" and, for its eight layers, by 1.3 to 1.6 on the lines that grow with them (an estimate)" if LAYERS == 8 else "") +
          "; parts from JLCPCB's API (asked %s); written %s by `python3 mfg/cost_estimate.py`.") % (
             a.boards, n, area, (asked[0][:16] + " to " + asked[-1][:16]) if asked else "?", when), "",
         "| | line | low | high |", "|---|---|---:|---:|"]
    for b, name, lo, hi in rows:
        L.append("| %s | %s | $%.2f | $%.2f |" % (b, name, lo, hi))
    sub = lambda key: (sum(r[2] for r in rows if r[0] == key), sum(r[3] for r in rows if r[0] == key))
    for key in ("PCB", "PCBA"):
        lo, hi = sub(key)
        L.append("| | **%s subtotal** | $%.0f | $%.0f |" % (key, lo, hi))
    L += ["| | **total, delivered** | **$%.0f** | **$%.0f** |" % (tot_lo, tot_hi),
          "| | per assembled board (the three bare boards included) | $%.0f | $%.0f |" % (tot_lo / n, tot_hi / n), "",
          "## The parts that cost the most", "", "| code | part | value | refs | bought | unit | line | type | stock |",
          "|---|---|---|---:|---:|---:|---:|---|---:|"]
    for cost, code, mpn, value, nref, buy, unit, lib, stock, ts in detail[:15]:
        L.append("| %s | %s | %s | %d | %d | $%.2f | $%.2f | %s | %d |" % (code, mpn, value, nref, buy, unit, cost, lib, stock))
    if short:
        L += ["", "## Short at JLCPCB on the day", ""] + ["- %s %s (%s): %d in stock, %d needed" % (c, m, ",".join(r[:4]), s, b)
                                                         for c, m, r, s, b in short]
    if no_code or missing:
        L += ["", "## Without a JLCPCB code, or not found", "", "- " + ", ".join(no_code + missing)]
    out = os.path.join(ROOT, "build", "COST_ESTIMATE.md")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
