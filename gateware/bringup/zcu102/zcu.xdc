# zcu.xdc - what gateware/constraints/zcu102_j5_hpc0.xdc (generated: the module's pins) leaves open: the ZCU102's own LEDs, and the clocks.
# A constraint file knows no "foreach": Vivado drops such a line with a warning and builds on. build.tcl stops at any critical warning for that reason.
set_property -dict {PACKAGE_PIN AG14 IOSTANDARD LVCMOS33} [get_ports {led[0]}]
set_property -dict {PACKAGE_PIN AF13 IOSTANDARD LVCMOS33} [get_ports {led[1]}]
set_property -dict {PACKAGE_PIN AE13 IOSTANDARD LVCMOS33} [get_ports {led[2]}]
set_property -dict {PACKAGE_PIN AJ14 IOSTANDARD LVCMOS33} [get_ports {led[3]}]
set_property -dict {PACKAGE_PIN AJ15 IOSTANDARD LVCMOS33} [get_ports {led[4]}]
set_property -dict {PACKAGE_PIN AH13 IOSTANDARD LVCMOS33} [get_ports {led[5]}]
set_property -dict {PACKAGE_PIN AH14 IOSTANDARD LVCMOS33} [get_ports {led[6]}]
set_property -dict {PACKAGE_PIN AL12 IOSTANDARD LVCMOS33} [get_ports {led[7]}]

set_property -dict {PACKAGE_PIN G21 IOSTANDARD LVDS_25} [get_ports clk125_p]
set_property -dict {PACKAGE_PIN F21 IOSTANDARD LVDS_25} [get_ports clk125_n]
create_clock -name clk125 -period 8.000 [get_ports clk125_p]
set_property -dict {PACKAGE_PIN A12 IOSTANDARD LVCMOS33 DRIVE 4 SLEW SLOW} [get_ports {sfp_en[0]}]
set_property -dict {PACKAGE_PIN A13 IOSTANDARD LVCMOS33 DRIVE 4 SLEW SLOW} [get_ports {sfp_en[1]}]
set_property -dict {PACKAGE_PIN B13 IOSTANDARD LVCMOS33 DRIVE 4 SLEW SLOW} [get_ports {sfp_en[2]}]
set_property -dict {PACKAGE_PIN C13 IOSTANDARD LVCMOS33 DRIVE 4 SLEW SLOW} [get_ports {sfp_en[3]}]
create_clock -name adc_dco -period 12.500 [get_ports adc_dco]
# REF_CLK is 25 MHz, or the station clock's 125 MHz on the copy for the receive side (RXREF_SEL; the acceptance run counts it): timed for the faster, with 1 % to spare
create_clock -name ref_clk -period 7.920 [get_ports ref_clk_p]

# The converter's data change at its clock's edges, 0.1 ns apart (AD9251, table 4: DCO to data skew, typical); 0.6 ns is allowed here for its spread, the traces and
# the unequal legs of the clock. What an edge launches is taken by the same edge, which arrives later through the global buffer: hence half a period, 6.25 +- 0.6.
set_input_delay -clock adc_dco -max 6.85 [get_ports {adc_d4 adc_d5 adc_d6 adc_d7 adc_d8 adc_d9 adc_d10 adc_d11}]
set_input_delay -clock adc_dco -min 5.65 [get_ports {adc_d4 adc_d5 adc_d6 adc_d7 adc_d8 adc_d9 adc_d10 adc_d11}]
set_input_delay -clock adc_dco -max 6.85 -clock_fall -add_delay [get_ports {adc_d4 adc_d5 adc_d6 adc_d7 adc_d8 adc_d9 adc_d10 adc_d11}]
set_input_delay -clock adc_dco -min 5.65 -clock_fall -add_delay [get_ports {adc_d4 adc_d5 adc_d6 adc_d7 adc_d8 adc_d9 adc_d10 adc_d11}]
# the slow lines: registers at the pins are enough, the serial engine leaves 100 ns around every edge
# (the eight comparators and the eight transmit pairs have rules of their own: zcu_fast.xdc)
set_false_path -to   [get_ports {spi_* tx_on tx_enable st_* cal_on led[*] sfp_en[*] out*}]
set_false_path -from [get_ports {spi_mosi spi_miso st_* sgn_i_p in*_p}]
