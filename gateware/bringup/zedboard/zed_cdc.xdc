# zed_cdc.xdc - used after synthesis: what crosses between the clocks goes through rtl/cdc.v or stands still meanwhile; no path may take longer than a period
set_max_delay -datapath_only -from [get_clocks clk_fpga_0] -to [get_clocks adc_dco] 10.0
set_max_delay -datapath_only -from [get_clocks adc_dco] -to [get_clocks clk_fpga_0] 10.0
set_max_delay -datapath_only -from [get_clocks clk_fpga_0] -to [get_clocks ref_clk] 10.0
set_max_delay -datapath_only -from [get_clocks ref_clk] -to [get_clocks clk_fpga_0] 10.0
