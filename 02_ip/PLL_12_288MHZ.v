`timescale 1 ps / 1 ps
module PLL_12_288MHZ (
		input  wire  refclk,
		input  wire  rst,
		output wire  outclk_0,
		output wire  locked
	);

	PLL_12_288MHZ_0002 pll_12_288mhz_inst (
		.refclk   (refclk),
		.rst      (rst),
		.outclk_0 (outclk_0),
		.locked   (locked)
	);

endmodule
