/*
 * Project      : LAB 3 Audio Equalizer
 * Author       : Unspecified (user)
 * AI Flow      : VLSIT RTL Generator AI Automation Flow
 * AI Flow Page : https://github.com/nguyenquanicd/VLSIT_RTL_Generator_AI_Model
 * Date         : 2026-12-03
 * Description  : Per-sample gain, sum, rounding and output saturation.
 */
`timescale 1ns/1ps

module m_lab3_eq_mix #(
  // The 25 gain codes address an 18-bit Q4.14 table. The output is 24-bit PCM.
  // After rounding, a 32-bit value fits when bits 31 through 23 are all its sign.
  localparam logic [31:0] LPARA_GAIN_MAX_IDX = 32'd24,
  localparam logic [31:0] LPARA_SIGN_EXT_W = 32'd9,
  localparam logic [31:0] LPARA_GAIN_W = 32'd18,
  localparam logic [31:0] LPARA_GAIN_FRAC = 32'd14,
  localparam logic [31:0] LPARA_GAIN_ROUND = 32'd8192,
  localparam logic [31:0] LPARA_SAMPLE_MAX = 32'h007f_ffff,
  localparam logic [31:0] LPARA_SAMPLE_MIN = 32'hff80_0000
) (
  // Same clock and reset as the split block. Reset clears validity and output data.
  input  wire         i_clk_core,
  input  wire         i_rst_n_core,

  // Accept arrives on the sample input handshake. Save the gains for that sample here.
  input  wire         i_accept,
  input  wire  [4:0]  i_gain_bass,
  input  wire  [4:0]  i_gain_low_mid,
  input  wire  [4:0]  i_gain_mid,
  input  wire  [4:0]  i_gain_high_mid,
  input  wire  [4:0]  i_gain_treble,

  // Band-valid announces that all five pre-gain bands are ready for the same sample.
  input  wire         i_band_valid,
  input  wire  [25:0] i_bass,
  input  wire  [25:0] i_low_mid,
  input  wire  [25:0] i_mid,
  input  wire  [25:0] i_high_mid,
  input  wire  [25:0] i_treble,

  // PCM output and the bands that produced it, registered together at the next edge.
  output logic        o_valid,
  output logic [23:0] o_sample,
  output logic [25:0] o_bass,
  output logic [25:0] o_low_mid,
  output logic [25:0] o_mid,
  output logic [25:0] o_high_mid,
  output logic [25:0] o_treble
);
  // Store coefficients, in Q4.14, for the sample in flight.
  logic [17:0] reg_gain_bass;
  logic [17:0] reg_gain_low_mid;
  logic [17:0] reg_gain_mid;
  logic [17:0] reg_gain_high_mid;
  logic [17:0] reg_gain_treble;

  // The output registers hold the last result. Only reg_valid is a one-clock pulse.
  logic reg_valid;
  logic [23:0] reg_sample;
  logic [25:0] reg_bass;
  logic [25:0] reg_low_mid;
  logic [25:0] reg_mid;
  logic [25:0] reg_high_mid;
  logic [25:0] reg_treble;

  // Full-width sum and bias preserve the sign and the fraction until final rounding.
  logic [45:0] w_sum;
  logic [45:0] w_biased;
  logic [31:0] w_rounded;
  logic [23:0] w_sample;

  // Q4.14 ROM from gain_lut_q4_14.mem. Each entry is round(10^(dB/20) * 2^14).
  // Pack index 0 in the lowest 18 bits, so index 12 yields 0x04000 (exact unity).
  // Reserved indices use the same unity value and never select outside the table.
  function automatic logic [17:0] gain_for_idx(input logic [4:0] gain_idx);
    logic [449:0] gain_table;
    gain_table = {
      18'h0feca, 18'h0e315, 18'h0ca63, 18'h0b460, 18'h0a0c3,
      18'h08f47, 18'h07fb2, 18'h071cf, 18'h0656f, 18'h05a67,
      18'h05092, 18'h047cf, 18'h04000, 18'h0390a, 18'h032d6,
      18'h02d4f, 18'h02862, 18'h023fd, 18'h02013, 18'h01c96,
      18'h0197b, 18'h016b5, 18'h0143d, 18'h0120a, 18'h01013
    };
    gain_for_idx = (gain_idx <= 5'(LPARA_GAIN_MAX_IDX))
                   ? gain_table[gain_idx * 9'(LPARA_GAIN_W) +: LPARA_GAIN_W] : 18'h04000;
  endfunction

  // A gain table entry is always positive. Multiply it by the magnitude of the
  // 26-bit band, widen the 44-bit product to 46 bits, then apply the original band sign.
  function automatic logic [45:0] gain_product(
    input logic [25:0] band,
    input logic [17:0] gain
  );
    logic [25:0] band_mag;
    logic [43:0] product_mag;
    band_mag = band[25] ? -band : band;
    product_mag = 44'(band_mag) * 44'(gain);
    gain_product = band[25] ? -{2'b00, product_mag} : {2'b00, product_mag};
  endfunction

  // Sum the five products at their common 2^14 scale before any rounding or clipping.
  // Each gain is below 2^16, so five signed products fit in 46 bits.
  assign w_sum = gain_product(i_bass, reg_gain_bass)
                 + gain_product(i_low_mid, reg_gain_low_mid)
                 + gain_product(i_mid, reg_gain_mid)
                 + gain_product(i_high_mid, reg_gain_high_mid)
                 + gain_product(i_treble, reg_gain_treble);
  // Add 2^13 before dropping the 14 fractional bits. Bit 45 remains the signed result's
  // sign in bit 31 after the slice, which implements the arithmetic right shift.
  assign w_biased = w_sum + 46'(LPARA_GAIN_ROUND);
  assign w_rounded = w_biased[45:LPARA_GAIN_FRAC];

  // A representable PCM value has a valid sign extension of bit 23. Otherwise choose
  // the positive rail 0x7FFFFF or negative rail 0x800000 from the full-width sign.
  assign w_sample = (w_rounded[31:23] == {LPARA_SIGN_EXT_W{w_rounded[31]}}) ? w_rounded[23:0]
                    : (w_rounded[31] ? LPARA_SAMPLE_MIN[23:0] : LPARA_SAMPLE_MAX[23:0]);

  // Expose the held result. Consumers use o_valid to distinguish new samples from old data.
  assign o_valid = reg_valid;
  assign o_sample = reg_sample;
  assign o_bass = reg_bass;
  assign o_low_mid = reg_low_mid;
  assign o_mid = reg_mid;
  assign o_high_mid = reg_high_mid;
  assign o_treble = reg_treble;

  // Decode and latch each gain at E0. If a new sample is accepted on the same edge that
  // the previous result is published, the output register samples the old gain values
  // before these nonblocking assignments update them for the new sample.
  always_ff @(posedge i_clk_core, negedge i_rst_n_core) begin : p_ff_gain
    if (!i_rst_n_core) begin
      reg_gain_bass <= '0;
      reg_gain_low_mid <= '0;
      reg_gain_mid <= '0;
      reg_gain_high_mid <= '0;
      reg_gain_treble <= '0;
    end else if (i_accept) begin
      reg_gain_bass <= gain_for_idx(i_gain_bass);
      reg_gain_low_mid <= gain_for_idx(i_gain_low_mid);
      reg_gain_mid <= gain_for_idx(i_gain_mid);
      reg_gain_high_mid <= gain_for_idx(i_gain_high_mid);
      reg_gain_treble <= gain_for_idx(i_gain_treble);
    end
  end

  // At E254, register the saturated PCM sample and its pre-gain bands together.
  // Clear validity on an idle edge and hold the data. Reset clears both data and validity.
  always_ff @(posedge i_clk_core, negedge i_rst_n_core) begin : p_ff_output
    if (!i_rst_n_core) begin
      reg_valid <= 1'b0;
      reg_sample <= '0;
      reg_bass <= '0;
      reg_low_mid <= '0;
      reg_mid <= '0;
      reg_high_mid <= '0;
      reg_treble <= '0;
    end else begin
      reg_valid <= i_band_valid;
      if (i_band_valid) begin
        reg_sample <= w_sample;
        reg_bass <= i_bass;
        reg_low_mid <= i_low_mid;
        reg_mid <= i_mid;
        reg_high_mid <= i_high_mid;
        reg_treble <= i_treble;
      end
    end
  end
endmodule
