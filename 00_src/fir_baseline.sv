module fir_baseline #(
  parameter integer N_TAPS = 21,
  parameter integer W_IN   = 24,
  parameter integer W_OUT  = 24,
  parameter integer W_COEF = 18,
  parameter integer F_COEF = 17,
  parameter integer W_ACC  = W_IN + W_COEF + $clog2(N_TAPS) + 1,

  parameter logic [N_TAPS*W_COEF-1:0] COEFFS = '0
)(
  input  logic                   clk,
  input  logic                   rst_n,
  input  logic                   in_valid,
  input  logic signed [W_IN-1:0] x,
  output logic                   in_ready,
  output logic                   out_valid,
  output logic signed [W_OUT-1:0] y
);

  wire signed [W_COEF-1:0] h [0:N_TAPS-1];
  genvar k;
  generate
  for (k = 0; k < N_TAPS; k = k + 1) begin : coefficients
    assign h[k] = COEFFS[k*W_COEF +: W_COEF];
  end
  endgenerate

  logic signed [W_IN-1:0] x_delay [0:N_TAPS-1];
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      for (integer k = 0; k < N_TAPS; k = k + 1) begin
        x_delay[k] <= '0;
      end
    end else if (in_valid && in_ready) begin
      x_delay[0] <= x;
      for (integer k = 1; k < N_TAPS; k = k + 1) begin
        x_delay[k] <= x_delay[k-1];
      end
    end
  end

  wire signed [W_IN-1:0] x_tap [0:N_TAPS-1];
  assign x_tap[0] = x;
  genvar t;
  generate
  for (t = 1; t < N_TAPS; t = t + 1) begin : taps
    assign x_tap[t] = x_delay[t-1];
  end
  endgenerate

  function automatic bit coeffs_symmetric(input logic [N_TAPS*W_COEF-1:0] c);
    coeffs_symmetric = 1'b1;
    for (integer i = 0; i < N_TAPS/2; i = i + 1)
      if (c[i*W_COEF +: W_COEF] != c[(N_TAPS-1-i)*W_COEF +: W_COEF])
        coeffs_symmetric = 1'b0;
  endfunction
  localparam bit     SYMMETRIC = coeffs_symmetric(COEFFS);
  localparam integer N_MULT    = SYMMETRIC ? (N_TAPS + 1) / 2 : N_TAPS;

  localparam integer N_LEAF = 1 << $clog2(N_MULT);
  wire signed [W_ACC-1:0] node [0:2*N_LEAF-2];
  generate
  for (t = 0; t < N_LEAF; t = t + 1) begin : products
    if (t >= N_MULT) begin : pad
      assign node[N_LEAF-1+t] = '0;
    end else if (SYMMETRIC && (t < N_TAPS/2)) begin : pair
      wire signed [W_IN:0] pre = x_tap[t] + x_tap[N_TAPS-1-t];
      assign node[N_LEAF-1+t] = h[t] * pre;
    end else begin : single
      assign node[N_LEAF-1+t] = h[t] * x_tap[t];
    end
  end
  for (t = N_LEAF-2; t >= 0; t = t - 1) begin : adder_tree
    assign node[t] = node[2*t+1] + node[2*t+2];
  end
  endgenerate

  wire signed [W_ACC-1:0] sum = node[0];

  wire signed [W_OUT-1:0] sample_output;
  fixed_point_saturate #(
    .W_IN(W_ACC), .W_OUT(W_OUT), .SHIFT(F_COEF)
  ) u_output_saturate (
    .value(sum), .result(sample_output)
  );

  assign in_ready = rst_n;
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      y <= '0;
      out_valid <= 1'b0;
    end else begin
      out_valid <= in_valid && in_ready;
      if (in_valid && in_ready) begin
        y <= sample_output;
      end
    end
  end
endmodule
