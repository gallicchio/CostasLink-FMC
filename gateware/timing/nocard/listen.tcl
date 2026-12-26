# listen.tcl - looks at four pins of the empty connector J5 (listen_top.v), with pull-ups and with pull-downs. Vivado 2022.1, with a licence for the xczu9eg:
#   vivado -mode batch -source gateware/timing/nocard/listen.tcl
# Everything stays in the build folder's parent, build/zcu102_timing: nothing goes to build/out.
set here [file dirname [file normalize [info script]]]
set up   [file dirname $here]
set root [file dirname [file dirname $up]]
set bdir [expr {[llength $argv] > 0 ? [file normalize [lindex $argv 0]] : "$root/build/zcu102_timing/vivado_listen"}]
set_param general.maxThreads 4
create_project listen $bdir -part xczu9eg-ffvb1156-2-e -force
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
set src [list $up/../bringup/rtl/cdc.v $up/../bringup/rtl/axil_regs.v $here/listen_top.v]
add_files -norecurse $src
add_files -fileset constrs_1 -norecurse [list $here/listen.xdc]
set_property top listen_top [current_fileset]
update_compile_order -fileset sources_1
launch_runs synth_1 -jobs 4
wait_on_run synth_1
if {[get_property PROGRESS [get_runs synth_1]] != "100%"} { error "synthesis failed" }
launch_runs impl_1 -to_step route_design -jobs 4
wait_on_run impl_1
open_run impl_1
set out [file dirname $bdir]
report_io -file $out/listen.io.rpt
set wns [get_property SLACK [get_timing_paths -max_paths 1 -nworst 1 -setup]]
set whs [get_property SLACK [get_timing_paths -max_paths 1 -nworst 1 -hold]]
puts "BUILD WNS $wns ns, WHS $whs ns"
if {$wns < 0 || $whs < 0} { error "timing not met" }
foreach p {PULLDOWN PULLUP} {
    set_property PULLTYPE $p [get_ports {pin[*]}]
    foreach q [get_ports {pin[*]}] { puts "BUILD $p: $q [get_property PACKAGE_PIN $q] [get_property DIRECTION $q] [get_property PULLTYPE $q]" }
    write_bitstream -force -bin_file $out/listen_[string tolower $p].bit
}
