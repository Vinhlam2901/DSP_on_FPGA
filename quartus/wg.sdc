create_clock -name clk_50m -period 20.000 [get_ports {CLOCK_50}]
derive_pll_clocks
derive_clock_uncertainty

set_false_path -to   [get_ports {AUD_XCK AUD_BCLK AUD_DACLRCK AUD_DACDAT AUD_ADCLRCK}]
set_false_path -from [get_ports {AUD_ADCDAT}]
set_false_path -to   [get_ports {FPGA_I2C_SCLK FPGA_I2C_SDAT}]
set_false_path -from [get_ports {FPGA_I2C_SDAT}]

set_false_path -from [get_ports {KEY[*] SW[*]}]
set_false_path -to   [get_ports {LEDR[*] HEX*}]

set_false_path -from [get_registers {*cfg_req}] -to [get_registers {*req_sync[0]}]
set_false_path -from [get_registers {*cfg_ack}] -to [get_registers {*ack_sync[0]}]

set_max_delay -from [get_registers {*cfg_hold[*]}] -to [get_registers {*par_12[*]}] 60.0
set_min_delay -from [get_registers {*cfg_hold[*]}] -to [get_registers {*par_12[*]}] -60.0

set_false_path -to [get_registers {*rst12_sr[*] *cfg50_reset_sr[*] *rst50_sr[*]}]
