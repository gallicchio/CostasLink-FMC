# pins.tcl - writes pins.xdc and pins.txt, beside this file:   vivado -mode batch -source gateware/fastpath/wires/pins.tcl
# Both legs of the seventeen pairs of J5 that the card's quick path and LA06 use, from the card's own constraint file; pins.txt: number, name, ball, the wire inside the package in fs (least, most).
set here [file dirname [file normalize [info script]]]
set root [file normalize $here/../../..]
# the pins: both legs of the pairs, in this order, from the card's own constraint file
set f [open $root/gateware/constraints/zcu102_j5_hpc0.xdc]; set x [read $f]; close $f
set nets {iw1 iw2 iw3 iw4 qw1 qw2 qw3 qw4 txi0 txi1 txi2 txi3 txq0 txq1 txq2 txq3}
set o [open $here/pins.xdc w]; set lst [open $here/pins.txt w]; set k 0
link_design -part xczu9eg-ffvb1156-2-e
foreach n [concat $nets out] {
    if {$n eq "out"} { set p AC2 } elseif {![regexp "PACKAGE_PIN (\\S+)\\s\[^\n\]*get_ports ${n}_p\\\]" $x -> p]} { error "no pin for $n" }
    foreach {leg pin} [list p $p n [get_property DIFF_PAIR_PIN [get_package_pins $p]]] {
        puts $o "set_property -dict {PACKAGE_PIN $pin IOSTANDARD LVCMOS18 DRIVE 2 SLEW SLOW PULLTYPE PULLDOWN} \[get_ports {pad\[$k\]}\]"
        puts $lst "$k ${n}_$leg $pin [get_property MIN_DELAY [get_package_pins $pin]] [get_property MAX_DELAY [get_package_pins $pin]]"
        incr k
    }
}
close $o; close $lst
if {$k != 34} { error "$k pins" }
