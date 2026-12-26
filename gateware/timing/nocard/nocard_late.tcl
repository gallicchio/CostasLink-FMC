# nocard_late.tcl - after synthesis: the crossings, and the places of the delay lines
set st  [get_clocks -of_objects [get_pins u_clk/O]]
set st5 [get_clocks -of_objects [get_pins u_clk5/O]]
set bus [get_clocks -of_objects [get_pins u_b/O]]
set fre [get_clocks -of_objects [get_pins u_free/O]]
set stp [get_clocks -of_objects [get_pins u_step/O]]
foreach {a b} [list $bus $st $st $bus $st $fre $st $stp] { set_max_delay -datapath_only -from $a -to $b 8.0 }
# what runs up the lines, and the same signals at clk's ordinary registers, comes at any time
set lines [get_cells -hierarchical -filter {NAME =~ *u_line/*r_reg*}]
set_false_path -to [get_pins -of_objects $lines -filter {REF_PIN_NAME == D}]
set_false_path -from $fre -to $st
set_false_path -from $stp -to $st
set_false_path -to [get_pins -hierarchical -filter {NAME =~ *sy_reg[0]/D || NAME =~ *u_pl/s1_reg*/D}]
# One column of slices a line; a carry's four registers in its own slice (the letters B, D, F, H carry CO[1], [3], [5], [7]). It crosses one border of clock regions, not two
set per [expr {[llength $lines] / 448}]
set y0 124
set k 0
foreach x {80 84 88 92} {
    set c "u_all/u_core/u_st/ch\[$k\].u_t/u_line"
    for {set g 0} {$g < 112} {incr g} {
        set s SLICE_X${x}Y[expr {$y0 + $g}]
        set_property LOC $s [get_cells "$c/c\[$g\].u"]
        for {set b 0} {$b < $per} {incr b} {
            set f [get_cells "$c/c\[$g\].t\[$b\].r_reg\[[expr {$per * $g + $b}]\]"]
            set_property BEL [lindex {AFF BFF CFF DFF EFF FFF GFF HFF} [expr {($b + 1) * 8 / $per - 1}]] $f; set_property LOC $s $f
        }
    }
    incr k
}
