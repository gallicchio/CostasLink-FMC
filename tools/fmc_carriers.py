#!/usr/bin/env python3
"""Where each FMC LPC pin lands on the carriers this module must work on.

Two independent sources are read and compared, because either can be wrong:
  A. Analog Devices' HDL repository, projects/common/<board>/*_fmc*.txt (FMC pin, FPGA ball, the ball's function
     name with its bank number);
  V. the carrier's own files: Vivado's board files (part0_pins.xml) for the ZCU102 and ZC706, the master XDC for
     the ZedBoard.
Neither is copied into this repository; give their locations on the command line or in the environment.

    python3 tools/fmc_carriers.py [--adi DIR] [--vivado DIR] [--zed-xdc FILE]

Writes build/fmc_carriers.json and docs/research/CARRIER_PIN_MAPS.md, and exits 1 if the sources disagree anywhere
that has not been settled. A person settles a disagreement from the board's user guide or schematic and records it
in SETTLED below, with the page; the document lists both the open and the settled ones.
"""
import argparse
import collections
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = os.path.expanduser("~")
DEF_ADI = os.environ.get("ADI_HDL_COMMON", HOME + "/xilinx_projects/analogdevicesinc/hdl/projects/common")
DEF_VIV = os.environ.get("XILINX_BOARD_STORE",
                         HOME + "/Downloads/Xilinx/Vivado/2022.1/data/xhub/boards/XilinxBoardStore/boards/Xilinx")
DEF_ZED = os.environ.get("ZEDBOARD_XDC", HOME + "/xilinx_projects/digilent-xdc/Zedboard-Master.xdc")
# The ZCU102's user guide, if it is on disk (datasheets/ is not in git): its pin tables are a third source, and the
# one that decides. Read with pdftotext.
DEF_UG1182 = os.path.join(HERE, "datasheets", "zcu102", "ug1182_zcu102_user_guide_v1.7_2023-02.pdf")
UG1182_PREFIX = {"ZCU102 HPC0 (J5)": "FMC_HPC0_", "ZCU102 HPC1 (J4)": "FMC_HPC1_"}

# site, ADI file, (Vivado board file, name prefix) or None, I/O bank family, what sets the bank voltage
SITES = [
    ("ZCU102 HPC0 (J5)", "zcu102/zcu102_fmc0_hpc.txt", ("zcu102/3.4/part0_pins.xml", "fmc_hpc0_"), "HP, 1.8 V at most"),
    ("ZCU102 HPC1 (J4)", "zcu102/zcu102_fmc1_hpc.txt", ("zcu102/3.4/part0_pins.xml", "fmc_hpc1_"), "HP, 1.8 V at most"),
    ("ZC706 HPC (J37)", "zc706/zc706_fmc_hpc.txt", ("zc706/1.4/part0_pins.xml", "fmc_hpc_"), "HR"),
    ("ZC706 LPC (J5)", "zc706/zc706_fmc_lpc.txt", ("zc706/1.4/part0_pins.xml", "fmc_lpc_"), "HR"),
    ("ZedBoard LPC", "zed/zed_fmc_lpc.txt", None, "HR"),
]
LPC_ROWS = "CDGH"

# A function name Analog Devices' file has wrong, corrected from a named document: (file, FMC position) -> name.
# zcu102_fmc1_hpc.txt gives C22 (ball Y8) the same name as C23 (ball Y7). The board's schematic, rev 1.0, sheet of
# bank 66, has "IO_L11P_T1U_N8_GC_66_Y8  Y8  FMC_HPC1_LA18_CC_P".
FUNC_FIX = {("zcu102/zcu102_fmc1_hpc.txt", "C22"): "IO_L11P_T1U_N8_GC_66"}

# Disagreements a person has settled from a third source: (site, pin) -> (the right ball, which source was wrong, why).
# Used when the user guide's PDF is not on disk; when it is, its rows decide and must agree with these.
WHY_LA18 = ("the board's schematic, rev 1.0 (0381701), and UG1182 v1.7 table 3-50, p. 102; AMD's note 68050: "
            "Vivado's board file has the revision D pin")
SETTLED = {
    ("ZCU102 HPC1 (J4)", "LA18_P"): ("Y8", "the carrier's file", WHY_LA18),
    ("ZCU102 HPC1 (J4)", "LA18_N"): ("Y7", "the carrier's file", WHY_LA18),
}


def norm(name):
    """LA00_CC_P, CLK0_M2C_N ... from either source's spelling."""
    n = name.upper().replace("-", "_")
    n = re.sub(r"^(FMC\d?_HPC\d?_|FMC\d?_LPC_|FMC\d?_|HPC\d?_|LPC_)", "", n)
    n = re.sub(r"^(LA\d\d)_CC_([PN])$", r"\1_\2", n)
    n = re.sub(r"^CLK(\d)_([PN])$", r"CLK\1_M2C_\2", n)
    return n


def read_adi(path):
    pins = collections.OrderedDict()
    for line in open(path):
        p = line.split()
        if len(p) < 4 or not re.match(r"^[A-K]\d+$", p[0]) or p[0][0] not in LPC_ROWS:
            continue
        ball = None if p[2].startswith("#") else p[2]
        func = None if p[3].startswith("#") else p[3]
        for (f, pos), name in FUNC_FIX.items():
            if path.endswith(f) and p[0] == pos:
                func = name
        bank = int(re.search(r"_(\d+)$", func).group(1)) if func else None
        clock = bool(func and re.search(r"_GC_|_GC$|MRCC|SRCC", func))
        fpn = None
        if func:
            m = re.search(r"_L\d+([PN])_", func)
            fpn = m.group(1) if m else None
        pins[norm(p[1])] = dict(fmc=p[0], ball=ball, func=func, bank=bank, clock=clock, fpga_pn=fpn, raw=p[1])
    return pins


def read_vivado(path, prefix):
    out = {}
    for m in re.finditer(r'name\s*=\s*"([^"]+)"[^>]*?loc\s*=\s*"([^"]+)"', open(path).read()):
        if m.group(1).lower().startswith(prefix):
            out[norm(m.group(1)[len(prefix):])] = m.group(2)
    return out


def read_ug1182(path, prefix):
    """The user guide's own rows, 'FMC_HPC1_LA18_CC_P LVCMOS18 Y8', by pdftotext; {} if the PDF or the tool is absent."""
    import subprocess
    if not os.path.exists(path):
        return {}
    try:
        text = subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return {}
    out = {}
    for m in re.finditer(re.escape(prefix) + r"((?:LA\d\d(?:_CC)?|CLK[01]_M2C)_[PN])\s+\S+\s+([A-Z]{1,2}\d{1,2})\b", text):
        out.setdefault(norm(m.group(1)), set()).add(m.group(2))
    one = {k: v.pop() for k, v in out.items() if len(v) == 1}       # a name with two different balls is not used
    # Nor is a ball the text gives to two names: the PDF's text has "AG1" for both LA16_P and LA22_N of J4, where
    # the board has AG10 and AG11 (a clipped table cell). The guide is a witness, not an oracle.
    seen = collections.Counter(one.values())
    return {k: v for k, v in one.items() if seen[v] == 1}


def read_zed_xdc(path):
    out = {}
    for m in re.finditer(r"PACKAGE_PIN\s+(\w+)\s+\[get_ports\s+\{?FMC_([\w]+)\}?\]", open(path).read()):
        out[norm(m.group(2))] = m.group(1)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--adi", default=DEF_ADI)
    ap.add_argument("--vivado", default=DEF_VIV)
    ap.add_argument("--zed-xdc", default=DEF_ZED)
    ap.add_argument("--ug1182", default=DEF_UG1182)
    a = ap.parse_args()

    data, clashes, notes, settled, third = collections.OrderedDict(), [], [], [], {}
    for site, adi_file, viv, family in SITES:
        pins = read_adi(os.path.join(a.adi, adi_file))
        other = read_vivado(os.path.join(a.vivado, viv[0]), viv[1]) if viv else read_zed_xdc(a.zed_xdc)
        guide = read_ug1182(a.ug1182, UG1182_PREFIX[site]) if site in UG1182_PREFIX else {}
        if guide:
            third[site] = len(guide)
        for name, d in pins.items():
            if not re.match(r"^(LA\d\d|CLK\d_M2C)_[PN]$", name):
                continue
            o = other.get(name)
            d["other"] = o
            g = guide.get(name)
            fix = SETTLED.get((site, name))
            a_ball = d["ball"]
            votes = [b for b in (a_ball, o, g) if b]
            if len(set(votes)) > 1:
                top, n = collections.Counter(votes).most_common(1)[0]
                if fix and fix[0] in votes:                       # a person settled it, from a named document
                    right, why = fix[0], fix[2]
                elif n >= 2:                                      # two of three agree
                    right, why = top, "two of the three sources agree"
                else:
                    right = None
                if right is None or (fix and g and g != fix[0]):
                    clashes.append((site, name, d["fmc"], a_ball, "%s (carrier's file), %s (UG1182)" % (o, g)))
                else:
                    wrong = " and ".join(w for w, b in (("Analog Devices' file", a_ball), ("the carrier's file", o),
                                                        ("UG1182's text", g)) if b and b != right)
                    settled.append((site, name, d["fmc"], a_ball, o, right, wrong, why))
                    if a_ball != right:
                        d["ball"], d["func"], d["bank"] = right, None, None
            if d["ball"] and not o:
                notes.append("%s %s: only in Analog Devices' file" % (site, name))
            if o and not d["ball"]:
                notes.append("%s %s: only in the carrier's file (%s)" % (site, name, o))
        data[site] = dict(family=family, pins=pins)

    os.makedirs(os.path.join(HERE, "build"), exist_ok=True)
    json.dump(data, open(os.path.join(HERE, "build", "fmc_carriers.json"), "w"), indent=1)

    L = []
    w = L.append
    w("# Where the FMC pins land on each carrier")
    w("")
    w("Generated by `tools/fmc_carriers.py`; do not edit.  Two sources are compared: Analog Devices' HDL repository")
    w("(`projects/common/<board>/*_fmc*.txt`, which gives each ball's function name and bank) and the carrier's own")
    w("files (Vivado's board files for the ZCU102 and ZC706, the master XDC for the ZedBoard).  Neither is copied here.")
    if third:
        w("For the ZCU102 the user guide's own pin table (UG1182, read from the PDF in `datasheets/`) is a third source")
        w("and decides: " + "; ".join("%s, %d pins" % (k, v) for k, v in third.items()) + ".")
    w("")
    w("**These maps are for ZCU102 revision 1.0 and later.**  On revision D boards LA01 and LA09 change places on both")
    w("sites, LA18 and LA26 change places on J5, and LA18 on J4 is on AB9 / AC9 (AMD's note 68050).")
    w("")
    w("## Banks")
    w("")
    w("`*` marks a pair on clock-capable pins.  A pair listed under \"not connected\" has no FPGA pin on that site.")
    w("")
    w("| site | I/O family | bank: pairs | not connected | CLK0_M2C | CLK1_M2C |")
    w("|---|---|---|---|---|---|")
    summary = collections.OrderedDict()
    for site, s in data.items():
        banks, missing = collections.OrderedDict(), []
        for i in range(34):
            d = s["pins"].get("LA%02d_P" % i)
            if not d or not d["ball"]:
                missing.append("LA%02d" % i)
                continue
            banks.setdefault(d["bank"], []).append("%02d%s" % (i, "*" if d["clock"] else ""))
        ck = []
        for c in ("CLK0_M2C_P", "CLK1_M2C_P"):
            d = s["pins"].get(c)
            ck.append("bank %s%s" % (d["bank"], "*" if d["clock"] else "") if d and d["ball"] else "none")
        summary[site] = dict(banks=banks, missing=missing)
        w("| %s | %s | %s | %s | %s | %s |" % (
            site, s["family"], "; ".join("**%s**: %s" % (b, " ".join(v)) for b, v in banks.items()),
            " ".join(missing) or "none", ck[0], ck[1]))
    w("")
    w("## Where the two sources disagree")
    w("")
    if clashes:
        w("| site | pin | FMC position | Analog Devices' file | the carrier's file |")
        w("|---|---|---|---|---|")
        for c in clashes:
            w("| %s | %s | %s | %s | %s |" % c)
        w("")
        w("Each row needs the board's user guide or schematic to settle it.  Until then, no signal whose polarity or")
        w("bank matters goes on these pins.")
    elif not settled:
        w("Nowhere.")
    if settled:
        if clashes:
            w("")
        w("Settled from a third source (the table SETTLED in the tool):")
        w("")
        w("| site | pin | FMC position | Analog Devices' file | the carrier's file | right | wrong source | settled by |")
        w("|---|---|---|---|---|---|---|---|")
        for c in settled:
            w("| %s | %s | %s | %s | %s | **%s** | %s | %s |" % c)
    w("")
    if notes:
        w("In one source only: " + "; ".join(notes) + ".")
        w("")
    w("## Every LA pair")
    w("")
    w("FPGA ball of the P pin / N pin (bank), from Analog Devices' file.")
    w("")
    w("| pair | FMC pins | " + " | ".join(data.keys()) + " |")
    w("|---|---|" + "---|" * len(data))
    rows = [("LA%02d" % i) for i in range(34)] + ["CLK0_M2C", "CLK1_M2C"]
    for r in rows:
        cells, fmc = [], ""
        for site, s in data.items():
            p, n = s["pins"].get(r + "_P"), s["pins"].get(r + "_N")
            if p:
                fmc = "%s / %s" % (p["fmc"], n["fmc"])
            if not p or not p["ball"]:
                cells.append("none")
            else:
                cells.append("%s / %s (%s)%s" % (p["ball"], n["ball"], p["bank"], " \\*" if p["clock"] else ""))
        w("| %s | %s | %s |" % (r, fmc, " | ".join(cells)))
    w("")
    open(os.path.join(HERE, "docs", "research", "CARRIER_PIN_MAPS.md"), "w").write("\n".join(L))

    for site, s in summary.items():
        print("%-18s %s%s" % (site, "; ".join("bank %s: %d pairs" % (b, len(v)) for b, v in s["banks"].items()),
                              ("; not connected: " + " ".join(s["missing"])) if s["missing"] else ""))
    for c in clashes:
        print("DISAGREE  %s %s (%s): Analog Devices %s, carrier's file %s" % c)
    for c in settled:
        print("SETTLED   %s %s (%s): %s is right; %s was wrong (%s)" % (c[0], c[1], c[2], c[5], c[6], c[7]))
    for site, n in third.items():
        print("THIRD     %s: %d pins also checked against UG1182's own table" % (site, n))
    for n in notes:
        print("NOTE      " + n)
    return 1 if clashes else 0


if __name__ == "__main__":
    sys.exit(main())
