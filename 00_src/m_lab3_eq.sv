/*
 * Project      : LAB 3 Audio Equalizer
 * Author       : Unspecified (user)
 * AI Flow      : VLSIT RTL Generator AI Automation Flow
 * AI Flow Page : https://github.com/nguyenquanicd/VLSIT_RTL_Generator_AI_Model
 * Date         : 2026-12-03
 * Description  : Mono PCM equalizer with five adjustable bands from four low-pass FIRs.
 */
`timescale 1ns/1ps

module m_lab3_eq (
  // Single sample-processing clock, nominally 12.288 MHz at 48 kHz.
  // Reset asserts low asynchronously. The board wrapper must synchronize its release.
  input  wire         i_clk_core,
  input  wire         i_rst_n_core,

  // Input PCM handshake. A rising edge with valid and ready high accepts one 24-bit
  // two's-complement sample. Hold valid, the sample and gains until that edge.
  input  wire         i_valid,
  input  wire  [23:0] i_sample,
  output logic        o_ready,

  // Five independent gain indices. Codes 0, 12 and 24 mean -12, 0 and +12 dB.
  // Reserved codes 25 through 31 map to unity. Gains are captured with the sample.
  input  wire  [4:0]  i_gain_bass,
  input  wire  [4:0]  i_gain_low_mid,
  input  wire  [4:0]  i_gain_mid,
  input  wire  [4:0]  i_gain_high_mid,
  input  wire  [4:0]  i_gain_treble,

  // Output PCM and aligned 26-bit, pre-gain tap points. Valid pulses 254 clocks after
  // acceptance. The consumer captures all outputs on valid. There is no output ready.
  output logic        o_valid,
  output logic [23:0] o_sample,
  output logic [25:0] o_bass,
  output logic [25:0] o_low_mid,
  output logic [25:0] o_mid,
  output logic [25:0] o_high_mid,
  output logic [25:0] o_treble
);
  // Acceptance marks the input sample. Band-valid marks the completed filter result
  // 253 clocks later. The mixer uses both events to keep gains and bands aligned.
  logic w_accept;
  logic w_band_valid;
  logic [25:0] w_bass;
  logic [25:0] w_low_mid;
  logic [25:0] w_mid;
  logic [25:0] w_high_mid;
  logic [25:0] w_treble;

  // Split block advances the shared PCM history once per accepted sample. It computes
  // four phase-aligned low-pass outputs, then forms five complementary bands.
  m_lab3_eq_split u_lab3_eq_split (
    .i_clk_core      (i_clk_core),
    .i_rst_n_core    (i_rst_n_core),
    .i_valid         (i_valid),
    .i_sample        (i_sample),
    .o_ready         (o_ready),
    .o_accept        (w_accept),
    .o_band_valid    (w_band_valid),
    .o_bass          (w_bass),
    .o_low_mid       (w_low_mid),
    .o_mid           (w_mid),
    .o_high_mid      (w_high_mid),
    .o_treble        (w_treble)
  );

  // Mixer snapshots the selected gains at E0 and uses them on the bands at E254.
  // It registers PCM and the corresponding debug bands together at that output edge.
  m_lab3_eq_mix u_lab3_eq_mix (
    .i_clk_core      (i_clk_core),
    .i_rst_n_core    (i_rst_n_core),
    .i_accept        (w_accept),
    .i_gain_bass     (i_gain_bass),
    .i_gain_low_mid  (i_gain_low_mid),
    .i_gain_mid      (i_gain_mid),
    .i_gain_high_mid (i_gain_high_mid),
    .i_gain_treble   (i_gain_treble),
    .i_band_valid    (w_band_valid),
    .i_bass          (w_bass),
    .i_low_mid       (w_low_mid),
    .i_mid           (w_mid),
    .i_high_mid      (w_high_mid),
    .i_treble        (w_treble),
    .o_valid         (o_valid),
    .o_sample        (o_sample),
    .o_bass          (o_bass),
    .o_low_mid       (o_low_mid),
    .o_mid           (o_mid),
    .o_high_mid      (o_high_mid),
    .o_treble        (o_treble)
  );
endmodule
