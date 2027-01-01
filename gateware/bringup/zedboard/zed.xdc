# zed.xdc - what gateware/constraints/zedboard_lpc.xdc (generated: the module's pins) leaves open: the ZedBoard's own pins, and the clocks.
# A constraint file knows no "foreach": Vivado drops such a line with a warning and builds on. build.tcl stops at any critical warning for that reason.
# FMC I2C is in the 3.3 V bank 13, the LEDs in bank 33.
set_property -dict {PACKAGE_PIN R7 IOSTANDARD LVCMOS33 DRIVE 4 SLEW SLOW PULLUP TRUE} [get_ports fmc_scl]
set_property -dict {PACKAGE_PIN U7 IOSTANDARD LVCMOS33 DRIVE 4 SLEW SLOW PULLUP TRUE} [get_ports fmc_sda]
set_property -dict {PACKAGE_PIN T22 IOSTANDARD LVCMOS33} [get_ports {led[0]}]
set_property -dict {PACKAGE_PIN T21 IOSTANDARD LVCMOS33} [get_ports {led[1]}]
set_property -dict {PACKAGE_PIN U22 IOSTANDARD LVCMOS33} [get_ports {led[2]}]
set_property -dict {PACKAGE_PIN U21 IOSTANDARD LVCMOS33} [get_ports {led[3]}]
set_property -dict {PACKAGE_PIN V22 IOSTANDARD LVCMOS33} [get_ports {led[4]}]
set_property -dict {PACKAGE_PIN W22 IOSTANDARD LVCMOS33} [get_ports {led[5]}]
set_property -dict {PACKAGE_PIN U19 IOSTANDARD LVCMOS33} [get_ports {led[6]}]
set_property -dict {PACKAGE_PIN U14 IOSTANDARD LVCMOS33} [get_ports {led[7]}]

# the board's 100 MHz oscillator, in the 3.3 V bank 13
set_property -dict {PACKAGE_PIN Y9 IOSTANDARD LVCMOS33} [get_ports gclk]
create_clock -name gclk -period 10.000 [get_ports gclk]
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
# (the eight comparators and the eight transmit pairs have rules of their own: zed_fast.xdc)
set_false_path -to   [get_ports {spi_* tx_on tx_enable st_* cal_on fmc_* led[*] out*}]
set_false_path -from [get_ports {spi_mosi spi_miso st_* fmc_* sgn_i_p in*_p}]
