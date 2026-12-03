module filter_timing_top (
  input  logic               clk,
  input  logic               rst_n,
  input  logic               sample_tick,
  input  logic [1:0]         mode,
  input  logic signed [23:0] x,
  output logic signed [23:0] y
);
  logic               tick_r;
  logic [1:0]         mode_r;
  logic signed [23:0] x_r;
  wire  signed [23:0] y_bank;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      tick_r <= 1'b0; mode_r <= '0; x_r <= '0; y <= '0;
    end else begin
      tick_r <= sample_tick; mode_r <= mode; x_r <= x; y <= y_bank;
    end
  end

  filter_bank u_bank (
    .clk(clk), .rst_n(rst_n), .sample_tick(tick_r),
    .mode(mode_r), .x(x_r), .y(y_bank)
  );
endmodule
