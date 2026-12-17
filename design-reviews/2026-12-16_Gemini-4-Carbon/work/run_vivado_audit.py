#!/usr/bin/env python3
"""Run Vivado 2022.1 + iverilog verification across all 5 carrier sites:
1) Patched fastpath.v + run.tcl (timing + bitstream DRCs on all 5 sites)
2) Full-interface SelectIO + clocking check (all ports in each .xdc, including adc_dco + adc_d4..11 DDR + ref_clk + LVDS + SPI)
"""
import os
import subprocess
import sys

VIVADO = "~/Downloads/Xilinx/Vivado/2022.1/bin/vivado"
IVERILOG = "~/mudd/133electronics/icepi-zero-dac-adc/tools/oss-cad-suite/bin/iverilog"
VVP = "~/mudd/133electronics/icepi-zero-dac-adc/tools/oss-cad-suite/bin/vvp"

WORK = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(WORK, "..", "project"))
TMP = os.environ.get("TMPDIR", "/tmp")
VHOME = os.path.join(TMP, "vivado_home")
VOUT = os.path.join(TMP, "vivado_runs")
os.makedirs(VHOME, exist_ok=True)
os.makedirs(VOUT, exist_ok=True)

SITES = [
    ("zcu102_j5_hpc0", "xczu9eg-ffvb1156-2-e", True, True),
    ("zcu102_j4_hpc1", "xczu9eg-ffvb1156-2-e", True, False),
    ("zc706_j37_hpc",  "xc7z045ffg900-2",      False, True),
    ("zc706_j5_lpc",   "xc7z045ffg900-2",      False, True),
    ("zedboard_lpc",   "xc7z020clg484-1",      False, True),
]

# Write patched fastpath.v in TMP
with open(os.path.join(ROOT, "gateware", "fastpath", "fastpath.v")) as f:
    fp_v = f.read()
fp_patched = (fp_v
    .replace("det_a_p", "in0_p").replace("det_a_n", "in0_n")
    .replace("det_b_p", "in1_p").replace("det_b_n", "in1_n")
    .replace("trig0", "out0").replace("trig1", "out1")
    .replace("trig2", "out2").replace("trig3", "out3")
)
fp_patched_path = os.path.join(VOUT, "fastpath_patched.v")
with open(fp_patched_path, "w") as f:
    f.write(fp_patched)

# 1. Test patched fastpath with iverilog + vvp exhaustive 2048-vector testbench
tb_path = os.path.join(VOUT, "tb_fastpath.v")
with open(tb_path, "w") as f:
    f.write("""`timescale 1ns/1ps
module tb;
  reg [10:0] vec;
  wire [7:0] w = vec[7:0];
  wire sgn = vec[8], in0 = vec[9], in1 = vec[10];
  wire [3:0] txi_p, txi_n, txq_p, txq_n, out_se;
  fastpath dut (
    .iw1_p(w[0]), .iw1_n(~w[0]), .iw2_p(w[1]), .iw2_n(~w[1]),
    .iw3_p(w[2]), .iw3_n(~w[2]), .iw4_p(w[3]), .iw4_n(~w[3]),
    .qw1_p(w[4]), .qw1_n(~w[4]), .qw2_p(w[5]), .qw2_n(~w[5]),
    .qw3_p(w[6]), .qw3_n(~w[6]), .qw4_p(w[7]), .qw4_n(~w[7]),
    .sgn_i_p(sgn), .sgn_i_n(~sgn), .in0_p(in0), .in0_n(~in0), .in1_p(in1), .in1_n(~in1),
    .txi0_p(txi_p[0]), .txi0_n(txi_n[0]), .txi1_p(txi_p[1]), .txi1_n(txi_n[1]),
    .txi2_p(txi_p[2]), .txi2_n(txi_n[2]), .txi3_p(txi_p[3]), .txi3_n(txi_n[3]),
    .txq0_p(txq_p[0]), .txq0_n(txq_n[0]), .txq1_p(txq_p[1]), .txq1_n(txq_n[1]),
    .txq2_p(txq_p[2]), .txq2_n(txq_n[2]), .txq3_p(txq_p[3]), .txq3_n(txq_n[3]),
    .out0(out_se[0]), .out1(out_se[1]), .out2(out_se[2]), .out3(out_se[3])
  );
  integer k, errs;
  initial begin
    errs = 0;
    for (k = 0; k < 2048; k = k + 1) begin
      vec = k[10:0]; #1;
      if ((txi_p ^ txi_n) !== 4'hF || (txq_p ^ txq_n) !== 4'hF) errs = errs + 1;
      if (^out_se === 1'bx || ^txi_p === 1'bx || ^txq_p === 1'bx) errs = errs + 1;
    end
    $display("iverilog 2048-vector simulation complete, errs=%0d", errs);
    if (errs != 0) $finish(1);
    $finish(0);
  end
endmodule
module IBUFDS(input I, IB, output O); assign O = I; endmodule
module OBUFDS(input I, output O, OB); assign O = I; assign OB = ~I; endmodule
""")

vvp_out = os.path.join(VOUT, "tb.vvp")
subprocess.run([IVERILOG, "-g2012", "-Wall", "-o", vvp_out, tb_path, fp_patched_path], check=True)
res = subprocess.run([VVP, vvp_out], capture_output=True, text=True, check=True)
print("=== IVERILOG SIMULATION ===")
print(res.stdout.strip())

# 2. Build ONE single Vivado Tcl batch script that runs ALL 5 sites for BOTH patched fastpath AND full-interface check!
# Running all 10 designs in a single Vivado process avoids 10x JVM/Vivado startup overhead!
def make_full_io_verilog(usplus, has_la30_33):
    extra_ports = ""
    extra_bufs = ""
    extra_xor = ""
    extra_out = ""
    if has_la30_33:
        extra_ports = """    input  wire in4_p, in4_n, in5_p, in5_n, in6_p, in6_n,
    output wire out4, out5,"""
        extra_bufs = """    wire in4, in5, in6;
    IBUFDS bi4 (.I(in4_p), .IB(in4_n), .O(in4));
    IBUFDS bi5 (.I(in5_p), .IB(in5_n), .O(in5));
    IBUFDS bi6 (.I(in6_p), .IB(in6_n), .O(in6));"""
        extra_xor = " ^ in4 ^ in5 ^ in6"
        extra_out = """    assign out4 = r_ref[4];
    assign out5 = r_ref[5];"""
    iddr_inst = "\n".join(
        f"    IDDRE1 #(.DDR_CLK_EDGE(\"SAME_EDGE_PIPELINED\")) u_iddr{b} (.Q1(q_rise[{b-4}]), .Q2(q_fall[{b-4}]), .C(dco_clk), .CB(~dco_clk), .D(adc_d[{b}]), .R(1'b0));"
        if usplus else
        f"    IDDR #(.DDR_CLK_EDGE(\"SAME_EDGE_PIPELINED\")) u_iddr{b} (.Q1(q_rise[{b-4}]), .Q2(q_fall[{b-4}]), .C(dco_clk), .CE(1'b1), .D(adc_d[{b}]), .R(1'b0), .S(1'b0));"
        for b in range(4, 12)
    )
    return f"""module full_io (
    input  wire iw1_p, iw1_n, iw2_p, iw2_n, iw3_p, iw3_n, iw4_p, iw4_n,
    input  wire qw1_p, qw1_n, qw2_p, qw2_n, qw3_p, qw3_n, qw4_p, qw4_n,
    input  wire sgn_i_p, sgn_i_n,
    input  wire in0_p, in0_n, in1_p, in1_n, in2_p, in2_n, in3_p, in3_n,
{extra_ports}
    input  wire ref_clk_p, ref_clk_n,
    input  wire adc_dco,
    input  wire adc_d4, adc_d5, adc_d6, adc_d7, adc_d8, adc_d9, adc_d10, adc_d11,
    input  wire spi_miso,
    output wire spi_sclk, spi_mosi, loop_hold, tx_enable, spi_cs_strobe,
    output wire out0, out1, out2, out3,
    output wire txi0_p, txi0_n, txi1_p, txi1_n, txi2_p, txi2_n, txi3_p, txi3_n,
    output wire txq0_p, txq0_n, txq1_p, txq1_n, txq2_p, txq2_n, txq3_p, txq3_n
);
    wire [7:0] w;
    wire sgn, in0, in1, in2, in3;
    IBUFDS b0 (.I(iw1_p), .IB(iw1_n), .O(w[0]));
    IBUFDS b1 (.I(iw2_p), .IB(iw2_n), .O(w[1]));
    IBUFDS b2 (.I(iw3_p), .IB(iw3_n), .O(w[2]));
    IBUFDS b3 (.I(iw4_p), .IB(iw4_n), .O(w[3]));
    IBUFDS b4 (.I(qw1_p), .IB(qw1_n), .O(w[4]));
    IBUFDS b5 (.I(qw2_p), .IB(qw2_n), .O(w[5]));
    IBUFDS b6 (.I(qw3_p), .IB(qw3_n), .O(w[6]));
    IBUFDS b7 (.I(qw4_p), .IB(qw4_n), .O(w[7]));
    IBUFDS b8 (.I(sgn_i_p), .IB(sgn_i_n), .O(sgn));
    IBUFDS bi0 (.I(in0_p), .IB(in0_n), .O(in0));
    IBUFDS bi1 (.I(in1_p), .IB(in1_n), .O(in1));
    IBUFDS bi2 (.I(in2_p), .IB(in2_n), .O(in2));
    IBUFDS bi3 (.I(in3_p), .IB(in3_n), .O(in3));
{extra_bufs}
    wire ref_ibuf, ref_clk;
    IBUFDS bref (.I(ref_clk_p), .IB(ref_clk_n), .O(ref_ibuf));
    BUFG bg_ref (.I(ref_ibuf), .O(ref_clk));

    wire dco_ibuf, dco_clk;
    IBUF bdco (.I(adc_dco), .O(dco_ibuf));
    BUFG bg_dco (.I(dco_ibuf), .O(dco_clk));

    wire [11:4] adc_d = {{adc_d11, adc_d10, adc_d9, adc_d8, adc_d7, adc_d6, adc_d5, adc_d4}};
    wire [7:0] q_rise, q_fall;
{iddr_inst}
    reg [7:0] r_adc = 8'h0;
    always @(posedge dco_clk) r_adc <= q_rise ^ q_fall;

    reg [7:0] r_ref = 8'h0;
    wire fold = (^w) ^ sgn ^ in0 ^ in1 ^ in2 ^ in3 ^ spi_miso{extra_xor} ^ (^r_adc);
    always @(posedge ref_clk) r_ref <= {{r_ref[6:0], fold}};

    assign {{out3, out2, out1, out0}} = r_ref[3:0];
{extra_out}
    assign spi_sclk = r_ref[0];
    assign spi_mosi = r_ref[1];
    assign loop_hold = r_ref[2];
    assign tx_enable = r_ref[3];
    assign spi_cs_strobe = r_ref[4];

    OBUFDS o0 (.I(r_ref[0] ^ w[0]), .O(txi0_p), .OB(txi0_n));
    OBUFDS o1 (.I(r_ref[1] ^ w[1]), .O(txi1_p), .OB(txi1_n));
    OBUFDS o2 (.I(r_ref[2] ^ w[2]), .O(txi2_p), .OB(txi2_n));
    OBUFDS o3 (.I(r_ref[3] ^ w[3]), .O(txi3_p), .OB(txi3_n));
    OBUFDS o4 (.I(r_ref[4] ^ w[4]), .O(txq0_p), .OB(txq0_n));
    OBUFDS o5 (.I(r_ref[5] ^ w[5]), .O(txq1_p), .OB(txq1_n));
    OBUFDS o6 (.I(r_ref[6] ^ w[6]), .O(txq2_p), .OB(txq2_n));
    OBUFDS o7 (.I(r_ref[7] ^ w[7]), .O(txq3_p), .OB(txq3_n));
endmodule
"""

tcl_lines = []
for site, part, usplus, has_la30_33 in SITES:
    xdc = os.path.join(ROOT, "gateware", "constraints", f"{site}.xdc")
    sdir = os.path.join(VOUT, site)
    os.makedirs(sdir, exist_ok=True)
    fio_v = os.path.join(sdir, "full_io.v")
    with open(fio_v, "w") as f:
        f.write(make_full_io_verilog(usplus, has_la30_33))

    # A. Patched fastpath run + package pin database audit
    tcl_lines.append(f"""
puts "=== SITE {site} ({part}) : PACKAGE PIN & FASTPATH ==="
if {{[catch {{
    link_design -part {part} -name pkg_{site}
    set pfh [open "{sdir}/pkg_pins.txt" w]
    foreach p [get_package_pins] {{
        set bank [get_property BANK $p]
        if {{$bank ne ""}} {{
            puts $pfh "[get_property NAME $p]|$bank|[get_property PIN_FUNC $p]|[get_property IS_GLOBAL_CLK $p]|[get_property IS_CLK_CAPABLE $p]|[get_property DIFF_PAIR_PIN $p]"
        }}
    }}
    close $pfh
    set bfh [open "{sdir}/iobanks.txt" w]
    foreach b [get_iobanks] {{
        puts $bfh "[get_property NAME $b]|[get_property BANK_TYPE $b]"
    }}
    close $bfh
    close_design
}} err]}} {{
    puts "PKG {site} INFO: $err"
    catch {{close_design}}
}}

if {{[catch {{
    read_verilog "{fp_patched_path}"
    read_xdc "{xdc}"
    synth_design -top fastpath -part {part} -flatten_hierarchy full
    set_max_delay -datapath_only 1.0 -from [all_inputs] -to [all_outputs]
    opt_design
    place_design
    phys_opt_design
    route_design
    report_drc -checks [get_drc_checks {{NSTD-1 UCIO-1 BIVC-1 PLIO-* IOSR-*}}] -file "{sdir}/fp_drc.rpt"
    report_drc -ruledecks {{bitstream_checks}} -file "{sdir}/fp_bit_drc.rpt"
    set fh [open "{sdir}/delays.txt" w]
    puts $fh "site {site} part {part}"
    foreach {{name from to}} {{
        "comparators to out0..3"         {{iw*_p qw*_p}}        {{out*}}
        "comparators to transmit pairs"  {{iw*_p qw*_p}}        {{tx*_p}}
        "in0..1 to transmit pairs"       {{in0_p in1_p}}        {{tx*_p}}
        "in0..1 to I pairs"              {{in0_p in1_p}}        {{txi*_p}}
        "in0..1 to Q pairs"              {{in0_p in1_p}}        {{txq*_p}}
    }} {{
        set ps [get_timing_paths -from [get_ports $from] -to [get_ports $to] -delay_type max -max_paths 200 -nworst 1]
        set dmax 0; set dmin 1e9
        foreach p $ps {{ set d [get_property DATAPATH_DELAY $p]; if {{$d > $dmax}} {{set dmax $d}}; if {{$d < $dmin}} {{set dmin $d}} }}
        set pf [get_timing_paths -from [get_ports $from] -to [get_ports $to] -delay_type min -max_paths 200 -nworst 1]
        set fmin 1e9; set fmax 0
        foreach p $pf {{ set d [get_property DATAPATH_DELAY $p]; if {{$d < $fmin}} {{set fmin $d}}; if {{$d > $fmax}} {{set fmax $d}} }}
        puts $fh [format "%-32s slow corner %.3f to %.3f ns over %d paths; fast corner %.3f to %.3f ns" $name $dmin $dmax [llength $ps] $fmin $fmax]
    }}
    close $fh
    close_design
}} err]}} {{
    puts "FASTPATH {site} ERROR: $err"
    catch {{close_design}}
}}
""")

    # B. Full-IO + Clocking check
    tcl_lines.append(f"""
puts "=== SITE {site} ({part}) : FULL IO + CLOCKING ==="
read_verilog "{fio_v}"
read_xdc "{xdc}"
if {{[catch {{
    synth_design -top full_io -part {part}
    create_clock -name ref_clk -period 40.0 [get_ports ref_clk_p]
    create_clock -name adc_dco -period 12.5 [get_ports adc_dco]
    set_clock_groups -asynchronous -group [get_clocks ref_clk] -group [get_clocks adc_dco]
    opt_design
    place_design
    route_design
    report_drc -ruledecks {{default bitstream_checks}} -file "{sdir}/full_io_drc.rpt"
    report_io -file "{sdir}/full_io_pins.rpt"
    report_clock_utilization -file "{sdir}/full_io_clocks.rpt"
    puts "FULL_IO {site}: ROUTE + DRC COMPLETE"
}} err]}} {{
    puts "FULL_IO {site} ERROR: $err"
}}
catch {{close_design}}
""")

batch_tcl = os.path.join(VOUT, "run_all.tcl")
with open(batch_tcl, "w") as f:
    f.write("\n".join(tcl_lines))

env = os.environ.copy()
orig_home = env.get("HOME", "")
if orig_home and os.path.isdir(os.path.join(orig_home, ".Xilinx")):
    env["XILINXD_LICENSE_FILE"] = os.path.join(orig_home, ".Xilinx")
env["HOME"] = VHOME
env["XILINX_LOCAL_USER_DATA"] = "no"
log_path = os.path.join(WORK, "vivado_all_sites.log")
with open(log_path, "w") as lf:
    rc = subprocess.call([VIVADO, "-mode", "batch", "-nojournal", "-nolog", "-source", batch_tcl],
                         stdout=lf, stderr=subprocess.STDOUT, env=env)
print(f"Vivado batch rc={rc}")

# Summarize delays and DRC findings
out_summary = os.path.join(WORK, "vivado_summary.txt")
with open(out_summary, "w") as sf:
    for site, part, _, _ in SITES:
        sdir = os.path.join(VOUT, site)
        sf.write(f"================ {site} ({part}) ================\n")
        dfile = os.path.join(sdir, "delays.txt")
        if os.path.exists(dfile):
            sf.write(open(dfile).read() + "\n")
        for rname in ("fp_bit_drc.rpt", "full_io_drc.rpt"):
            rp = os.path.join(sdir, rname)
            if os.path.exists(rp):
                txt = open(rp).read()
                for line in txt.splitlines():
                    if any(k in line for k in ("Error", "Warning", "Critical", "Violations found", "NSTD", "UCIO", "BIVC", "PLIO", "IOSR", "PLCK", "REQP")):
                        sf.write(f"  [{rname}] {line}\n")
print("Wrote", out_summary)
