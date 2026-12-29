# wires_late.tcl - after synthesis: the crossings; the pins' ways are asynchronous by design and measured, not timed
set bus [get_clocks -of_objects [get_pins u_b/O]]
set oth [get_clocks -of_objects [get_pins {u_clk/O mv[0].u_g/O mv[1].u_g/O}]]
foreach c $oth { set_max_delay -datapath_only -from $bus -to $c 8.0; set_max_delay -datapath_only -from $c -to $bus 8.0 }
set_false_path -from [get_cells {u_c/on_reg[*]}]
set_false_path -to [get_ports {pad[*] mem_cs_n mem_cke}]
set_false_path -to [get_cells {u_c/p0_reg[*]}]
set_max_delay -datapath_only -from [get_cells {u_c/la_reg u_c/lb_reg}] -to [get_cells {u_c/cap_reg[*]}] 2.0
