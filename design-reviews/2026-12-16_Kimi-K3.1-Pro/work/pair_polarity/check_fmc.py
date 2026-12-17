#!/usr/bin/env python3
"""Independent D1 checks from generated source data, VITA transcription, and every XDC."""
import collections
import json
import os
import re
import subprocess

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
P = os.path.join(ROOT, "project")


def load(rel):
    with open(os.path.join(P, rel)) as f:
        return json.load(f)


def pos(s):
    m = re.fullmatch(r"([A-Z])(\d+)", s)
    return m.group(1) + "%02d" % int(m.group(2))


def norm(s):
    s = re.sub(r"^(LA\d\d)_CC_([PN])$", r"\1_\2", s)
    return re.sub(r"^(LA\d\d)_([PN])_CC$", r"\1_\2", s)


def main():
    pinout = load("build/fmc_pinout.json")
    carriers = load("build/fmc_carriers.json")
    model = load("build/model.json")
    files = {"ZCU102 HPC0 (J5)": "zcu102_j5_hpc0", "ZCU102 HPC1 (J4)": "zcu102_j4_hpc1",
             "ZC706 HPC (J37)": "zc706_j37_hpc", "ZC706 LPC (J5)": "zc706_j5_lpc",
             "ZedBoard LPC": "zedboard_lpc"}
    errors = []
    vita = {}
    lines = open(os.path.join(P, "docs/research/FMC_FACTS.md")).read().splitlines()
    in_table = False
    for line in lines:
        if line.startswith("| # | C | D | G | H |"):
            in_table = True
            continue
        if in_table:
            if line.startswith("|---"):
                continue
            m = re.match(r"\|\s*(\d+)\s*\|([^|]+)\|([^|]+)\|([^|]+)\|([^|]+)\|", line)
            if not m:
                break
            for col, val in zip("CDGH", m.groups()[1:]):
                vita[col + "%02d" % int(m.group(1))] = val.strip()
    # UG1182 Figure A-1 is an actual carrier-vendor PDF reproduction of the VITA grid.
    ug_pdf = os.path.join(P, "datasheets/zcu102/ug1182_zcu102_user_guide_v1.7_2023-02.pdf")
    ug_text = subprocess.run(["pdftotext", "-f", "116", "-l", "116", "-layout", ug_pdf, "-"],
                             check=True, capture_output=True, text=True).stdout
    ug = {}
    for line in ug_text.splitlines():
        cells = re.split(r"\s{2,}", line.strip())
        if len(cells) == 11 and cells[0].isdigit() and 1 <= int(cells[0]) <= 40:
            for col, value in zip("KJHGFEDCBA", cells[1:]):
                ug[col + "%02d" % int(cells[0])] = value
    ug_errors = []
    for pad, value in sorted(vita.items()):
        if ug.get(pad) != value:
            ug_errors.append([pad, value, ug.get(pad)])
    print("UG1182 Figure A-1 positions", len(ug), "transcription disagreements", len(ug_errors))
    for e in ug_errors:
        print("UG ERROR", e)
    errors.extend(["UG1182 " + str(e) for e in ug_errors])

    used = {}
    for row in pinout:
        names = [row["fmc"] + "_P", row["fmc"] + "_N"] if row["kind"] == "lvds" else [row["fmc"]]
        for name, pad in zip(names, row["pins"]):
            pad = pos(pad)
            if pad in used:
                errors.append(["FMC pad reused", pad, used[pad], row["signal"]])
            used[pad] = row["signal"]
            want = norm(vita.get(pad, "MISSING"))
            if want != name:
                errors.append(["VITA transcription mismatch", row["signal"], pad, name, want])
            model_net = model["parts"]["J101"]["pins"].get(pad)
            expected_net = row["signal"] + ("_" + name[-1] if row["kind"] == "lvds" else "")
            if model_net != expected_net:
                errors.append(["model connector mismatch", pad, model_net, expected_net])
    print("VITA-transcription positions", len(vita), "used positions", len(used),
          "pinout/model errors", len(errors))
    for e in errors:
        print("ERROR", e)

    summaries = []
    constraint_errors = []
    for site, data in carriers.items():
        xdc = open(os.path.join(P, "gateware/constraints", files[site] + ".xdc")).read()
        entries = {}
        for m in re.finditer(r"set_property\s+-dict\s+\{PACKAGE_PIN\s+(\S+)\s+([^}]+)\}\s+\[get_ports\s+(\S+)\]", xdc):
            ball, props, port = m.groups()
            if port in entries:
                constraint_errors.append([site, "port repeated", port])
            entries[port] = (ball, props.strip())
        fam = data["family"][:2]
        for row in pinout:
            lv = row["kind"] == "lvds"
            p = data["pins"].get(row["fmc"] + ("_P" if lv else ""), {})
            port = row["signal"].lower() + ("_p" if lv else "")
            if not p.get("ball"):
                if row["group"] != "option":
                    constraint_errors.append([site, row["signal"], "required pin absent"])
                continue
            if port not in entries:
                constraint_errors.append([site, row["signal"], "missing XDC entry", port])
                continue
            ball, props = entries[port]
            if ball != p["ball"]:
                constraint_errors.append([site, row["signal"], "ball", ball, p["ball"]])
            if lv:
                expected = "IOSTANDARD " + ("LVDS DIFF_TERM_ADV TERM_100" if fam == "HP" and row["direction"] == "module to carrier"
                                             else "LVDS" if fam == "HP"
                                             else "LVDS_25 DIFF_TERM TRUE" if row["direction"] == "module to carrier" else "LVDS_25")
            else:
                expected = "IOSTANDARD LVCMOS18" if fam == "HP" else "IOSTANDARD LVCMOS25"
            if props != expected:
                constraint_errors.append([site, row["signal"], "IOSTANDARD", props, expected])
            if row["kind"] == "se" and not p.get("fpga_pn") and row["fmc"].startswith("LA"):
                constraint_errors.append([site, row["signal"], "missing FPGA P/N function evidence"])
        for sig, fmc in [("REF_CLK", "CLK0_M2C"), ("ADC_DCO", "CLK1_M2C")]:
            d = data["pins"].get(fmc + "_P", {})
            if not d.get("clock"):
                constraint_errors.append([site, sig, "not clock capable"])
        def banks(signals):
            return sorted({data["pins"][s + "_P"]["bank"] for s in signals if data["pins"].get(s + "_P", {}).get("bank")})
        chal = banks(["LA%02d" % i for i in range(17)])
        inbanks = banks(["LA17", "LA18"])
        txibanks = banks(["LA%02d" % i for i in range(22, 26)])
        txqbanks = banks(["LA%02d" % i for i in range(26, 30)])
        if len(txibanks) != 1 or len(txqbanks) != 1:
            constraint_errors.append([site, "TX axis split", txibanks, txqbanks])
        summaries.append({"site": site, "family": data["family"], "vadj": "1.8 V" if fam == "HP" else "2.5 V",
                          "challenge_banks": chal, "IN0_IN1_banks": inbanks, "TXI_banks": txibanks,
                          "TXQ_banks": txqbanks, "xdc_entries": len(entries)})
    print("constraint errors", len(constraint_errors))
    for e in constraint_errors:
        print("ERROR", e)
    for s in summaries:
        print(s)
    out = {"vita_positions_checked": len(vita), "ug1182_positions_checked": len(ug),
           "ug1182_disagreements": ug_errors, "used_positions_checked": len(used),
           "pinout_model_errors": errors, "constraint_errors": constraint_errors, "summaries": summaries}
    with open(os.path.join(os.path.dirname(__file__), "fmc_checks.json"), "w") as f:
        json.dump(out, f, indent=1)
    return bool(errors or constraint_errors)


if __name__ == "__main__":
    raise SystemExit(main())
