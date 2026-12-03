`timescale 1ns/1ps

module tb_board;
  logic clk = 0;
  logic [3:0] key = '1;
  wire lab2_sda, lab3_sda;
  wire lab2_mclk, lab3_mclk;
  int frame_count = 0;

  always #10 clk = ~clk;
  pullup (lab2_sda);
  pullup (lab3_sda);

  DE10_Standard_golden_top lab2 (
    .CLOCK_50(clk), .KEY(key), .SW(10'h001),
    .LEDR(), .HEX0(), .HEX1(), .HEX2(), .HEX3(), .HEX4(), .HEX5(),
    .FPGA_I2C_SCLK(), .FPGA_I2C_SDAT(lab2_sda),
    .AUD_XCK(lab2_mclk), .AUD_BCLK(), .AUD_DACLRCK(), .AUD_DACDAT(),
    .AUD_ADCDAT(1'b0), .AUD_ADCLRCK()
  );

  DE10_Standard_golden_top #(.LAB3_EQ_EN(1'b1)) lab3 (
    .CLOCK_50(clk), .KEY(key), .SW(10'h001),
    .LEDR(), .HEX0(), .HEX1(), .HEX2(), .HEX3(), .HEX4(), .HEX5(),
    .FPGA_I2C_SCLK(), .FPGA_I2C_SDAT(lab3_sda),
    .AUD_XCK(lab3_mclk), .AUD_BCLK(), .AUD_DACLRCK(), .AUD_DACDAT(),
    .AUD_ADCDAT(1'b0), .AUD_ADCLRCK()
  );

  initial begin
    #1 key[0] = 1'b0;
    #100 key[0] = 1'b1;
    #200_000 $fatal(1, "Timeout waiting for audio frames");
  end

  always @(posedge lab2_mclk) begin
    if (lab2.frame_start) begin
      if (!lab3.frame_start || lab2.audio_filters.ready !== 4'hF ||
          !lab3.gen_lab3_eq.eq_ready)
        $fatal(1, "Audio cores not ready at the frame boundary");
      if (frame_count == 3) begin
        if ($isunknown({lab2.filtered_sample, lab3.gen_lab3_eq.eq_sample}) ||
            $isunknown({lab2.dds_sample, lab3.dds_sample}))
          $fatal(1, "Unknown sample in the board audio path");
        $display("PASS tb_board: LAB2 filter bank and LAB3 EQ");
        $finish;
      end
      frame_count <= frame_count + 1;
    end
  end

  initial begin
    repeat (4) begin
      @(posedge lab3_mclk iff lab3.frame_start);
      repeat (254) @(posedge lab3_mclk);
      #1;
      if (lab3.gen_lab3_eq.eq_valid !== 1'b1)
        $fatal(1, "LAB3 EQ result missing at E254");
    end
  end
endmodule
