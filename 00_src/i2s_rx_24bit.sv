module i2s_rx_24bit (
  input  logic               clk,
  input  logic               rst_n,
  input  logic               bclk,
  input  logic               lrclk,
  input  logic               adcdat,
  output logic signed [23:0] sample,
  output logic               sample_valid
);

  logic [1:0] adc_sync;
  logic       bclk_q, lrclk_q;
  logic [5:0] bit_idx;
  logic [23:0] shift;

  wire bclk_rise = bclk && !bclk_q;
  wire lr_change = (lrclk != lrclk_q);
  wire [5:0] idx_now = lr_change ? 6'd0 : bit_idx + 6'd1;
  wire take_bit = !lrclk && (idx_now >= 6'd1) && (idx_now <= 6'd24);

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      adc_sync     <= '0;
      bclk_q       <= 1'b0;
      lrclk_q      <= 1'b0;
      bit_idx      <= 6'd63;
      shift        <= '0;
      sample       <= '0;
      sample_valid <= 1'b0;
    end else begin
      adc_sync     <= {adc_sync[0], adcdat};
      bclk_q       <= bclk;
      sample_valid <= 1'b0;
      if (bclk_rise) begin
        lrclk_q <= lrclk;
        if (bit_idx != 6'd63 || lr_change) bit_idx <= idx_now;
        if (take_bit) begin
          shift <= {shift[22:0], adc_sync[1]};
          if (idx_now == 6'd24) begin
            sample       <= $signed({shift[22:0], adc_sync[1]});
            sample_valid <= 1'b1;
          end
        end
      end
    end
  end
endmodule
