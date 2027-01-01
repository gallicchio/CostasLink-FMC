# zcu_time.xdc - what the timing core adds to the card's build. The module's pins are gateware/constraints/zcu102_j5_hpc0.xdc, the rest ../../bringup/zcu102/zcu.xdc
# the card's reference must be 25 MHz with this bitstream (that file allows for 125, for a counter): the MMCM below makes 1500 MHz of it, and the program refuses to switch
create_clock -name ref_clk -period 40.000 [get_ports ref_clk_p]
set_property CLOCK_DEDICATED_ROUTE ANY_CMT_COLUMN [get_nets ref_clk]
set_property CLOCK_DELAY_GROUP station [get_nets -of_objects [get_pins {u_clk5/O u_tclk/O}]]
set_property BITSTREAM.GENERAL.COMPRESS TRUE [current_design]
