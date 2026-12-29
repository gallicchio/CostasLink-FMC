# zcu_fast.xdc - used after synthesis: the clockless answer inside the core (rtl/fast_answer.v), comparator pin to transmit pin with no clock in between.
# The same rules as gateware/fastpath/run_settle.tcl has for the path alone.
set S u_core/fa.u/u_settle
# three loops are meant: the held answers, the ring's hold and the ring that measures the chain. Timing analysis is told where to cut them
set_property ALLOW_COMBINATORIAL_LOOPS TRUE [get_nets -of_objects [get_pins "$S/an[*].u_q/O"]]
set_property ALLOW_COMBINATORIAL_LOOPS TRUE [get_nets -of_objects [get_pins "$S/st[*].u/O $S/u_away/O $S/u_hold/O"]]
set_disable_timing -from I2 -to O [get_cells "$S/an[*].u_q"]
set_disable_timing -from I5 -to O [get_cells "$S/u_away"]
set_disable_timing -from I2 -to O [get_cells "$S/u_hold"]
# the line that is counted is a clock for its counter: a ring of 13 ns once round is 38 MHz; 250 are asked for
create_clock -name picked -period 4.000 [get_pins -of_objects [get_nets u_core/fa.u/picked] -filter {DIRECTION == OUT && IS_LEAF}]
set_max_delay -datapath_only -from [get_clocks -of_objects [get_pins u_clk/O]] -to [get_clocks picked] 10.0
set_max_delay -datapath_only -from [get_clocks picked] -to [get_clocks -of_objects [get_pins u_clk/O]] 10.0
# registers on either side of the path do not count; from pin to pin does. Alone, the path took 4.74 ns at the slow corner (link_zcu102_j5.txt)
set_false_path -from [all_clocks] -to [get_ports {txi*_p txi*_n txq*_p txq*_n}]
set_false_path -from [get_ports {iw*_p qw*_p}] -to [all_clocks]
set_max_delay -datapath_only 5.2 -from [get_ports {iw*_p qw*_p}] -to [get_ports {txi*_p txi*_n txq*_p txq*_n}]
# a longer setting of the settling chain only adds gates: the tools work on the last one alone
set_false_path -through [get_pins -filter {NAME !~ *st[23].u/O} "$S/st[*].u/O"]
