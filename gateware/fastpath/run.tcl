# Vivado, non-project: place and route the clockless path on one carrier site and report its pin-to-pin delays.
#   vivado -mode batch -source gateware/fastpath/run.tcl -tclargs <part> <site.xdc> <out dir> <slew and drive, or "">
set part [lindex $argv 0]; set xdc [lindex $argv 1]; set out [lindex $argv 2]
file mkdir $out
read_verilog [file join [file dirname [info script]] fastpath.v]
read_xdc $xdc
synth_design -top fastpath -part $part -flatten_hierarchy full
# every path constrained tightly, so the tools work on all of them and report them
set_max_delay -datapath_only 1.0 -from [all_inputs] -to [all_outputs]
opt_design
place_design
phys_opt_design
route_design
set fh [open [file join $out delays.txt] w]
puts $fh "part $part"
foreach {name from to} {
    "comparators to triggers"        {iw*_p qw*_p}        {trig*}
    "comparators to transmit pairs"  {iw*_p qw*_p}        {tx*_p}
    "detectors to transmit pairs"    {det_*_p}            {tx*_p}
    "detectors to I pairs"           {det_*_p}            {txi*_p}
    "detectors to Q pairs"           {det_*_p}            {txq*_p}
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
report_timing -from [get_ports iw1_p] -to [get_ports trig0] -delay_type max -path_type full -file [file join $out path_iw1_trig0.rpt]
report_timing -from [get_ports det_a_p] -to [all_outputs] -delay_type max -path_type full -file [file join $out path_det_tx.rpt]
report_utilization -file [file join $out util.rpt]
