# The same clockless path on a Kria K26 (XCK26), which has no FMC map yet: the pins are put by this script as our
# own carrier would put them, the challenge leg in one HP bank and the answer leg in another.
#   vivado -mode batch -source gateware/fastpath/run_k26.tcl -tclargs <out dir> <challenge bank> <answer bank>
set out [lindex $argv 0]; set bc [lindex $argv 1]; set ba [lindex $argv 2]
file mkdir $out
read_verilog [file join [file dirname [info script]] fastpath.v]
synth_design -top fastpath -part xck26-sfvc784-2LV-c -flatten_hierarchy full
proc pairs {bank} { return [lsort [get_package_pins -filter "BANK == $bank && PIN_FUNC =~ IO_L*P_*"]] }
set pc [pairs $bc]; set pa [pairs $ba]
set i 0
foreach s {iw1 iw2 iw3 iw4 qw1 qw2 qw3 qw4 sgn_i} {
    set_property -dict [list PACKAGE_PIN [lindex $pc $i] IOSTANDARD LVDS DIFF_TERM_ADV TERM_100] [get_ports ${s}_p]
    incr i
}
foreach s {trig0 trig1 trig2 trig3} {
    set_property -dict [list PACKAGE_PIN [lindex $pc $i] IOSTANDARD LVCMOS18] [get_ports $s]
    incr i
}
set i 0
foreach s {det_a det_b} {
    set_property -dict [list PACKAGE_PIN [lindex $pa $i] IOSTANDARD LVDS DIFF_TERM_ADV TERM_100] [get_ports ${s}_p]
    incr i
}
foreach s {txi0 txi1 txi2 txi3 txq0 txq1 txq2 txq3} {
    set_property -dict [list PACKAGE_PIN [lindex $pa $i] IOSTANDARD LVDS] [get_ports ${s}_p]
    incr i
}
set_max_delay -datapath_only 1.0 -from [all_inputs] -to [all_outputs]
opt_design
place_design
phys_opt_design
route_design
set fh [open [file join $out delays.txt] w]
puts $fh "part xck26-sfvc784-2LV-c, challenge leg in bank $bc ([llength $pc] pairs), answer leg in bank $ba ([llength $pa] pairs)"
foreach {name from to} {
    "comparators to triggers"        {iw*_p qw*_p}        {trig*}
    "comparators to transmit pairs"  {iw*_p qw*_p}        {tx*_p}
    "detectors to transmit pairs"    {det_*_p}            {tx*_p}
} {
    set ps [get_timing_paths -from [get_ports $from] -to [get_ports $to] -delay_type max -max_paths 200 -nworst 1]
    set dmax 0; set dmin 1e9
    foreach p $ps { set d [get_property DATAPATH_DELAY $p]; if {$d > $dmax} {set dmax $d}; if {$d < $dmin} {set dmin $d} }
    set pf [get_timing_paths -from [get_ports $from] -to [get_ports $to] -delay_type min -max_paths 200 -nworst 1]
    set fmin 1e9; set fmax 0
    foreach p $pf { set d [get_property DATAPATH_DELAY $p]; if {$d < $fmin} {set fmin $d}; if {$d > $fmax} {set fmax $d} }
    puts $fh [format "%-32s slow corner %.3f to %.3f ns over %d paths; fast corner %.3f to %.3f ns" $name $dmin $dmax [llength $ps] $fmin $fmax]
}
close $fh
