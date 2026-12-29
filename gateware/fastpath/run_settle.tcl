# Vivado, non-project: the clockless path with its settling delay (settle.v, fastpath_settle.v) on one carrier site, and what each setting costs there.
#   vivado -mode batch -source gateware/fastpath/run_settle.tcl -tclargs <part> <site.xdc> <out dir> [link]
# link: fastpath_link.v instead, with the table that software fills (answers.v) and the silence after an answer (quiet.v).
set part [lindex $argv 0]; set xdc [lindex $argv 1]; set out [lindex $argv 2]
file mkdir $out
set here [file dirname [info script]]
set link [expr {[lindex $argv 3] eq "link"}]
set top [expr {$link ? "fastpath_link" : "fastpath_settle"}]
read_verilog [list [file join $here settle.v] [file join $here $top.v]]
if {$link} { read_verilog [list [file join $here answers.v] [file join $here quiet.v]] }
read_xdc $xdc
synth_design -top $top -part $part -flatten_hierarchy none
set S u_settle
set N 24
# the three loops are meant: the held answers, the ring's hold, and the ring that measures the chain. Timing analysis is told where to cut them.
set_property ALLOW_COMBINATORIAL_LOOPS TRUE [get_nets -of_objects [get_pins "$S/an[*].u_q/O"]]
set_property ALLOW_COMBINATORIAL_LOOPS TRUE [get_nets -of_objects [get_pins "$S/st[*].u/O $S/u_away/O $S/u_hold/O"]]
set_disable_timing -from I2 -to O [get_cells "$S/an[*].u_q"]
set_disable_timing -from I5 -to O [get_cells "$S/u_away"]
set_disable_timing -from I2 -to O [get_cells "$S/u_hold"]
create_clock -name tck -period 50 [get_pins u_bscan/TCK]
create_clock -name upd -period 50 [get_pins u_bscan/UPDATE]
if {$link} { create_clock -name quiet -period 4 [get_pins u_start/CFGMCLK] }
create_clock -name osc -period 2 [get_pins u_osc_g/O]
set_clock_groups -asynchronous -group tck -group upd -group osc {*}[expr {$link ? {-group quiet} : {}}]
set_false_path -from [get_cells "start_reg[*] plain_reg ring_reg"]
if {$link} { set_false_path -from [get_cells silence_reg]; set_false_path -from [get_cells "u_table/base_reg[*] u_quiet/mute_reg"]; set_false_path -from [get_clocks upd] -to [all_outputs] }
# the tools are to work on the table's paths and on the chain's shortest setting; the longer settings only add stages
set_max_delay -datapath_only 1.0 -from [all_inputs] -to [all_outputs]
set chain {}
for {set k 0} {$k < $N - 1} {incr k} { lappend chain "$S/st\[$k\].u/O" }
set_false_path -through [get_pins $chain]
opt_design
place_design
phys_opt_design
route_design
write_checkpoint -force [file join $out routed.dcp]
# for the report every setting's path counts
reset_timing
set_disable_timing -from I2 -to O [get_cells "$S/an[*].u_q"]
set_disable_timing -from I5 -to O [get_cells "$S/u_away"]
set_disable_timing -from I2 -to O [get_cells "$S/u_hold"]
set_max_delay -datapath_only 1.0 -from [all_inputs] -to [all_outputs]
set fh [open [file join $out settle.txt] w]
puts $fh "part $part"
proc one {type from thr to} {
    # the worst path of a kind; thr: a list of -through pins, in order
    set c [list get_timing_paths -delay_type $type -max_paths 1 -nworst 1 -from [get_ports $from] -to [get_ports $to]]
    foreach t $thr { lappend c -through [get_pins $t] }
    set p [eval $c]
    if {$p eq ""} { return "none" }
    return [get_property DATAPATH_DELAY $p]
}
foreach {name to} {"triggers" "trig*" "transmit pairs" "txi*_p txq*_p"} {
    set tab "$S/an\[*\].u_y/I0"
    puts $fh [format "%-15s the plain table: slow corner %s, fast corner %s" $name [one max "iw*_p qw*_p" [list $tab] $to] [one min "iw*_p qw*_p" [list $tab] $to]]
    puts $fh [format "%-15s the detectors:   slow corner %s, fast corner %s" $name [one max "det_*_p" {} $to] [one min "det_*_p" {} $to]]
    # the table's answer must stand at the gate that holds it before go comes: input to that gate
    for {set n 1} {$n <= $N} {incr n} {
        set k [expr {$N - $n}]
        set thr [list "$S/st\[$k\].u/I0" "$S/an\[*\].u_y/I2"]
        puts $fh [format "%-15s %2d stages:      slow corner %s, fast corner %s" $name $n [one max "iw2_p iw3_p qw2_p qw3_p" $thr $to] [one min "iw2_p iw3_p qw2_p qw3_p" $thr $to]]
    }
}
# the hold gate: table's answer to u_q's input, and go to the same gate, slow and fast
foreach type {max min} {
    set td [get_timing_paths -delay_type $type -max_paths 1 -from [get_ports "iw*_p qw*_p"] -through [get_pins "$S/an\[*\].u_q/I0"] -to [get_ports "trig* txi*_p txq*_p"]]
    puts $fh "$type: input to output through the holding gate: [get_property DATAPATH_DELAY $td]"
}
close $fh
report_timing -from [get_ports iw2_p] -through [get_pins "$S/st\[0\].u/I0"] -to [get_ports trig0] -delay_type max -path_type full -file [file join $out path_24_stages.rpt]
report_drc -file [file join $out drc.rpt]
report_utilization -file [file join $out util.rpt]
write_verilog -force -mode timesim -sdf_anno false [file join $out timesim.v]
write_sdf -force -process_corner slow [file join $out slow.sdf]
write_sdf -force -process_corner fast [file join $out fast.sdf]
