create_clock -name clk_12m -period 81.380 [get_ports {clk}]
derive_clock_uncertainty
set_false_path -from [get_ports {rst_n sample_tick mode[*] x[*]}]
set_false_path -to   [get_ports {y[*]}]
