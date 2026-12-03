module iir_baseline #(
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

  logic signed [W_STATE-1:0] x1    [0:N_SECTIONS-1];
  logic signed [W_STATE-1:0] x2    [0:N_SECTIONS-1];
  logic signed [W_STATE-1:0] y1    [0:N_SECTIONS-1];
  logic signed [W_STATE-1:0] y2    [0:N_SECTIONS-1];
  logic signed [W_STATE-1:0] stage [0:N_SECTIONS];

  logic signed [W_STATE-1:0] x_extended;
  assign x_extended = x;
  assign stage[0] = x_extended <<< INPUT_SHIFT;

  genvar s;
  generate
  for (s = 0; s < N_SECTIONS; s = s + 1) begin : biquad
    logic signed [W_COEF-1:0] b0, b1, b2, a1, a2;
    assign b0 = COEFFS[(s*5+0)*W_COEF +: W_COEF];
    assign b1 = COEFFS[(s*5+1)*W_COEF +: W_COEF];
    assign b2 = COEFFS[(s*5+2)*W_COEF +: W_COEF];
    assign a1 = COEFFS[(s*5+3)*W_COEF +: W_COEF];
    assign a2 = COEFFS[(s*5+4)*W_COEF +: W_COEF];

    logic signed [W_ACC-1:0] b0_u, b1_x1, b2_x2, a1_y1, a2_y2, sum;
    assign b0_u  = b0 * stage[s];
    assign b1_x1 = b1 * x1[s];
    assign b2_x2 = b2 * x2[s];
    assign a1_y1 = a1 * y1[s];
    assign a2_y2 = a2 * y2[s];

    assign sum = b0_u + b1_x1 + b2_x2 - a1_y1 - a2_y2;
    fixed_point_saturate #(
      .W_IN(W_ACC), .W_OUT(W_STATE), .SHIFT(F_COEF), .ROUND_TOWARD_ZERO(1'b1)
    ) u_section_saturate (
      .value(sum), .result(stage[s+1])
    );
  end
  endgenerate

  wire signed [W_OUT-1:0] sample_output;
  fixed_point_saturate #(
    .W_IN(W_STATE), .W_OUT(W_OUT), .SHIFT(INPUT_SHIFT), .W_CALC(W_ACC + 1)
  ) u_output_saturate (
    .value(stage[N_SECTIONS]), .result(sample_output)
  );

  assign in_ready = rst_n;
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      for (integer s = 0; s < N_SECTIONS; s = s + 1) begin
        x1[s] <= '0;
        x2[s] <= '0;
        y1[s] <= '0;
        y2[s] <= '0;
      end
      y <= '0;
      out_valid <= 1'b0;
    end else begin
      out_valid <= in_valid && in_ready;
      if (in_valid && in_ready) begin
        for (integer s = 0; s < N_SECTIONS; s = s + 1) begin
          x1[s] <= stage[s];
          x2[s] <= x1[s];
          y1[s] <= stage[s+1];
          y2[s] <= y1[s];
        end
        y <= sample_output;
      end
    end
  end
endmodule
