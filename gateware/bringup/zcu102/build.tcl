# build.tcl - the ZCU102's bitstream from nothing, for connector J5 (HPC0). Vivado 2022.1, with a licence for the xczu9eg:
#   vivado -mode batch -source gateware/bringup/zcu102/build.tcl -tclargs [build folder, default build/zcu102]
# Writes build/out/clfmc_zcu102.bit and .bin. A build that misses its timing leaves no bitstream.
set here [file dirname [file normalize [info script]]]
set up   [file dirname $here]
set root [file dirname [file dirname $up]]
set bdir [expr {[llength $argv] > 0 ? [file normalize [lindex $argv 0]] : "$root/build/zcu102"}]
set_param general.maxThreads 2
create_project clfmc_zcu102 $bdir -part xczu9eg-ffvb1156-2-e -force
# ---- the processor: its low-power AXI port, 32 bits wide, at 0x8000_0000, on the gateware's clock. A running Linux keeps the port widths of its boot image: this port is 32 bits wide
# there, the full-power ports are 128 (AMD's psu_init for the ZCU102).
create_bd_design ps
set ps [create_bd_cell -type ip -vlnv xilinx.com:ip:zynq_ultra_ps_e ps]
set_property -dict [list CONFIG.PSU__USE__M_AXI_GP0 0 CONFIG.PSU__USE__M_AXI_GP1 0 CONFIG.PSU__USE__M_AXI_GP2 1 CONFIG.PSU__MAXIGP2__DATA_WIDTH 32 \
    CONFIG.PSU__FPGA_PL0_ENABLE 1 CONFIG.PSU__CRL_APB__PL0_REF_CTRL__FREQMHZ 100 CONFIG.PSU__USE__IRQ0 0] $ps
set rst [create_bd_cell -type ip -vlnv xilinx.com:ip:proc_sys_reset rst]
set ic  [create_bd_cell -type ip -vlnv xilinx.com:ip:axi_interconnect ic]
set_property CONFIG.NUM_MI 1 $ic
create_bd_port -dir I -type clk axi_clk
set_property CONFIG.FREQ_HZ 100000000 [get_bd_ports axi_clk]
create_bd_port -dir I clk_ok
create_bd_port -dir O -type rst aresetn
create_bd_intf_port -mode Master -vlnv xilinx.com:interface:aximm_rtl:1.0 M_AXI_REG
set_property -dict [list CONFIG.PROTOCOL AXI4LITE CONFIG.ADDR_WIDTH 32 CONFIG.DATA_WIDTH 32] [get_bd_intf_ports M_AXI_REG]
connect_bd_net [get_bd_ports clk_ok] [get_bd_pins rst/dcm_locked]
connect_bd_net [get_bd_ports axi_clk] [get_bd_pins ps/maxihpm0_lpd_aclk] [get_bd_pins rst/slowest_sync_clk] [get_bd_pins ic/ACLK] [get_bd_pins ic/S00_ACLK] [get_bd_pins ic/M00_ACLK]
connect_bd_net [get_bd_pins ps/pl_resetn0] [get_bd_pins rst/ext_reset_in]
connect_bd_net [get_bd_pins rst/interconnect_aresetn] [get_bd_pins ic/ARESETN]
connect_bd_net [get_bd_pins rst/peripheral_aresetn] [get_bd_ports aresetn] [get_bd_pins ic/S00_ARESETN] [get_bd_pins ic/M00_ARESETN]
connect_bd_intf_net [get_bd_intf_pins ps/M_AXI_HPM0_LPD] [get_bd_intf_pins ic/S00_AXI]
connect_bd_intf_net [get_bd_intf_pins ic/M00_AXI] [get_bd_intf_ports M_AXI_REG]
set_property CONFIG.ASSOCIATED_BUSIF M_AXI_REG [get_bd_ports axi_clk]
set_property CONFIG.ASSOCIATED_RESET aresetn [get_bd_ports axi_clk]
assign_bd_address -offset 0x80000000 -range 0x00010000 -target_address_space [get_bd_addr_spaces ps/Data] [get_bd_addr_segs M_AXI_REG/Reg]
validate_bd_design
save_bd_design
generate_target all [get_files ps.bd]
add_files -norecurse [make_wrapper -files [get_files ps.bd] -top]
# ---- ours
add_files -norecurse [concat [glob $up/rtl/*.v] $root/gateware/fastpath/answers.v $root/gateware/fastpath/settle.v $here/zcu_top.v]
set_property file_type SystemVerilog [get_files -of_objects [get_filesets sources_1] $up/rtl/*.v]     ;# for its size casts; Vivado takes a .v for Verilog-2001
add_files -fileset constrs_1 -norecurse [list $root/gateware/constraints/zcu102_j5_hpc0.xdc $here/zcu.xdc $here/zcu_cdc.xdc $here/zcu_fast.xdc]
set_property used_in_synthesis false [get_files {zcu_cdc.xdc zcu_fast.xdc}]
set_property top zcu_top [current_fileset]
update_compile_order -fileset sources_1
launch_runs synth_1 -jobs 3
wait_on_run synth_1
if {[get_property PROGRESS [get_runs synth_1]] != "100%"} { error "synthesis failed" }
set_property STEPS.WRITE_BITSTREAM.ARGS.BIN_FILE true [get_runs impl_1]
launch_runs impl_1 -to_step write_bitstream -jobs 3
wait_on_run impl_1
if {[get_property PROGRESS [get_runs impl_1]] != "100%"} { error "implementation failed" }
open_run impl_1
# a constraint that Vivado did not understand is only a "critical warning" to it, and the design is built without
foreach run {synth_1 impl_1} {
    set f [open $bdir/clfmc_zcu102.runs/$run/runme.log]; set log [read $f]; close $f
    foreach l [regexp -all -inline -line {^CRITICAL WARNING.*$} $log] { puts "BUILD $l"; set stop 1 }
}
if {[info exists stop]} { error "critical warnings: nothing copied" }
set out $root/build/out/clfmc_zcu102
file mkdir [file dirname $out]
set wns [get_property SLACK [get_timing_paths -max_paths 1 -nworst 1 -setup]]
set whs [get_property SLACK [get_timing_paths -max_paths 1 -nworst 1 -hold]]
report_timing_summary -file $out.timing.rpt
report_timing -from [get_ports adc_d*] -max_paths 16 -delay_type min_max -file $out.adc.rpt
report_utilization -hierarchical -file $out.use.rpt
report_cdc -details -file $out.cdc.rpt
report_methodology -file $out.methodology.rpt
report_io -file $out.io.rpt
report_drc -file $out.drc.rpt
puts "BUILD WNS $wns ns, WHS $whs ns"
# the clockless answer: every one of the 64 ways from a comparator's pin to a transmit pin has to be there, and its worst is what the turnaround counts
report_timing -from [get_ports {iw*_p qw*_p}] -to [get_ports {txi*_p txq*_p}] -max_paths 64 -file $out.fast.rpt
foreach t {max min} { set p [get_timing_paths -delay_type $t -from [get_ports {iw*_p qw*_p}] -to [get_ports {txi*_p txq*_p}] -max_paths 1 -nworst 1]
    if {$p eq ""} { error "no clockless way from the comparators to the pairs" }
    puts "BUILD comparator pin to transmit pin, $t: [get_property DATAPATH_DELAY $p] ns, slack [get_property SLACK $p]" }
foreach t {setup hold} { puts "BUILD the converter's bus, $t: [get_property SLACK [get_timing_paths -from [get_ports adc_d*] -max_paths 1 -nworst 1 -$t]] ns" }
if {$wns < 0 || $whs < 0} { error "timing not met: nothing copied" }
foreach e {bit bin} { file copy -force $bdir/clfmc_zcu102.runs/impl_1/zcu_top.$e $out.$e }
puts "BUILD wrote $out.bit"
