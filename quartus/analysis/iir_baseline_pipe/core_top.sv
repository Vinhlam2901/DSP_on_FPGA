module core_top (
  input  logic               clk, rst_n, in_valid,
  input  logic signed [23:0] x,
  output logic               in_ready, out_valid,
  output logic signed [23:0] y
);
  `include "iir_params.svh"
  logic v_r; logic signed [23:0] x_r; logic rdy, ov; logic signed [23:0] yc;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin v_r <= 0; x_r <= '0; in_ready <= 0; out_valid <= 0; y <= '0; end
    else begin v_r <= in_valid; x_r <= x; in_ready <= rdy; out_valid <= ov; y <= yc; end
  iir_baseline_pipe #(.N_SECTIONS(IIR_N_SECTIONS), .W_IN(IIR_W_IN), .W_OUT(IIR_W_OUT), .W_COEF(IIR_W_COEF), .F_COEF(IIR_F_COEF), .INPUT_SHIFT(IIR_GUARD), .W_STATE(IIR_W_STATE), .W_ACC(IIR_W_ACC), .COEFFS(IIR_COEF_FLAT)) u_core (
    .clk(clk), .rst_n(rst_n), .in_valid(v_r), .in_ready(rdy), .x(x_r), .out_valid(ov), .y(yc));
endmodule
