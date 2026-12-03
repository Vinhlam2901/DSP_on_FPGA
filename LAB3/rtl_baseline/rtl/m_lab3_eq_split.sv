/*
 * Project      : LAB 3 Audio Equalizer
 * Author       : Unspecified (user)
 * AI Flow      : VLSIT RTL Generator AI Automation Flow
 * AI Flow Page : https://github.com/nguyenquanicd/VLSIT_RTL_Generator_AI_Model
 * Date         : 2026-12-03
 * Description  : Shared delay line and two symmetric FIRs for the three-band split.
 */
`timescale 1ns/1ps

module m_lab3_eq_split (
  // Process one mono stream in the core clock domain.
  // Low reset clears the history and abandons any in-flight convolution.
  input  wire         i_clk_core,
  input  wire         i_rst_n_core,

  // Quantized PCM input. The accept pulse is shared with the gain stage.
  input  wire         i_valid,
  input  wire  [23:0] i_sample,
  output logic        o_ready,
  output logic        o_accept,

  // Three pre-gain bands in PCM integer units, published together for one clock.
  output logic        o_band_valid,
  output logic [25:0] o_bass,
  output logic [25:0] o_mid,
  output logic [25:0] o_treble
);
  // Fixed handover coefficients. The packed tables hold tap 0 in the lowest 18 bits
  // and tap 251 in the highest 18 bits. The upper cutoff kernel is already zero-padded.
  `include "eq_params.svh"

  // IDLE accepts input, MAC visits taps 0 through 251, SPLIT publishes the bands.
  typedef enum logic [1:0] {
    ENUM_ST_IDLE  = 2'b00,
    ENUM_ST_MAC   = 2'b01,
    ENUM_ST_SPLIT = 2'b10
  } split_type_def;

  split_type_def reg_fsm_split_current_state;
  split_type_def w_fsm_split_nxt_state;

  // After accepting x[n], delay[k] holds x[n-k] until the next acceptance.
  // The tap counter and both accumulators belong to the sample in that snapshot.
  logic [EQ_W_IN-1:0] reg_delay [EQ_N_TAPS-1:0];
  logic [8:0] reg_tap;
  logic [EQ_W_ACC-1:0] reg_acc_low;
  logic [EQ_W_ACC-1:0] reg_acc_high;

  // Band registers present a coherent 26-bit two's-complement result to the mixer.
  logic reg_band_valid;
  logic [EQ_W_BAND-1:0] reg_bass;
  logic [EQ_W_BAND-1:0] reg_mid;
  logic [EQ_W_BAND-1:0] reg_treble;

  // Two coefficient ROM views and the paired sample shared by both multipliers.
  logic [EQ_W_COEF-1:0] w_coeff_low [EQ_N_UNIQUE-1:0];
  logic [EQ_W_COEF-1:0] w_coeff_high [EQ_N_UNIQUE-1:0];
  logic [8:0] w_mirror_tap;
  logic [EQ_W_IN-1:0] w_left;
  logic [EQ_W_IN-1:0] w_right;
  logic [EQ_W_IN:0] w_pair;
  logic [EQ_W_ACC-1:0] w_product_low;
  logic [EQ_W_ACC-1:0] w_product_high;
  logic [EQ_W_BAND-1:0] w_low;
  logic [EQ_W_BAND-1:0] w_high;
  logic [EQ_W_BAND-1:0] w_center_sample;

  // Multiply the 25-bit paired sample by one 18-bit Q1.17 tap. Convert two's-complement
  // operands to unsigned magnitudes and restore the sign with the XOR of the sign bits.
  // The fixed coefficient set bounds the absolute product and partial sums to 42 bits.
  function automatic logic [EQ_W_ACC-1:0] tap_product(
    input logic [EQ_W_IN:0] pair_value,
    input logic [EQ_W_COEF-1:0] coeff_value
  );
    logic [EQ_W_IN:0] pair_mag;
    logic [EQ_W_COEF-1:0] coeff_mag;
    logic [EQ_W_ACC-1:0] product_mag;
    pair_mag = pair_value[EQ_W_IN] ? -pair_value : pair_value;
    coeff_mag = coeff_value[EQ_W_COEF-1] ? -coeff_value : coeff_value;
    product_mag = EQ_W_ACC'(pair_mag) * EQ_W_ACC'(coeff_mag);
    tap_product = (pair_value[EQ_W_IN] ^ coeff_value[EQ_W_COEF-1])
                  ? -product_mag : product_mag;
  endfunction

  // Add half a Q1.17 LSB in accumulator units, then divide by 2^17 arithmetically.
  // Taking bits [41:17] drops the fraction, and the extra copy of bit 41 extends the
  // sign to 26 bits. Ties round toward positive infinity. The band retains headroom.
  function automatic logic [EQ_W_BAND-1:0] round_lpf(input logic [EQ_W_ACC-1:0] acc);
    logic [EQ_W_ACC-1:0] biased;
    biased = acc + (EQ_W_ACC'(1'b1) << (EQ_F_COEF - 1));
    round_lpf = {biased[EQ_W_ACC-1], biased[EQ_W_ACC-1:EQ_F_COEF]};
  endfunction

  // Unpack the symmetric half-kernels once at elaboration so reg_tap selects a tap.
  for (genvar gen_idx = 0; gen_idx < EQ_N_UNIQUE; gen_idx++) begin : gen_coeff
    // Map each fixed address to the corresponding packed ROM entry.
    assign w_coeff_low[gen_idx] = EQ_LPF_BASS_FLAT[gen_idx*EQ_W_COEF +: EQ_W_COEF];
    assign w_coeff_high[gen_idx] = EQ_LPF_TREBLE_FLAT[gen_idx*EQ_W_COEF +: EQ_W_COEF];
  end

  // Ready is low during reset and while this block is processing a sample.
  // The mixer receives accept at E0 and a registered band-valid pulse after E253.
  assign o_ready = i_rst_n_core & (reg_fsm_split_current_state == ENUM_ST_IDLE);
  assign o_accept = i_valid & o_ready;
  assign o_band_valid = reg_band_valid;
  assign o_bass = reg_bass;
  assign o_mid = reg_mid;
  assign o_treble = reg_treble;

  // For k < 251, equal coefficients at k and 502-k let one product represent both taps.
  // At k = 251 the mirror is the same tap, so force the right operand to zero.
  assign w_mirror_tap = 9'(EQ_N_TAPS - 1) - reg_tap;
  assign w_left = reg_delay[reg_tap];
  assign w_right = (reg_tap == 9'(EQ_D)) ? '0 : reg_delay[w_mirror_tap];

  // Sign-extend both PCM values before adding. A pair can exceed the 24-bit PCM range.
  assign w_pair = {w_left[EQ_W_IN-1], w_left} + {w_right[EQ_W_IN-1], w_right};

  // The tap counter is bounded at 251, so its low eight bits cover both ROM addresses.
  // For the high cutoff filter, taps before 227 belong to the zero padding.
  assign w_product_low = tap_product(w_pair, w_coeff_low[reg_tap[7:0]]);
  assign w_product_high = (reg_tap >= 9'(EQ_TREBLE_FIRST))
                          ? tap_product(w_pair, w_coeff_high[reg_tap[7:0]]) : '0;

  // L and H are independently rounded at the end of their convolutions. Extend the
  // original center sample to the same 26-bit format before subtracting H.
  assign w_low = round_lpf(reg_acc_low);
  assign w_high = round_lpf(reg_acc_high);
  assign w_center_sample = {{(EQ_W_BAND-EQ_W_IN){reg_delay[EQ_D][EQ_W_IN-1]}}, reg_delay[EQ_D]};

  // Switch to SPLIT on the edge that adds the center product, E252. The output stage
  // sees the completed accumulators on E253. A spare state encoding recovers to IDLE.
  always_comb begin : p_com_fsm
    w_fsm_split_nxt_state = reg_fsm_split_current_state;
    case (reg_fsm_split_current_state)
      ENUM_ST_IDLE:
        if (o_accept)
          w_fsm_split_nxt_state = ENUM_ST_MAC;
      ENUM_ST_MAC:
        if (reg_tap == 9'(EQ_D))
          w_fsm_split_nxt_state = ENUM_ST_SPLIT;
      ENUM_ST_SPLIT: w_fsm_split_nxt_state = ENUM_ST_IDLE;
      default:       w_fsm_split_nxt_state = ENUM_ST_IDLE;
    endcase
  end

  // Register only the FSM state here. Reset sends it to IDLE, with ready gated by reset.
  always_ff @(posedge i_clk_core, negedge i_rst_n_core) begin : p_ff_fsm
    if (!i_rst_n_core)
      reg_fsm_split_current_state <= ENUM_ST_IDLE;
    else
      reg_fsm_split_current_state <= w_fsm_split_nxt_state;
  end

  // Clear all 503 history entries so x[n] is implicitly zero for n < 0. Shift only at
  // E0. The same snapshot stays available throughout the sequential tap reads.
  always_ff @(posedge i_clk_core, negedge i_rst_n_core) begin : p_ff_delay
    if (!i_rst_n_core) begin
      for (int idx = 0; idx < EQ_N_TAPS; idx++)
        reg_delay[idx] <= '0;
    end else if (o_accept) begin
      reg_delay[0] <= i_sample;
      for (int idx = 1; idx < EQ_N_TAPS; idx++)
        reg_delay[idx] <= reg_delay[idx-1];
    end
  end

  // Start both sums at zero on acceptance. E1 through E252 each add one product per
  // LPF. On E252 the tap counter holds at 251 while both sums still add the center term.
  always_ff @(posedge i_clk_core, negedge i_rst_n_core) begin : p_ff_mac
    if (!i_rst_n_core) begin
      reg_tap <= '0;
      reg_acc_low <= '0;
      reg_acc_high <= '0;
    end else if (o_accept) begin
      reg_tap <= '0;
      reg_acc_low <= '0;
      reg_acc_high <= '0;
    end else if (reg_fsm_split_current_state == ENUM_ST_MAC) begin
      if (reg_tap != 9'(EQ_D))
        reg_tap <= reg_tap + 9'd1;
      reg_acc_low <= reg_acc_low + w_product_low;
      reg_acc_high <= reg_acc_high + w_product_high;
    end
  end

  // At E253 register L, H-L and x[n-251]-H at 26 bits. Their sum is the delayed input.
  // Band-valid drops on the following edge, while the band data holds until replaced.
  always_ff @(posedge i_clk_core, negedge i_rst_n_core) begin : p_ff_bands
    if (!i_rst_n_core) begin
      reg_band_valid <= 1'b0;
      reg_bass <= '0;
      reg_mid <= '0;
      reg_treble <= '0;
    end else begin
      reg_band_valid <= (reg_fsm_split_current_state == ENUM_ST_SPLIT);
      if (reg_fsm_split_current_state == ENUM_ST_SPLIT) begin
        reg_bass <= w_low;
        reg_mid <= w_high - w_low;
        reg_treble <= w_center_sample - w_high;
      end
    end
  end
endmodule
