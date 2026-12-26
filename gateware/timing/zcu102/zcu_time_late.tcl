# zcu_time_late.tcl - after synthesis: the crossings of the timing core, and the places of its eight delay lines (as ../nocard/nocard_late.tcl)
set st  [get_clocks -of_objects [get_pins u_tclk/O]]
set st5 [get_clocks -of_objects [get_pins u_clk5/O]]
set bus [get_clocks -of_objects [get_pins u_clk/O]]
foreach {a b} [list $bus $st $st $bus] { set_max_delay -datapath_only -from $a -to $b 8.0 }
set lines [get_cells -hierarchical -filter {NAME =~ *u_line/*r_reg*}]
set_false_path -to [get_pins -of_objects $lines -filter {REF_PIN_NAME == D}]
set_false_path -to [get_pins -hierarchical -filter {NAME =~ *u_time/u_ir/sy_reg[0]/D || NAME =~ *u_lkt/s1_reg*/D}]
# the reference's own registers (its counter) and the station's clock from it share nothing but cdc.v
set_max_delay -datapath_only -from [get_clocks ref_clk] -to $st 8.0
set_max_delay -datapath_only -from $st -to [get_clocks ref_clk] 8.0
set k 0
foreach x {76 78 80 82 84 86 88 90} {
    set c "u_time/u_st/ch\[$k\].u_t/u_line"
    for {set g 0} {$g < 112} {incr g} {
        set s SLICE_X${x}Y[expr {124 + $g}]
        set_property LOC $s [get_cells "$c/c\[$g\].u"]
        foreach b {0 1 2 3} l {BFF DFF FFF HFF} { set f [get_cells "$c/c\[$g\].t\[$b\].r_reg\[[expr {4 * $g + $b}]\]"]; set_property BEL $l $f; set_property LOC $s $f }
    }
    incr k
}
