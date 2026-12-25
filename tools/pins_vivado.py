#!/usr/bin/env python3
"""Every line of the FMC connector on every carrier, tried in the FPGA maker's own program: does each constraint file of gateware/constraints/ place, route and pass
the bitstream's rule check, with every pin used as the module uses it?

    python3 tools/pins_vivado.py [site ...] [--vivado PATH]           about ten minutes for all five; writes build/pins/<site>/

For each site a small design is written from the constraint file itself: each pair through a differential buffer, each converter line through a double-rate register on the
converter's clock, both clocks through a global buffer (the placer refuses one whose pin cannot reach it), each output from a register, the serial data line both ways.
Then this program reads Vivado's pin report back and compares pin, partner, bank and standard with the constraint file. The banks' supply is not something Vivado knows: it
is checked here that every standard of a site asks for the VADJ that the file names, and which banks that takes in.

Needs Vivado, and for the ZC706 and the ZCU102 a licence (the ZedBoard's part is in the free edition). First run whole on 2026-12-24 with 2022.1: DESIGN_NOTES.md 19.17.
"""
import argparse
import collections
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PART = {"zcu102_j5_hpc0": "xczu9eg-ffvb1156-2-e", "zcu102_j4_hpc1": "xczu9eg-ffvb1156-2-e", "zc706_j37_hpc": "xc7z045ffg900-2", "zc706_j5_lpc": "xc7z045ffg900-2",
        "zedboard_lpc": "xc7z020clg484-1"}
LINE = re.compile(r"PACKAGE_PIN (\S+)\s+IOSTANDARD (\w+)([^}]*)\} \[get_ports (\w+)\]\s*;# (.*)")
VOLTS = {"LVDS": 1.8, "LVCMOS18": 1.8, "LVDS_25": 2.5, "LVCMOS25": 2.5}


def constraints(site):
    """{port: (pin, standard, comment)}, VADJ"""
    t = open(os.path.join(ROOT, "gateware", "constraints", site + ".xdc"), encoding="utf-8").read()
    return {m[3]: (m[0], m[1], m[4]) for m in LINE.findall(t)}, float(re.search(r"VADJ ([\d.]+) V", t).group(1))


def verilog(ports, usp):
    p, b, folds, k = [], [], [], 0
    regs = []
    for n in sorted(ports):
        if n.endswith("_p"):
            s = n[:-2]
            if s.startswith("tx"):
                p.append("output wire %s_p, %s_n" % (s, s))
                b.append("OBUFDS o_%s (.I(r[%d] ^ fold), .O(%s_p), .OB(%s_n));" % (s, k, s, s))
                k += 1
            else:
                p.append("input wire %s_p, %s_n" % (s, s))
                b.append("wire w_%s; IBUFDS i_%s (.I(%s_p), .IB(%s_n), .O(w_%s));" % (s, s, s, s, s))
                if s == "ref_clk":
                    b.append("wire clk; BUFG g_ref (.I(w_ref_clk), .O(clk));")
                else:
                    folds.append("w_" + s)
        elif n == "adc_dco":
            p.append("input wire adc_dco")
            b.append("wire w_dco, dco; IBUF i_dco (.I(adc_dco), .O(w_dco)); BUFG g_dco (.I(w_dco), .O(dco));")
        elif n.startswith("adc_d"):
            p.append("input wire " + n)
            b.append(("IDDRE1 #(.DDR_CLK_EDGE(\"SAME_EDGE_PIPELINED\")) d_%s (.C(dco), .CB(~dco), .D(%s), .R(1'b0), .Q1(a_%s), .Q2(c_%s));" if usp else
                      "IDDR #(.DDR_CLK_EDGE(\"SAME_EDGE_PIPELINED\")) d_%s (.C(dco), .CE(1'b1), .D(%s), .R(1'b0), .S(1'b0), .Q1(a_%s), .Q2(c_%s));") % (n, n, n, n))
            regs += ["a_" + n, "c_" + n]
        elif n == "spi_miso":
            p.append("input wire " + n)
            folds.append(n)
        elif n == "spi_mosi":
            p.append("inout wire " + n)
            b.append("wire w_mosi; IOBUF io_mosi (.IO(spi_mosi), .I(r[%d]), .T(r[%d]), .O(w_mosi));" % (k, k + 1))
            folds.append("w_mosi")
            k += 2
        else:
            p.append("output wire " + n)
            b.append("assign %s = r[%d];" % (n, k))
            k += 1
    return """module every_pin (
    %s
);
    reg [%d:0] r = 0; reg q = 0; wire fold;
    wire %s;
    %s
    always @(posedge dco) q <= ^{%s};
    assign fold = ^{%s};
    always @(posedge clk) r <= {r[%d:0], fold ^ q};
endmodule
""" % (",\n    ".join(p), k - 1, ", ".join(regs), "\n    ".join(b), ", ".join(regs), ", ".join(folds), k - 2)


TCL = """set_param general.maxThreads 2
read_verilog {v}
read_xdc {x}
synth_design -top every_pin -part {part}
create_clock -name ref -period 40.0 [get_ports ref_clk_p]
create_clock -name dco -period 12.5 [get_ports adc_dco]
set_clock_groups -asynchronous -group ref -group dco
opt_design
place_design
route_design
set f [open io.txt w]
foreach p [get_ports] {{
  set k [get_package_pins -of_objects $p]
  puts $f "$p|$k|[get_property BANK $k]|[get_property IOSTANDARD $p]|[get_property PIN_FUNC $k]|[get_property DIFF_PAIR_PIN $k]|[get_property BANK_TYPE [get_iobanks -of_objects $k]]"
}}
close $f
report_io -file io.rpt
report_drc -ruledecks {{default bitstream_checks}} -file drc.rpt
report_timing_summary -file timing.rpt
puts "SITE DONE"
"""


def try_site(site, vivado):
    ports, vadj = constraints(site)
    d = os.path.join(ROOT, "build", "pins", site)
    os.makedirs(d, exist_ok=True)
    for f in ("io.txt", "drc.rpt"):
        if os.path.exists(os.path.join(d, f)):
            os.remove(os.path.join(d, f))
    open(os.path.join(d, "every_pin.v"), "w").write(verilog(ports, "zu9" in PART[site]))
    open(os.path.join(d, "run.tcl"), "w").write(TCL.format(v="every_pin.v", x=os.path.join(ROOT, "gateware", "constraints", site + ".xdc"), part=PART[site]))
    subprocess.run([vivado, "-mode", "batch", "-notrace", "-nojournal", "-log", "vivado.log", "-source", "run.tcl"], cwd=d, capture_output=True)
    log = open(os.path.join(d, "vivado.log"), errors="replace").read()
    bad = sorted(set(re.findall(r"^(?:ERROR|CRITICAL WARNING): .*", log, re.M)))
    if "SITE DONE" not in log or not os.path.exists(os.path.join(d, "io.txt")):
        return ["did not finish: " + (bad[0][:230] if bad else "see build/pins/%s/vivado.log" % site)], ""
    got = {q[0]: q[1:] for q in (ln.rstrip("\n").split("|") for ln in open(os.path.join(d, "io.txt")))}
    banks = collections.defaultdict(set)
    for n, (pin, std, note) in ports.items():
        g = got.get(n)
        if not g or g[0] != pin or g[2] != std:
            bad.append("%s: %s on %s asked, %s made" % (n, std, pin, g))
            continue
        banks[g[1], g[5]].add(std)
        if VOLTS[std] != vadj:
            bad.append("%s: %s in a bank at %.1f V" % (n, std, vadj))
        m = re.search(r"; N on (\S+)", note)
        if m and (got[n[:-2] + "_n"][0] != m.group(1) or g[4] != m.group(1)):
            bad.append("%s: its partner is %s by the notes, %s on the chip" % (n, m.group(1), g[4]))
    rows = re.findall(r"^\| (\S+)\s+\| (Error|Critical Warning|Warning|Advisory)\s+\| (.*?)\s*\| (\d+)", open(os.path.join(d, "drc.rpt")).read(), re.M)
    bad += ["rule check: %s %s (%s)" % (r[0], r[2], r[3]) for r in rows if r[1] in ("Error", "Critical Warning")]
    t = open(os.path.join(d, "timing.rpt")).read()
    ref, dco = got["ref_clk_p"], got["adc_dco"]
    return bad, "%d ports in banks %s; REF_CLK on %s (%s), the converter's clock on %s (%s); rule check: %s%s" % (
        len(got), ", ".join("%s (%s)" % k for k in sorted(banks)), ref[0], ref[3], dco[0], dco[3], ", ".join("%s %s x%s" % (r[1].lower(), r[0], r[3]) for r in rows) or "nothing",
        "" if "All user specified timing constraints are met" in t else "; TIMING NOT MET")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("site", nargs="*"), ap.add_argument("--vivado", default=os.environ.get("VIVADO", "vivado"))
    a = ap.parse_args()
    fails = 0
    for s in a.site or list(PART):
        bad, words = try_site(s, a.vivado)
        fails += bool(bad)
        print("%-15s %-22s %s" % (s, PART[s], words if not bad else "FAIL"), flush=True)
        for b in bad[:12]:
            print("    " + b, flush=True)
    print("pins_vivado: %d sites, %d with a fault" % (len(a.site or PART), fails))
    return bool(fails)


if __name__ == "__main__":
    sys.exit(main())
