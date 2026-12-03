`timescale 1ns/1ps

module tb_lab1_dump;
  logic clk = 1'b0, rst_n = 1'b0;
  logic [2:0] wave_sel;
  logic [1:0] amp_ctrl, duty_ctrl;
  logic noise_en;
  logic [31:0] tw;
  logic signed [23:0] wave_out;
  integer n, stride, k0, fd, k, count;
  reg [1023:0] out_path;

  generator_wave #(.PHASE_WIDTH(10), .DATA_WIDTH(24)) dut (
    .i_clk(clk), .i_rst_n(rst_n), .i_noise_en(noise_en), .i_tuning_word(tw),
    .i_amp_ctrl(amp_ctrl), .i_wave_sel(wave_sel), .i_duty_ctrl(duty_ctrl),
    .o_wave_out(wave_out));

  always #5 clk = ~clk;

  initial begin
    if (!$value$plusargs("wave=%d", wave_sel)) wave_sel = 0;
    if (!$value$plusargs("amp=%d", amp_ctrl)) amp_ctrl = 3;
    if (!$value$plusargs("duty=%d", duty_ctrl)) duty_ctrl = 1;
    if (!$value$plusargs("noise=%d", noise_en)) noise_en = 0;
    if (!$value$plusargs("tw=%d", tw)) tw = 350000;
    if (!$value$plusargs("n=%d", n)) n = 64;
    if (!$value$plusargs("stride=%d", stride)) stride = 256;
    if (!$value$plusargs("k0=%d", k0)) k0 = 0;
    if (!$value$plusargs("out=%s", out_path)) out_path = "dump.txt";
    fd = $fopen(out_path, "w");

    repeat (3) @(posedge clk);
    @(negedge clk) rst_n = 1'b1;

    k = 0;
    count = 0;
    if (k0 == 0) begin
      #1 $fdisplay(fd, "%0d", wave_out);
      count = 1;
    end
    while (count < n) begin
      @(posedge clk);
      k = k + 1;
      #1;
      if (k >= k0 && ((k - k0) % stride) == 0) begin
        $fdisplay(fd, "%0d", wave_out);
        count = count + 1;
      end
    end
    $fclose(fd);
    $finish;
  end
endmodule
