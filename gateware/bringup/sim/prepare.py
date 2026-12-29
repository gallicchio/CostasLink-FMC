#!/usr/bin/env python3
"""prepare.py - what the simulated board needs from the schematic: hardware/checks/netlist.net as KiCad wrote it, and what its resistors make of voltages.

    python3 gateware/bringup/sim/prepare.py OUT_FOLDER [netlist]

Writes nets.txt (one line a pin: part, value, pin number, pin's name, net; no space in any of them) and maps.txt: for every comparator input and every telemetry
channel, its voltage as a sum over the board's voltage sources (rails, DAC outputs, jacks, chips' analog outputs), solved from the resistors and the op-amps of the
netlist. A resistor of a wrong value or a pin on a wrong net therefore gives a wrong threshold here as it would on the board. Nothing in either file is typed in
by hand; the parts that are not fitted are left out. test_faults.py calls maps() on netlists it has broken.
"""
import collections
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, "gen"))
import arrays                                                           # noqa: E402  (the four resistor arrays, one resistor at a time)
UNIT = {"R": 1.0, "k": 1e3, "K": 1e3, "M": 1e6, "m": 1e-3}


def pins(path):
    """[(ref, value, pin, name, net)] of the parts that are fitted."""
    t = re.sub(r"\s+", " ", arrays.single(open(path, encoding="utf-8").read()))
    comps = t[t.index("(components"):t.index("(libparts")]
    val, out = {}, []
    for c in re.split(r"(?=\(comp \(ref )", comps)[1:]:
        m = re.match(r'\(comp \(ref "([^"]+)"\) \(value "([^"]*)"\)', c)
        dnp = re.search(r'\(property \(name "dnp"\)', c) or "DNP" in m.group(2)
        val[m.group(1)] = None if dnp else (m.group(2).replace(" ", "_") or "-")
    for n in re.split(r"(?=\(net \(code )", t[t.index("(nets"):])[1:]:
        name = re.search(r'\(name "([^"]*)"\)', n).group(1).split("/")[-1].replace(" ", "_")
        for x in re.finditer(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)(?: \(pinfunction "([^"]*)"\))?', n):
            if val.get(x.group(1)):
                f = re.sub(r"_%s$" % re.escape(x.group(2)), "", x.group(3) or "-").replace(" ", "_") or "-"
                out.append((x.group(1), val[x.group(1)], x.group(2), f, name))
    return out


def ohms(v):
    m = re.match(r"(\d+(?:\.\d+)?)([RkKMm])(\d*)", v)
    return float(m.group(1) + ("." + m.group(3) if m.group(3) else "")) * UNIT[m.group(2)] if m else float(v)


RAILS = ("GND", "VADJ", "3P3VAUX", "12V_BUS", "JACK_IN", "5V0_RX", "5V0_TX", "5V0_A", "5V0_OUT", "2V5", "N2V5", "3V3_PLL_RX", "3V3_PLL_TX", "3V3_A", "3V3_D", "3V3_CMP",
         "1V8_ADC", "8V0_PA", "3V3_ST", "3V3_DRV", "3V3_TONE")


def maps(rows):
    """{node: {source: weight}} for the comparators' inputs, the telemetry's channels and the VCXO's control."""
    import numpy as np
    part = collections.defaultdict(dict)
    val, by_name = {}, collections.defaultdict(dict)
    for r, v, p, f, n in rows:
        part[r][p], val[r] = n, v
        by_name[r][f] = n
    src = set(RAILS)
    for r, v in val.items():
        if v.startswith("DAC60508"):
            src |= {n for f, n in by_name[r].items() if f.startswith("OUT")}
        if v.startswith("DAC8551"):
            src.add(by_name[r]["VOUT"])
        if v.startswith("AD8317"):
            src.add(by_name[r]["VOUT"])
        if v.startswith("TPS259470"):
            src.add(by_name[r]["ILM"])
        if v.startswith("ADL5380"):
            src |= {by_name[r][f] for f in ("IHI", "ILO", "QHI", "QLO")}
    src |= {n for r in part for n in part[r].values() if re.match(r"(IN\d|REFIN)_TAP$", n)}       # board.h works the jacks' side out: terminations, links, cables
    src |= {part["J101"][q] for s, p, n in connector() if s.startswith("TX") and n != "-" for q in (p, n)}       # the transmit pairs, as the carrier drives them
    src.add("VC_SW")                                         # the switch that feeds the VCXO
    res = [(part[r]["1"], part[r]["2"], max(ohms(v), 0.01)) for r, v in val.items() if re.match(r"R\d+$", r) and len(part[r]) == 2]
    # an LVDS leg of the FPGA is a source of 1.72 or 0.97 V behind about 40 ohm (1.51 or 0.90 V in a 1.8 V bank; solved from the maker's models with sim/tx_drive.py): put it into the leg's own resistor
    res = [(a, b, x + 40.0 * any(n.startswith("TX") and n in src for n in (a, b))) for a, b, x in res]
    # beads and coils carry DC
    res += [(part[r]["1"], part[r]["2"], 0.05) for r in val if re.match(r"(FB|L)\d+$", r) and len(part[r]) == 2]
    # the THS4541's 3 x 3 mm package brings each output out twice: FB+ is OUT+ again, joined inside the chip
    res += [(by_name[r]["FB" + q], by_name[r]["OUT" + q], 0.01) for r, v in val.items() if v.startswith("THS4541") for q in "+-" if "FB" + q in by_name[r]]
    res += [(p["1"], p["2"], 10e3) for r, p in part.items() if re.match(r"TH\d+$", r)]      # the thermistors at 25 C
    amps = []
    for r, v in val.items():
        if v.startswith("OPA2388"):
            for c in "AB":
                amps.append((by_name[r]["+IN_" + c], by_name[r]["-IN_" + c], by_name[r]["OUT_" + c]))
    diff = [[by_name[r][f] for f in ("IN+", "IN-", "OUT+", "OUT-", "Vocm")] for r, v in val.items() if v.startswith("THS4541")]
    nodes = sorted({n for a, b, _ in res for n in (a, b)} | {n for a in amps + diff for n in a} | src)
    ix = {n: k for k, n in enumerate(nodes)}
    N, M = len(nodes), len(amps) + 2 * len(diff)
    A, S = np.zeros((N + M, N + M)), sorted(src & set(nodes))
    B = np.zeros((N + M, len(S)))
    for a, b, r in res:
        g = 1 / r
        for i, j in ((a, b), (b, a)):
            if i not in src:
                A[ix[i], ix[i]] += g
                A[ix[i], ix[j]] -= g
    for k, s in enumerate(S):
        A[ix[s], ix[s]], B[ix[s], k] = 1, 1
    for m, (p, q, o) in enumerate(amps):                    # an ideal amplifier: its inputs alike, its output whatever that takes
        if o not in src:
            A[ix[o], N + m] = 1
        A[N + m, ix[p]], A[N + m, ix[q]] = 1, -1
    for m, (p, q, op, on, cm) in enumerate(diff):           # a differential amplifier: its inputs alike, its outputs' middle at Vocm
        m = len(amps) + 2 * m
        A[ix[op], N + m], A[ix[on], N + m + 1] = 1, 1
        A[N + m, ix[p]], A[N + m, ix[q]] = 1, -1
        A[N + m + 1, ix[op]], A[N + m + 1, ix[on]], A[N + m + 1, ix[cm]] = 1, 1, -2
    for i in range(N + M):
        A[i, i] += 1e-12 if i < N else -1e-12               # an open node rests at 0
    X = np.linalg.solve(A, B)
    want = set()
    for r, v in val.items():
        if v.startswith("TLV3801"):
            want |= {by_name[r]["IN+"], by_name[r]["IN-"]}
        if v.startswith("ADS7953"):
            want |= {n for f, n in by_name[r].items() if f.startswith("Ch")}
            want.add(by_name[r]["REFP"])
        if v.startswith("ADL5375"):
            want |= {by_name[r][f] for f in ("IBBP", "IBBN", "QBBP", "QBBN")}
        if v.startswith("THS4541"):
            want |= {by_name[r][f] for f in ("OUT+", "OUT-", "PD")}
        if v.startswith("AD9251"):
            want |= {by_name[r][f] for f in ("VIN+A", "VIN-A", "VIN+B", "VIN-B")}
    want |= {"VC_SW", "VMID", "VREF_VC", "RAILS_PG", "FAN_EN"}
    return {n: {s: X[ix[n], k] for k, s in enumerate(S) if abs(X[ix[n], k]) > 1e-6} for n in sorted(want) if n in ix}


# signal pins that a missing resistor can lift over their absolute maximum: the bucks' enable (R323, R333), the PA's bias (R772)
SIGNAL_LIMITS = [("TPS62933", "EN", "6"), ("PMA3-83MP", "Iadj", "2")]


def limits(rows):
    """[(volts, part, pin's name, net, the net it is measured from)]: every supply pin's absolute maximum, from the transcribed data sheets in gen/parts."""
    import glob
    import json
    sheets = {}
    for p in glob.glob(os.path.join(ROOT, "gen", "parts", "*.json")):
        d = json.load(open(p, encoding="utf-8"))
        if isinstance(d, dict) and "supplies" in d:
            sheets[d["value"].replace(" ", "_")] = d
    out, of = [], collections.defaultdict(dict)
    for r, v, p, f, n in rows:
        of[r, v][p] = n
        for part, name, volts in SIGNAL_LIMITS:
            if v.startswith(part) and f == name:
                out.append((volts, r, f, n, "GND"))
    for (r, v), pins_ in sorted(of.items()):
        d = sheets.get(v) or next((sheets[k] for k in sorted(sheets, key=len, reverse=True) if len(k) > 4 and v.startswith(k)), None)
        if not d or not re.match(r"U\d", r):
            continue
        num = collections.defaultdict(list)
        for q in d["pins"]:
            num[q["name"]].append(str(q["num"]))
        for name, s in d["supplies"].items():
            if not s.get("absmax") or name.startswith("OUT") or name == "VOUT":
                continue
            low = {pins_.get(k) for k in num.get(s.get("relative_to") or "", [])} - {None}
            for n in sorted({pins_.get(k) for k in num.get(name, [])} - {None}):
                out.append(("%g" % s["absmax"], r, name.replace(" ", "_"), n, low.pop() if len(low) == 1 else "GND"))
    return out


def write(rows, out):
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "nets.txt"), "w") as f:
        f.writelines(" ".join(r) + "\n" for r in rows)
        f.writelines("LIMIT %s %s %s %s %s\n" % l for l in limits(rows))
    with open(os.path.join(out, "maps.txt"), "w") as f:
        f.writelines(n + "".join(" %s %.6g" % (s, w) for s, w in m.items()) + "\n" for n, m in maps(rows).items())
    with open(os.path.join(out, "fmc.txt"), "w") as f:
        f.writelines(" ".join(r) + "\n" for r in connector())


def connector():
    """What the gateware's ports are on the FMC connector, from gen/fmc_pins.py's table as docs/INTERFACES.md prints it: [(signal, P pin, N pin or -)]."""
    out = []
    for ln in open(os.path.join(ROOT, "docs", "INTERFACES.md"), encoding="utf-8"):
        c = [x.strip() for x in ln.split("|")]
        if len(c) > 6 and re.match(r"(LA\d\d|CLK\d_M2C)", c[2]):
            p = ["%s%02d" % (x[0], int(x[1:])) for x in c[3].split(" / ")]
            out.append((c[1], p[0], p[1] if len(p) > 1 else "-"))
    return out


if __name__ == "__main__":
    net = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "hardware", "checks", "netlist.net")
    write(pins(net), sys.argv[1])
    print("prepare: %s" % sys.argv[1])
