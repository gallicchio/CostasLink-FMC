# chip.xdc - every pin of the build (UG1182 v1.7; what they are on the board: gateware/timing/nocard/BOARD_TEST.md). Every other pin is an input with a weak pull-down.
set_property -dict {PACKAGE_PIN G21 IOSTANDARD LVDS_25} [get_ports clk125_p]
set_property -dict {PACKAGE_PIN F21 IOSTANDARD LVDS_25} [get_ports clk125_n]
create_clock -name clk125 -period 8.000 [get_ports clk125_p]
# A0, A1, CS_B and CKE of the DDR4 chip on the logic's side: 1.2 V, terminated on the board to 0.6 V
set_property -dict {PACKAGE_PIN AM8 IOSTANDARD SSTL12 SLEW FAST OUTPUT_IMPEDANCE RDRV_40_40} [get_ports {pad[0]}]
set_property -dict {PACKAGE_PIN AM9 IOSTANDARD SSTL12 SLEW FAST OUTPUT_IMPEDANCE RDRV_40_40} [get_ports {pad[1]}]
set_property -dict {PACKAGE_PIN AP2 IOSTANDARD SSTL12} [get_ports mem_cs_n]
set_property -dict {PACKAGE_PIN AM3 IOSTANDARD SSTL12} [get_ports mem_cke]
set_property INTERNAL_VREF 0.60 [get_iobanks 64]
set_property CLOCK_DEDICATED_ROUTE ANY_CMT_COLUMN [get_nets c125]
set_property BITSTREAM.CONFIG.UNUSEDPIN PULLDOWN [current_design]
set_property BITSTREAM.GENERAL.COMPRESS TRUE [current_design]
