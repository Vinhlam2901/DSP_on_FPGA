module core_top (
  input  logic               clk, rst_n, in_valid,
  input  logic signed [23:0] x,
  output logic               in_ready, out_valid,
  output logic signed [23:0] y
);
  logic v_r; logic signed [23:0] x_r; logic rdy, ov; logic signed [23:0] yc;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin v_r <= 0; x_r <= '0; in_ready <= 0; out_valid <= 0; y <= '0; end
    else begin v_r <= in_valid; x_r <= x; in_ready <= rdy; out_valid <= ov; y <= yc; end
  filter_example #(.USE_IIR(1'b0), .FOLDED(1'b0)) u_core (
    .clk(clk), .rst_n(rst_n), .in_valid(v_r), .in_ready(rdy), .x(x_r), .out_valid(ov), .y(yc));
endmodule
