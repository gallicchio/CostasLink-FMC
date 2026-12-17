#!/usr/bin/env python3
"""Read-only pair-polarity evidence extraction for review commit f66d640.
Run from the review directory. Writes only beside this script.
"""
import collections
import json
import os
import re
import subprocess

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
PROJECT = os.path.join(ROOT, "project")
OUT = os.path.dirname(__file__)


def load(name):
    with open(os.path.join(PROJECT, "build", name)) as f:
        return json.load(f)


def blocks(text, tag):
    """Yield balanced S-expression blocks beginning with '(tag '. Strings are respected."""
    start = 0
    needle = "(" + tag + " "
    while True:
        pos = text.find(needle, start)
        if pos < 0:
            return
        depth = 0
        quoted = escaped = False
        for i in range(pos, len(text)):
            ch = text[i]
            if quoted:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == '"':
                    quoted = False
                continue
            if ch == '"':
                quoted = True
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    yield text[pos:i + 1]
                    start = i + 1
                    break
        else:
            raise ValueError("unterminated " + tag)


def board_pads(text):
    pads = {}
    meta = {}
    for fp in blocks(text, "footprint"):
        rm = re.search(r'\(property\s+"Reference"\s+"([^"]+)"', fp)
        if not rm:
            continue
        ref = rm.group(1)
        at = re.search(r'\(at\s+([^\)]+)\)', fp)
        layer = re.search(r'\(layer\s+"([^"]+)"', fp)
        meta[ref] = {"at": at.group(1) if at else None, "layer": layer.group(1) if layer else None}
        for pad in blocks(fp, "pad"):
            pm = re.match(r'\(pad\s+"([^"]+)"', pad)
            if not pm:
                continue
            number = pm.group(1)
            nm = re.search(r'\(net\s+(?:\d+\s+)?"([^"]*)"\)', pad)
            pads[ref + "." + number] = nm.group(1) if nm else ""
    return pads, meta


def nodes(model, net):
    return " ".join(ref + "." + str(pin) for ref, pin in model["nets"].get(net, []))


def main():
    model = load("model.json")
    board = load("board_input.json")
    pinout = load("fmc_pinout.json")
    carriers = load("fmc_carriers.json")
    head_text = subprocess.run(["git", "-C", PROJECT, "show", "HEAD:hardware/CostasLink-FMC.kicad_pcb"],
                               check=True, capture_output=True, text=True).stdout
    with open(os.path.join(PROJECT, "hardware/CostasLink-FMC.kicad_pcb")) as f:
        work_text = f.read()
    head_pads, head_meta = board_pads(head_text)
    work_pads, work_meta = board_pads(work_text)

    # Normalize connector pad spelling only for comparison; report the board's actual spelling separately.
    def aliases(key):
        ref, num = key.split(".", 1)
        out = {key}
        if ref == "J101" and re.fullmatch(r"[A-Z]0\d", num):
            out.add(ref + "." + num[0] + num[1:])
        if ref == "J101" and re.fullmatch(r"[A-Z]\d", num):
            out.add(ref + "." + num[0] + "0" + num[1:])
        return out

    expected = {}
    for ref, part in board["parts"].items():
        for pin, net in part["pins"].items():
            expected[ref + "." + pin] = net or ""
    mismatches = []
    for key, net in sorted(expected.items()):
        choices = aliases(key)
        present = [k for k in choices if k in head_pads]
        if not present:
            mismatches.append([key, net, "PAD MISSING"])
        elif all(head_pads[k] != net for k in present):
            if not net and all(head_pads[k].startswith("unconnected-(") for k in present):
                continue
            mismatches.append([key, net, ";".join(k + "=" + head_pads[k] for k in present)])

    head_work_net_diffs = []
    for key in sorted(set(head_pads) | set(work_pads)):
        if head_pads.get(key) != work_pads.get(key):
            head_work_net_diffs.append([key, head_pads.get(key), work_pads.get(key)])

    # Every pair declared for layout, plus all other differential/pseudo-differential paths found by pin function.
    declared = [r[0] for r in board["pairs"]]
    extra = ["REFIN", "LO_RX", "LO_TX", "DEM_I", "DEM_Q", "ADC_A", "ADC_B", "ADC_CLK", "ADC_DCO", "DEM_RF", "Q_INT"]
    carrier_rows = []
    carrier_errors = []
    for row in pinout:
        if row["kind"] != "lvds":
            continue
        for site, data in carriers.items():
            p = data["pins"].get(row["fmc"] + "_P", {})
            n = data["pins"].get(row["fmc"] + "_N", {})
            balls = [p.get("ball"), n.get("ball")]
            banks = [p.get("bank"), n.get("bank")]
            pn = [p.get("fpga_pn"), n.get("fpga_pn")]
            if balls[0] and pn != ["P", "N"]:
                carrier_errors.append([site, row["signal"], "P/N", pn])
            if balls[0] and banks[0] != banks[1]:
                carrier_errors.append([site, row["signal"], "banks", banks])
            carrier_rows.append({"signal": row["signal"], "fmc": row["fmc"], "site": site,
                                 "balls": balls, "banks": banks, "fpga_pn": pn,
                                 "clock": [p.get("clock"), n.get("clock")],
                                 "family": data["family"]})

    # Expected board-array internal mapping, transcribed from the actual placed pads, not the schematic's discrete Rs.
    array_rows = []
    for arr in ["RN700", "RN701", "RN720", "RN721"]:
        part = board["parts"][arr]
        for leg_pin in ["1", "2", "3", "4"]:
            other = str(9 - int(leg_pin))
            array_rows.append({"array": arr, "member": part["names"][leg_pin].split(".")[0],
                               "pins": [leg_pin, other], "nets": [part["pins"][leg_pin], part["pins"][other]],
                               "head_nets": [head_pads.get(arr + "." + leg_pin), head_pads.get(arr + "." + other)]})

    paths = {}
    for name in ["RFA_P_RX", "RFA_N_RX", "LO_RX_P", "LO_RX_N", "RFA_P_TX", "RFA_N_TX", "LO_TX_P", "LO_TX_N",
                 "DEM_IHI_S", "DEM_IHI", "DEM_ILO_S", "DEM_ILO", "DEM_QHI_S", "DEM_QHI", "DEM_QLO_S", "DEM_QLO",
                 "I_INP", "I_INN", "Q_INP", "Q_INN", "I_AMPP", "I_AMPN", "Q_AMPP", "Q_AMPN", "I_OUTP", "I_OUTN",
                 "Q_OUTP", "Q_OUTN", "ADC_AP", "ADC_AN", "ADC_BP", "ADC_BN", "ADC_CLKP", "ADC_CLKN", "ADC_DCO",
                 "ADC_DCO_N", "REFIN_P", "REFIN_N", "REFIN_SQ", "REF_TX_SRC", "CLKIN0_P", "CLKIN1_P", "VAC_REF",
                 "BAL_1", "BAL_2", "DEM_RFP", "DEM_RFN", "INT_SUM", "INT_REF", "VC_ANA"]:
        paths[name] = nodes(model, name)

    result = {
        "commit": subprocess.run(["git", "-C", PROJECT, "rev-parse", "HEAD"], check=True, capture_output=True,
                                 text=True).stdout.strip(),
        "declared_fmc_pairs": declared,
        "declared_fmc_pair_count": len(declared),
        "additional_paths": extra,
        "expected_board_pad_count": len(expected),
        "head_board_pad_count": len(head_pads),
        "board_input_vs_head_mismatches": mismatches,
        "head_vs_working_pad_net_differences": head_work_net_diffs,
        "array_rows": array_rows,
        "carrier_errors": carrier_errors,
        "carrier_rows": carrier_rows,
        "model_nodes": paths,
        "connector_meta_head": head_meta.get("J101"),
        "connector_meta_working": work_meta.get("J101"),
    }
    with open(os.path.join(OUT, "traces.json"), "w") as f:
        json.dump(result, f, indent=1)
    print("commit", result["commit"])
    print("declared FMC LVDS pairs", len(declared), "additional path groups", len(extra))
    print("board_input pads", len(expected), "HEAD board pads", len(head_pads),
          "mismatches", len(mismatches))
    for row in mismatches[:30]:
        print("MISMATCH", row)
    print("HEAD vs working pad-net differences", len(head_work_net_diffs))
    print("carrier P/N or bank errors", len(carrier_errors))
    for row in carrier_errors:
        print("CARRIER ERROR", row)
    print("arrays")
    for row in array_rows:
        print(row["array"], row["member"], ".".join(row["pins"]), "=".join(row["nets"]),
              "HEAD", row["head_nets"])
    print("wrote", os.path.join(OUT, "traces.json"))
    return bool(mismatches or carrier_errors or head_work_net_diffs)


if __name__ == "__main__":
    raise SystemExit(main())
