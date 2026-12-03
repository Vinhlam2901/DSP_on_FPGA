module cla_adder_4bit (
	input  logic [3:0] a_i,
	input  logic [3:0] b_i,
	input  logic       cin_i,
	output logic       cout_o,
	output logic [3:0] result_o
);

	logic       prog_o, gen_o;
	logic [3:0] prog_temp, gen_temp;
	logic [2:0] cin_temp;

	assign cin_temp[0] = (gen_temp[0]
								    | (prog_temp[0] & cin_i));

	assign cin_temp[1] = (gen_temp[1]
										| (prog_temp[1] & gen_temp[0])
										| (prog_temp[1] & prog_temp[0] & cin_i));

	assign cin_temp[2] = (gen_temp[2]
										| (prog_temp[2] & gen_temp[1])
										| (prog_temp[2] & prog_temp[1] & gen_temp[0])
										| (prog_temp[2] & prog_temp[1] & prog_temp[0] & cin_i));
	always_comb begin : carry_out

		gen_o = gen_temp[3] | (prog_temp[3] 															& gen_temp[2])
												| (prog_temp[3] & prog_temp[2] 								& gen_temp[1])
					              | (prog_temp[3] & prog_temp[2] & prog_temp[1] & gen_temp[0]);
		prog_o = &prog_temp;
		cout_o = gen_o | (prog_o & cin_i);
	end

	cla_adder cla_0 (.a_i(a_i[0]),.b_i(b_i[0]),.cin_i(cin_i),      .prog_o(prog_temp[0]),.gen_o(gen_temp[0]),.result_o (result_o[0]));
	cla_adder cla_1 (.a_i(a_i[1]),.b_i(b_i[1]),.cin_i(cin_temp[0]),.prog_o(prog_temp[1]),.gen_o(gen_temp[1]),.result_o (result_o[1]));
	cla_adder cla_2 (.a_i(a_i[2]),.b_i(b_i[2]),.cin_i(cin_temp[1]),.prog_o(prog_temp[2]),.gen_o(gen_temp[2]),.result_o (result_o[2]));
	cla_adder cla_3 (.a_i(a_i[3]),.b_i(b_i[3]),.cin_i(cin_temp[2]),.prog_o(prog_temp[3]),.gen_o(gen_temp[3]),.result_o (result_o[3]));
endmodule
