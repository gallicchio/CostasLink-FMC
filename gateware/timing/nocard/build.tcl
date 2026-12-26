# build.tcl - the station's time on a ZCU102 without a card. Vivado 2022.1, with a licence for the xczu9eg:
#   vivado -mode batch -source gateware/timing/nocard/build.tcl -tclargs [build folder, default build/zcu102_timing/vivado] [taps looked at in a CARRY8: 4, or 8 for clfmc_zcu102_timing_per8.bit]
# Everything stays in the build folder's parent, build/zcu102_timing: nothing goes to build/out.
set here [file dirname [file normalize [info script]]]
set up   [file dirname $here]
set root [file dirname [file dirname $up]]
set bdir [expr {[llength $argv] > 0 ? [file normalize [lindex $argv 0]] : "$root/build/zcu102_timing/vivado"}]
set_param general.maxThreads 4
create_project nocard $bdir -part xczu9eg-ffvb1156-2-e -force
# ---- the processor: its low-power AXI port, 32 bits wide, at 0x8000_0000. A running Linux keeps the port widths that its boot image has set: this port at 32 bits is proven on
# these boards; the full-power ports come up 128 bits wide (AMD's psu_init for the ZCU102). The port runs on the gateware's own clock, not on PL0.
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
connect_bd_net [get_bd_ports axi_clk] [get_bd_pins ps/maxihpm0_lpd_aclk] [get_bd_pins rst/slowest_sync_clk] [get_bd_pins ic/ACLK] [get_bd_pins ic/S00_ACLK] [get_bd_pins ic/M00_ACLK]
connect_bd_net [get_bd_pins ps/pl_resetn0] [get_bd_pins rst/ext_reset_in]
connect_bd_net [get_bd_ports clk_ok] [get_bd_pins rst/dcm_locked]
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
set rtl [concat [glob $up/rtl/*.v] $up/../bringup/rtl/cdc.v $here/nocard_core.v]
add_files -norecurse [concat $rtl $here/nocard_top.v]
set_property file_type SystemVerilog [get_files $rtl]
add_files -fileset constrs_1 -norecurse [list $here/nocard.xdc $here/nocard_late.tcl]
set_property used_in_synthesis false [get_files nocard_late.tcl]
set_property top nocard_top [current_fileset]
set per [expr {[llength $argv] > 1 ? [lindex $argv 1] : 4}]
set_property generic PER=$per [current_fileset]
update_compile_order -fileset sources_1
launch_runs synth_1 -jobs 4
wait_on_run synth_1
if {[get_property PROGRESS [get_runs synth_1]] != "100%"} { error "synthesis failed" }
set_property STEPS.WRITE_BITSTREAM.ARGS.BIN_FILE true [get_runs impl_1]
launch_runs impl_1 -to_step write_bitstream -jobs 4
wait_on_run impl_1
if {[get_property PROGRESS [get_runs impl_1]] != "100%"} { error "implementation failed" }
open_run impl_1
set out [file dirname $bdir]/clfmc_zcu102_timing[expr {$per == 4 ? "" : "_per$per"}]
report_timing_summary -file $out.timing.rpt
report_utilization -hierarchical -file $out.use.rpt
report_cdc -details -file $out.cdc.rpt
report_methodology -file $out.methodology.rpt
report_io -file $out.io.rpt
report_drc -file $out.drc.rpt
report_clocks -file $out.clocks.rpt
report_clock_utilization -file $out.clockuse.rpt
# the pins, read back from the routed design: every package pin that any port uses, and how each bank stands
set f [open $out.pins.txt w]
foreach p [lsort [get_ports]] {
    set s [get_sites -of_objects [get_package_pins -of_objects $p]]
    puts $f [format "%-12s %-5s bank %-3s %-4s %-12s vcco %-4s" $p [get_property PACKAGE_PIN $p] [get_property BANK [get_package_pins -of_objects $p]] [get_property DIRECTION $p] [get_property IOSTANDARD $p] \
        [get_property VCCO $p]]
}
foreach b {64 65 66 67} { puts $f "bank $b: [get_ports -quiet -of_objects [get_package_pins -quiet -of_objects [get_iobanks $b]]]" }
puts $f "transceivers used: [llength [get_cells -quiet -hierarchical -filter {REF_NAME =~ GTHE4*}]]"
puts $f "unused pins: [get_property BITSTREAM.CONFIG.UNUSEDPIN [current_design]]"
close $f
foreach run {synth_1 impl_1} {
    set f [open $bdir/nocard.runs/$run/runme.log]; set log [read $f]; close $f
    foreach l [regexp -all -inline -line {^CRITICAL WARNING.*$} $log] { puts "BUILD $l"; set stop 1 }
}
if {[info exists stop]} { error "critical warnings: nothing copied" }
set wns [get_property SLACK [get_timing_paths -max_paths 1 -nworst 1 -setup]]
set whs [get_property SLACK [get_timing_paths -max_paths 1 -nworst 1 -hold]]
puts "BUILD WNS $wns ns, WHS $whs ns"
if {$wns < 0 || $whs < 0} { error "timing not met: nothing copied" }
foreach e {bit bin} { file copy -force $bdir/nocard.runs/impl_1/nocard_top.$e $out.$e }
puts "BUILD wrote $out.bit"
