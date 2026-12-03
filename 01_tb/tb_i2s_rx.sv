`timescale 1ns/1ps
module tb_i2s_rx;
  logic clk = 0, rst_n = 0;
  always #40.69 clk = ~clk;
  wire bclk, lrclk, dacdat, frame_start;
  logic adcdat = 0;
  wire signed [23:0] rx_sample; wire rx_valid;

  i2s_tx_24bit tx (.clk(clk), .rst_n(rst_n), .wave_in(24'h0), .bclk(bclk), .lrclk(lrclk),
                   .sdata(dacdat), .frame_start(frame_start));
  i2s_rx_24bit rx (.clk(clk), .rst_n(rst_n), .bclk(bclk), .lrclk(lrclk), .adcdat(adcdat),
                   .sample(rx_sample), .sample_valid(rx_valid));

  localparam int NF = 40;
  logic [23:0] left_val [0:NF-1];
  logic [23:0] right_val[0:NF-1];
  integer f_left = 0, f_right = 0, pos = 0, got = 0, bad = 0;
  logic lr_prev = 0; logic [23:0] cur;

  initial begin
    left_val[0] = 24'h7FFFFF; left_val[1] = 24'h800000; left_val[2] = 24'h000001;
    left_val[3] = 24'hFFFFFF; left_val[4] = 24'hA5A5A5; left_val[5] = 24'h5A5A5A;
    for (int i = 6; i < NF; i++) left_val[i] = $random;
    for (int i = 0; i < NF; i++) right_val[i] = ~left_val[i];
  end

  always @(negedge bclk) begin
    #1;
    if (lrclk != lr_prev) begin
      pos = 0;
      cur = lrclk ? right_val[f_right % NF] : left_val[f_left % NF];
      if (lrclk) f_right++; else f_left++;
    end else pos++;
    lr_prev = lrclk;
    #29 adcdat = (pos >= 1 && pos <= 24) ? cur[24 - pos] : 1'b0;
  end

  always @(posedge clk) if (rx_valid) begin
    if (got > 0 && rx_sample !== $signed(left_val[(f_left - 1) % NF])) begin
      bad++; $display("MISMATCH frame %0d: got %h exp %h", f_left - 1, rx_sample, left_val[(f_left - 1) % NF]);
    end
    got++;
  end

  initial begin
    repeat (4) @(posedge clk); rst_n = 1;
    wait (got == NF);
    $display("i2s_rx: %0d samples checked, %0d mismatches", got - 1, bad);
    $finish;
  end
endmodule
