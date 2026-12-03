module iir_baseline_pipe #(
  parameter integer N_SECTIONS  = 3,
  parameter integer W_IN        = 24,
  parameter integer W_OUT       = 24,
  parameter integer W_COEF      = 18,
  parameter integer F_COEF      = 16,
  parameter integer INPUT_SHIFT = 2,
  parameter integer W_STATE     = W_IN + INPUT_SHIFT,
  parameter integer W_ACC       = W_STATE + W_COEF + 3,
  parameter logic [N_SECTIONS*5*W_COEF-1:0] COEFFS = '0
)(
  input  logic                    clk,
  input  logic                    rst_n,
  input  logic                    in_valid,
  input  logic signed [W_IN-1:0]  x,
  output logic                    in_ready,
  output logic                    out_valid,
  output logic signed [W_OUT-1:0] y
);
  logic signed [W_STATE-1:0] x1 [0:N_SECTIONS-1];
  logic signed [W_STATE-1:0] x2 [0:N_SECTIONS-1];
  logic signed [W_STATE-1:0] y1 [0:N_SECTIONS-1];
  logic signed [W_STATE-1:0] y2 [0:N_SECTIONS-1];
  logic signed [W_STATE-1:0] u     [0:N_SECTIONS-1];
  logic                      u_val [0:N_SECTIONS-1];
  logic signed [W_STATE-1:0] u_reg [1:N_SECTIONS-1];
  logic                      v_reg [1:N_SECTIONS-1];
  wire  signed [W_STATE-1:0] sec_out [0:N_SECTIONS-1];

  logic signed [W_STATE-1:0] x_extended;
  assign x_extended = x;
  assign u[0]     = x_extended <<< INPUT_SHIFT;
  assign u_val[0] = in_valid;

  genvar s;
  generate
  for (s = 1; s < N_SECTIONS; s = s + 1) begin : stage_in
    assign u[s]     = u_reg[s];
    assign u_val[s] = v_reg[s];
  end
  for (s = 0; s < N_SECTIONS; s = s + 1) begin : biquad
    logic signed [W_COEF-1:0] b0, b1, b2, a1, a2;
    assign b0 = COEFFS[(s*5+0)*W_COEF +: W_COEF];
    assign b1 = COEFFS[(s*5+1)*W_COEF +: W_COEF];
    assign b2 = COEFFS[(s*5+2)*W_COEF +: W_COEF];
    assign a1 = COEFFS[(s*5+3)*W_COEF +: W_COEF];
    assign a2 = COEFFS[(s*5+4)*W_COEF +: W_COEF];
    logic signed [W_ACC-1:0] sum;
    assign sum = b0 * u[s] + b1 * x1[s] + b2 * x2[s] - a1 * y1[s] - a2 * y2[s];
    fixed_point_saturate #(
      .W_IN(W_ACC), .W_OUT(W_STATE), .SHIFT(F_COEF), .ROUND_TOWARD_ZERO(1'b1)
    ) u_section_saturate (
      .value(sum), .result(sec_out[s])
    );
  end
  endgenerate

  wire signed [W_OUT-1:0] sample_output;
  fixed_point_saturate #(
    .W_IN(W_STATE), .W_OUT(W_OUT), .SHIFT(INPUT_SHIFT), .W_CALC(W_ACC + 1)
  ) u_output_saturate (
    .value(sec_out[N_SECTIONS-1]), .result(sample_output)
  );

  assign in_ready = rst_n;
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      for (integer k = 0; k < N_SECTIONS; k = k + 1) begin
        x1[k] <= '0; x2[k] <= '0; y1[k] <= '0; y2[k] <= '0;
      end
      for (integer k = 1; k < N_SECTIONS; k = k + 1) begin
        u_reg[k] <= '0; v_reg[k] <= 1'b0;
      end
      y <= '0;
      out_valid <= 1'b0;
    end else begin
      for (integer k = 0; k < N_SECTIONS; k = k + 1) begin
        if (u_val[k]) begin
          x1[k] <= u[k];
          x2[k] <= x1[k];
          y1[k] <= sec_out[k];
          y2[k] <= y1[k];
        end
      end
      for (integer k = 1; k < N_SECTIONS; k = k + 1) begin
        v_reg[k] <= u_val[k-1];
        if (u_val[k-1]) u_reg[k] <= sec_out[k-1];
      end
      out_valid <= u_val[N_SECTIONS-1];
      if (u_val[N_SECTIONS-1]) y <= sample_output;
    end
  end
endmodule
