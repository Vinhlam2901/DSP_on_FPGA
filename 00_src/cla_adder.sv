module cla_adder (
	input  logic a_i,
	input  logic b_i,
	input  logic cin_i,
	output logic prog_o,
	output logic gen_o,
	output logic result_o
);
	always_comb begin : carry_dectect
		prog_o = a_i ^ b_i;
		gen_o  = a_i & b_i;

	end
	always_comb begin : result_adder
		result_o = prog_o ^ cin_i;
	end
endmodule
