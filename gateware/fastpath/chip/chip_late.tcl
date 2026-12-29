# chip_late.tcl - after synthesis: the loops that are meant, the crossings, and where things stand
set S u_c/u_settle
set_property ALLOW_COMBINATORIAL_LOOPS TRUE [get_nets -of_objects [get_pins "$S/an[*].u_q/O"]]
set_property ALLOW_COMBINATORIAL_LOOPS TRUE [get_nets -of_objects [get_pins "$S/st[*].u/O $S/u_away/O $S/u_hold/O"]]
set_disable_timing -from I2 -to O [get_cells "$S/an[*].u_q"]
set_disable_timing -from I5 -to O [get_cells "$S/u_away"]
set_disable_timing -from I2 -to O [get_cells "$S/u_hold"]
create_clock -name osc -period 2 [get_pins u_c/u_osc_g/O]
set bus [get_clocks -of_objects [get_pins u_b/O]]
set oth [get_clocks -of_objects [get_pins {u_clk/O mv[0].u_g/O mv[1].u_g/O}]]
foreach c $oth { set_max_delay -datapath_only -from $bus -to $c 8.0; set_max_delay -datapath_only -from $c -to $bus 8.0 }
set_max_delay -datapath_only -from $bus -to [get_clocks osc] 8.0
set_max_delay -datapath_only -from [get_clocks osc] -to $bus 8.0
set_false_path -from [get_cells {u_c/start_reg[*] u_c/plain_reg u_c/ring_reg u_c/hush_reg u_c/over_reg u_c/loop_reg}]
set_false_path -to [get_ports {pad[*] mem_cs_n mem_cke}]
set_false_path -through [get_pins {u_c/out[*].u/O}]
# the nets that are looked at come at any time. The tools are to make the table's way short, as on the card, and leave the rest alone
set seq [get_cells {u_c/la_reg[*] u_c/lb_reg[*]}]
set cap [get_cells {u_c/cap_reg[*]}]
set_max_delay -datapath_only -from $seq -to $cap 2.0
set chain {}
for {set k 0} {$k < 23} {incr k} { lappend chain "$S/st\[$k\].u/O" }
set_false_path -through [get_pins $chain]
set_false_path -through [get_pins {u_c/rul[0].u/O}]
set_false_path -to [get_pins {u_c/u_quiet/s_reg[0]/D}]
set_false_path -from [get_cells u_c/u_quiet/mute_reg] -to $cap
# the test in one clock region; the ruler's four stations far from it, so that it is mostly wire
create_pblock test
add_cells_to_pblock [get_pblocks test] [get_cells {u_c}]
resize_pblock [get_pblocks test] -add {SLICE_X78Y124:SLICE_X94Y178}
set k 0
foreach at {SLICE_X86Y232 SLICE_X62Y232 SLICE_X62Y150 SLICE_X86Y200} {
    if {[llength [get_sites -quiet $at]] != 1} { error "no site $at" }
    remove_cells_from_pblock [get_pblocks test] [get_cells "u_c/rul\[$k\].u"]
    set_property LOC $at [get_cells "u_c/rul\[$k\].u"]
    incr k
}
