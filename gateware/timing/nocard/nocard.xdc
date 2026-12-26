# nocard.xdc - every pin of the build. None of the SFP cages' pins is here. Pins and levels: UG1182 v1.7 (tables 3-4, 3-11, 3-32, 3-35 and the table of connector J5).
set_property -dict {PACKAGE_PIN G21 IOSTANDARD LVDS_25} [get_ports clk125_p]
set_property -dict {PACKAGE_PIN F21 IOSTANDARD LVDS_25} [get_ports clk125_n]
set_property -dict {PACKAGE_PIN AL8 IOSTANDARD DIFF_SSTL12} [get_ports si570_p]
set_property -dict {PACKAGE_PIN AL7 IOSTANDARD DIFF_SSTL12} [get_ports si570_n]
create_clock -name clk125 -period 8.000 [get_ports clk125_p]
create_clock -name si570 -period 3.333 [get_ports si570_p]
# A0 and A1 of the board's DDR4 chip on the PL side, terminated on the board to 0.6 V; that chip is deselected, its clock enable low, its reset (AH9) an unused pin, pulled low
set_property -dict {PACKAGE_PIN AM8 IOSTANDARD SSTL12 SLEW FAST OUTPUT_IMPEDANCE RDRV_40_40} [get_ports {pad[0]}]
set_property -dict {PACKAGE_PIN AM9 IOSTANDARD SSTL12 SLEW FAST OUTPUT_IMPEDANCE RDRV_40_40} [get_ports {pad[1]}]
set_property -dict {PACKAGE_PIN AP2 IOSTANDARD SSTL12} [get_ports mem_cs_n]
set_property -dict {PACKAGE_PIN AM3 IOSTANDARD SSTL12} [get_ports mem_cke]
set_property INTERNAL_VREF 0.60 [get_iobanks 64]
# LA06_P and LA06_N (C10, C11) of the EMPTY connector J5: the card's OUT0 and OUT1. Lowest drive; open lines
set_property -dict {PACKAGE_PIN AC2 IOSTANDARD LVCMOS18 DRIVE 2 SLEW SLOW PULLTYPE PULLDOWN} [get_ports {pad[2]}]
set_property -dict {PACKAGE_PIN AC1 IOSTANDARD LVCMOS18 DRIVE 2 SLEW SLOW PULLTYPE PULLDOWN} [get_ports {pad[3]}]
set_property -dict {PACKAGE_PIN AG14 IOSTANDARD LVCMOS33} [get_ports {led[0]}]
set_property -dict {PACKAGE_PIN AF13 IOSTANDARD LVCMOS33} [get_ports {led[1]}]
set_property -dict {PACKAGE_PIN AE13 IOSTANDARD LVCMOS33} [get_ports {led[2]}]
set_property -dict {PACKAGE_PIN AJ14 IOSTANDARD LVCMOS33} [get_ports {led[3]}]
set_property -dict {PACKAGE_PIN AJ15 IOSTANDARD LVCMOS33} [get_ports {led[4]}]
set_property -dict {PACKAGE_PIN AH13 IOSTANDARD LVCMOS33} [get_ports {led[5]}]
set_property -dict {PACKAGE_PIN AH14 IOSTANDARD LVCMOS33} [get_ports {led[6]}]
set_property -dict {PACKAGE_PIN AL12 IOSTANDARD LVCMOS33} [get_ports {led[7]}]
set_false_path -to [get_ports {led[*] pad[*] mem_cs_n mem_cke}]
# the oscillator comes in at a bank without MMCMs of its own, and feeds two
set_property CLOCK_DEDICATED_ROUTE ANY_CMT_COLUMN [get_nets c125]
# 500 MHz and its quarter leave their buffers together
set_property CLOCK_DELAY_GROUP station [get_nets -of_objects [get_pins {u_clk5/O u_clk/O}]]
# an unused pin is an input with a weak pull-down: the other FMC pins, the switches of the SFP transmitters (low is off), the reset of the DDR4 chip
set_property BITSTREAM.CONFIG.UNUSEDPIN PULLDOWN [current_design]
set_property BITSTREAM.GENERAL.COMPRESS TRUE [current_design]
