import collections
import json
import os
import re
import sys

ROOT = sys.argv[1]
WORK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "gen"))
import fmc_lpc
import fmc_pins

geometry = json.load(open(os.path.join(WORK, "board_geometry.json")))
fp = next(f for f in geometry["connectors_and_holes"] if f["reference"] == "J101")
pads = {p["number"][0] + str(int(p["number"][1:])): p for p in fp["pads"] if p["number"]}
expected = {}
for sig, fmc, kind, direction, group, what in fmc_pins.T:
    for leg in fmc_pins.legs(fmc, kind):
        for pos, name in fmc_lpc.LPC.items():
            if name == leg:
                expected[pos] = sig + (("_" + leg[-1]) if kind == "lvds" else "")
for pos, name in fmc_lpc.LPC.items():
    if name in ("GND", "12P0V", "3P3V", "3P3VAUX", "VADJ"):
        expected[pos] = name
expected.update({"C30": "FMC_SCL", "C31": "FMC_SDA", "C34": "FMC_GA0", "D35": "FMC_GA1",
                 "D30": "JTAG_LOOP", "D31": "JTAG_LOOP", "H2": "GND", "G3": "ADC_DCO_N"})
net_mismatches = []
for pos, pad in pads.items():
    want = expected.get(pos)
    if want is None:
        if not pad["net"].startswith("unconnected-"):
            net_mismatches.append([pos, "unconnected", pad["net"]])
    elif pad["net"] != want:
        net_mismatches.append([pos, want, pad["net"]])

row_x = {"C": 5.725, "D": 6.995, "G": 10.805, "H": 12.075}
geometry_mismatches = []
for pos, pad in pads.items():
    n = int(pos[1:])
    want_xy = [row_x[pos[0]], round(59.015 - (n-1)*1.27, 6)]
    coordinate_error = max(abs(a-b) for a, b in zip(want_xy, pad["board_mm"]))
    if coordinate_error > 0.005001 or pad["size_mm"] != [0.64, 0.64] or pad["local_solder_paste_margin_mm"] != 0.125:
        geometry_mismatches.append([pos, want_xy, pad["board_mm"], pad["size_mm"], pad["local_solder_paste_margin_mm"]])

carriers = json.load(open(os.path.join(ROOT, "build", "fmc_carriers.json")))
site_results = {}
for site, data in carriers.items():
    missing, polarity, clocks = [], [], []
    banks = {fmc_pins.CHAL: set(), fmc_pins.ANS: set()}
    for sig, fmc, kind, direction, group, what in fmc_pins.T:
        for leg in fmc_pins.legs(fmc, kind):
            pin = data["pins"].get(leg)
            if group != fmc_pins.OPTION and (not pin or not pin.get("ball")):
                missing.append([sig, leg])
            if group in banks and pin and pin.get("ball"):
                banks[group].add(pin.get("bank"))
        if kind == "lvds":
            p, n = data["pins"].get(fmc + "_P"), data["pins"].get(fmc + "_N")
            if p and n and p.get("fpga_pn") and n.get("fpga_pn") and (p["fpga_pn"], n["fpga_pn"]) != ("P", "N"):
                polarity.append(fmc)
    for leg in ("CLK0_M2C_P", "CLK1_M2C_P"):
        pin = data["pins"].get(leg)
        if not pin or not pin.get("clock"):
            clocks.append(leg)
    xdc = open(os.path.join(ROOT, "gateware", "constraints", fmc_pins.FILE[site] + ".xdc")).read()
    assignments = {m.group(2): m.group(1) for m in re.finditer(r"PACKAGE_PIN\s+(\w+)[^}]*}\s*\[get_ports\s+(\w+)\]", xdc)}
    n_comments = {m.group(1): (m.group(2), m.group(3)) for m in re.finditer(r"get_ports\s+(\w+)_p\].*?N on\s+(\w+)\s+\(FMC\s+([A-Z]\d+)\)", xdc)}
    xdc_mismatches = []
    for sig, fmc, kind, direction, group, what in fmc_pins.T:
        if kind == "lvds":
            legs = [fmc + "_P", fmc + "_N"]
            ports = [sig.lower() + "_p", sig.lower() + "_n"]
        else:
            legs = [fmc]
            ports = [sig.lower()]
        for leg, port in zip(legs, ports):
            pin = data["pins"].get(leg) or {}
            if kind == "lvds" and leg.endswith("_N"):
                expected_pos = pin.get("fmc")
                if pin.get("ball") and n_comments.get(sig.lower()) != (pin["ball"], expected_pos):
                    xdc_mismatches.append([port, [pin["ball"], expected_pos], n_comments.get(sig.lower())])
            elif pin.get("ball") and assignments.get(port) != pin["ball"]:
                xdc_mismatches.append([port, pin["ball"], assignments.get(port)])
    site_results[site] = {"required_missing": missing, "pn_mismatches": polarity, "non_clock_capable": clocks,
                          "xdc_mismatches": xdc_mismatches, "challenge_banks": sorted(banks[fmc_pins.CHAL], key=str),
                          "answer_banks": sorted(banks[fmc_pins.ANS], key=str), "xdc_assignment_count": len(assignments)}

json.dump({"pad_count": len(pads), "net_mismatches": net_mismatches, "geometry_mismatches": geometry_mismatches,
           "pg_c2m_net": pads["D1"]["net"], "sites": site_results}, sys.stdout, indent=2)
print()
