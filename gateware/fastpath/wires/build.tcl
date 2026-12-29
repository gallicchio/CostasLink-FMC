# build.tcl - wires_top.v for the ZCU102, Vivado 2022.1:   vivado -mode batch -source gateware/fastpath/wires/build.tcl
# Everything stays in build/wires. It ends with wires_pulldown.bin, the design, and wires_pullup.bin, the same routed design with the pins' weak pulls the other way: for the look before anything drives.
set here [file dirname [file normalize [info script]]]
set root [file normalize $here/../../..]
set bdir $root/build/wires/vivado
set_param general.maxThreads 4
set f [open $root/gateware/timing/nocard/build.tcl]; set t [read $f]; close $f
set a [string first "create_project" $t]; set b [string first "# ---- ours" $t]
eval [string range $t $a [expr {$b - 1}]]
add_files -norecurse [list $here/wires_core.v $here/wires_top.v $root/gateware/bringup/rtl/axil_regs.v]
add_files -fileset constrs_1 -norecurse [list $here/wires.xdc $here/pins.xdc $here/wires_late.tcl]
set_property used_in_synthesis false [get_files wires_late.tcl]
set_property top wires_top [current_fileset]
update_compile_order -fileset sources_1
launch_runs synth_1 -jobs 4
wait_on_run synth_1
if {[get_property PROGRESS [get_runs synth_1]] != "100%"} { error "synthesis failed" }
launch_runs impl_1 -to_step route_design -jobs 4
wait_on_run impl_1
if {[get_property PROGRESS [get_runs impl_1]] != "100%"} { error "implementation failed" }
open_run impl_1
set out $root/build/wires/wires
report_timing_summary -file $out.timing.rpt
report_io -file $out.io.rpt
report_drc -file $out.drc.rpt
set wns [get_property SLACK [get_timing_paths -max_paths 1 -nworst 1 -setup]]; set whs [get_property SLACK [get_timing_paths -max_paths 1 -nworst 1 -hold]]
puts "BUILD WNS $wns ns, WHS $whs ns"
foreach run {synth_1 impl_1} {
    set f [open $bdir/nocard.runs/$run/runme.log]; set log [read $f]; close $f
    foreach l [regexp -all -inline -line {^CRITICAL WARNING.*$} $log] { puts "BUILD $l"; set stop 1 }
}
if {[info exists stop]} { error "critical warnings: no file written" }
if {$whs < 0} { error "hold not met: no file written" }
write_bitstream -force -bin_file ${out}_pulldown.bit
set_property PULLTYPE PULLUP [get_ports {pad[0] pad[1] pad[2] pad[3] pad[4] pad[5] pad[6] pad[7] pad[8] pad[9] pad[10] pad[11] pad[12] pad[13] pad[14] pad[15] pad[16] pad[17] pad[18] pad[19] pad[20] pad[21] pad[22] pad[23] pad[24] pad[25] pad[26] pad[27] pad[28] pad[29] pad[30] pad[31] pad[32] pad[33]}]
write_bitstream -force -bin_file ${out}_pullup.bit
puts "BUILD wrote $out"
