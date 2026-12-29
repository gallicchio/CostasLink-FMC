# build.tcl - chip_top.v for the ZCU102, Vivado 2022.1:   vivado -mode batch -source gateware/fastpath/chip/build.tcl
# With -tclargs memory: the table is one that software fills (answers.v), and everything goes to build/chip_mem.
# Everything stays in build/chip. It ends with chip.bin (for fpgautil), and delays.txt: what Vivado says of each net that the scope looks at, at its slow and fast corners.
set here [file dirname [file normalize [info script]]]
set root [file normalize $here/../../..]
set mem [expr {[lindex $argv 0] eq "memory"}]
set place $root/build/[expr {$mem ? "chip_mem" : "chip"}]
set bdir $place/vivado
file mkdir $place
set_param general.maxThreads 4
# the processor's block, as in gateware/timing/nocard/build.tcl: that script up to the line that adds its sources
set f [open $root/gateware/timing/nocard/build.tcl]; set t [read $f]; close $f
set a [string first "create_project" $t]; set b [string first "# ---- ours" $t]
eval [string range $t $a [expr {$b - 1}]]
add_files -norecurse [list $here/chip_core.v $here/chip_top.v $here/../settle.v $here/../quiet.v $here/../answers.v $root/gateware/bringup/rtl/axil_regs.v]
add_files -fileset constrs_1 -norecurse [list $here/chip.xdc $here/chip_late.tcl]
set_property used_in_synthesis false [get_files chip_late.tcl]
set_property top chip_top [current_fileset]
set_property generic MEM=$mem [current_fileset]
update_compile_order -fileset sources_1
launch_runs synth_1 -jobs 4
wait_on_run synth_1
if {[get_property PROGRESS [get_runs synth_1]] != "100%"} { error "synthesis failed" }
set_property STEPS.WRITE_BITSTREAM.ARGS.BIN_FILE true [get_runs impl_1]
launch_runs impl_1 -to_step write_bitstream -jobs 4
wait_on_run impl_1
if {[get_property PROGRESS [get_runs impl_1]] != "100%"} { error "implementation failed" }
open_run impl_1
set out $place/chip
report_timing_summary -file $out.timing.rpt
report_io -file $out.io.rpt
report_drc -file $out.drc.rpt
report_utilization -file $out.use.rpt
set wns [get_property SLACK [get_timing_paths -max_paths 1 -nworst 1 -setup]]; set whs [get_property SLACK [get_timing_paths -max_paths 1 -nworst 1 -hold]]
puts "BUILD WNS $wns ns, WHS $whs ns"
foreach run {synth_1 impl_1} {
    set f [open $bdir/nocard.runs/$run/runme.log]; set log [read $f]; close $f
    foreach l [regexp -all -inline -line {^CRITICAL WARNING.*$} $log] { puts "BUILD $l"; set stop 1 }
}
# ---- the delays that the scope will show. Without the exceptions above, so that each clock's way counts too
reset_timing
create_clock -name clk125 -period 8.000 [get_ports clk125_p]
set S u_c/u_settle
set_disable_timing -from I2 -to O [get_cells "$S/an[*].u_q"]
set_disable_timing -from I5 -to O [get_cells "$S/u_away"]
set_disable_timing -from I2 -to O [get_cells "$S/u_hold"]
set f [open $place/delays.txt w]
puts $f "# net, chain's stages (0: the plain table), slow corner max min, fast corner max min: ns from the first sequencer's register of IW2 to the scope's, and the way of the scope's clock to it"
proc say {f name n thr to} {
    set row {}
    foreach corner {Slow Fast} {
        config_timing_corners -corner $corner -delay_type min_max
        config_timing_corners -corner [expr {$corner eq "Slow" ? "Fast" : "Slow"}] -delay_type none
        foreach type {max min} {
            set c [list get_timing_paths -delay_type $type -max_paths 1 -nworst 1 -from [get_cells {u_c/la_reg[1]}] -to [get_pins "$to/D"]]
            foreach t $thr { lappend c -through [get_pins $t] }
            set p [eval $c]
            if {$p eq ""} { lappend row none none; continue }
            lappend row [get_property DATAPATH_DELAY $p] [get_property ENDPOINT_CLOCK_DELAY $p]
        }
    }
    puts $f "$name $n $row"
}
set w {u_c/cmp[1].u/O}
say $f iw2 0 [list $w] {u_c/cap_reg[0]}
say $f ruler 0 [list $w] {u_c/cap_reg[7]}
# out of a pin and back in. Vivado ends one path at the pin and does not time the way in of a pin that is always driven, so that half is added up here: input buffer and wire
foreach j {0 1} {
    set_max_delay 20 -from [get_cells {u_c/la_reg[1]}] -to [get_ports "pad\[$j\]"]
    set arc [get_timing_arcs -of_objects [get_cells "u_pad\[$j\]/INBUF_INST"]]
    set to "u_c/cap_reg\[[expr {$j + 8}]\]"
    set wire [get_net_delays -of_objects [get_nets -of_objects [get_pins "$to/D"]] -to [get_pins "$to/D"]]
    set row {}
    foreach corner {Slow Fast} {
        config_timing_corners -corner $corner -delay_type min_max
        config_timing_corners -corner [expr {$corner eq "Slow" ? "Fast" : "Slow"}] -delay_type none
        foreach type {max min} {
            set o [get_timing_paths -delay_type $type -from [get_cells {u_c/la_reg[1]}] -to [get_ports "pad\[$j\]"]]
            set c [string toupper "${corner}_$type"]
            set in [expr {[get_property DELAY_${c}_RISE $arc] + [get_property $c $wire] / 1000.0}]
            set ck [get_property STARTPOINT_CLOCK_DELAY [get_timing_paths -delay_type max -from [get_cells $to]]]
            puts "BUILD pad $j $corner $type: out [get_property DATAPATH_DELAY $o] in $in clock $ck"
            lappend row [format %.3f [expr {[get_property DATAPATH_DELAY $o] + $in}]] $ck
        }
    }
    puts $f "a$j 0 $row"
}
for {set j 0} {$j < 4} {incr j} { say $f y$j 0 [list $w "$S/an\[$j\].u_y/I0"] "u_c/cap_reg\[[expr {$j + 2}]\]" }
for {set n 1} {$n <= 24} {incr n} {
    set k [expr {24 - $n}]
    say $f go $n [list $w "$S/st\[$k\].u/I0"] {u_c/cap_reg[1]}
    for {set j 0} {$j < 4} {incr j} { say $f y$j $n [list $w "$S/st\[$k\].u/I0" "$S/an\[$j\].u_y/I2"] "u_c/cap_reg\[[expr {$j + 2}]\]" }
}
close $f
if {[info exists stop]} { error "critical warnings: nothing copied" }
if {$whs < 0} { error "hold not met: nothing copied" }
foreach e {bit bin} { file copy -force $bdir/nocard.runs/impl_1/chip_top.$e $out.$e }
puts "BUILD wrote $out.bin"
