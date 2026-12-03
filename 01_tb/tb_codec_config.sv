module tb_codec_config;
  logic clk = 0, rst_n = 0, start = 0, busy = 0, done = 0;
  wire send; wire [15:0] data; wire cf_done, cf_err, cf_busy; wire [3:0] idx;
  always #5 clk = ~clk;
  codec_config_by_i2c dut (.clk_i2c(clk), .rst_ni(rst_n), .en_i(1'b1), .start_cf_i(start),
    .i2c_busy_i(busy), .i2c_done_i(done), .ack_error_i(1'b0), .send_start_i2c_o(send),
    .cf_data_o(data), .cf_done_o(cf_done), .cf_error_o(cf_err), .cf_busy_o(cf_busy), .cf_reg_index_o(idx));
  logic [15:0] expect_words [0:11];
  initial begin
    expect_words[0] = 16'h1E00;
    expect_words[1] = 16'h0C72;
    expect_words[2] = 16'h0017;
    expect_words[3] = 16'h0217;
    expect_words[4] = 16'h0479;
    expect_words[5] = 16'h0679;
    expect_words[6] = 16'h0812;
    expect_words[7] = 16'h0A00;
    expect_words[8] = 16'h0E0A;
    expect_words[9] = 16'h1000;
    expect_words[10] = 16'h1201;
    expect_words[11] = 16'h0C62;
  end
  integer n = 0, bad = 0;
  always @(posedge clk) if (send) begin
    if (data !== expect_words[n]) begin bad++; $display("word %0d: %h (exp %h)", n, data, expect_words[n]); end
    n++;
    busy <= 1; repeat (20) @(posedge clk); @(negedge clk) busy = 0; done = 1; @(negedge clk) done = 0;
  end
  initial begin
    repeat (3) @(posedge clk); rst_n = 1; repeat (3) @(posedge clk); @(negedge clk) start = 1;
    wait (cf_done); repeat (5) @(posedge clk);
    $display("codec config: %0d words sent, %0d mismatches, done=%0d error=%0d", n, bad, cf_done, cf_err);
    $finish;
  end
endmodule
