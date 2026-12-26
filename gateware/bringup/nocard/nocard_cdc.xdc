# nocard_cdc.xdc - used after synthesis: what crosses between the two oscillators' clocks goes through rtl/cdc.v or stands still meanwhile
set reg [get_clocks -of_objects [get_pins u_clk/O]]
set dco [get_clocks -of_objects [get_pins u_dco/O]]
set ref [get_clocks -of_objects [get_pins u_ref/O]]
set_max_delay -datapath_only -from $reg -to $dco 10.0
set_max_delay -datapath_only -from $dco -to $reg 10.0
set_max_delay -datapath_only -from $reg -to $ref 10.0
set_max_delay -datapath_only -from $ref -to $reg 10.0
