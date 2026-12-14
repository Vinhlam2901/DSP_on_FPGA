module DE10_Standard_golden_top #(
  parameter int PHASE_WIDTH = 10,
  parameter int DATA_WIDTH  = 24,
  parameter bit LAB3_EQ_EN = 1'b1,
  parameter int SW_WAIT_CYCLES = 500_000
)(
  input  logic        CLOCK_50,
  input  logic [3:0]  KEY,
  input  logic [9:0]  SW,
  output logic [9:0]  LEDR,
  output logic [6:0]  HEX0, HEX1, HEX2, HEX3, HEX4, HEX5,

  output logic        FPGA_I2C_SCLK,
  inout  wire         FPGA_I2C_SDAT,

  output logic        AUD_XCK,
  output logic        AUD_BCLK,
  output logic        AUD_DACLRCK,
  output logic        AUD_DACDAT,

  input  logic        AUD_ADCDAT,
  output logic        AUD_ADCLRCK
);

  localparam logic [15:0]       MAX_FREQ = 16'd20000;
  localparam logic [15:0]       MIN_FREQ = 16'd1;
  localparam logic [15:0]       DEF_FREQ = 16'd1000;
  localparam logic [8:0]        TW_1HZ   = 9'd350;
  localparam logic [9:0] SW_DEFAULT = LAB3_EQ_EN ? 10'd0 : 10'd1;
  localparam int PW_BUS = 16 + 2 + 5 + 10;
  localparam logic [PW_BUS-1:0] CFG_DEFAULT = {DEF_FREQ, 2'b11, 5'b0, SW_DEFAULT};
  logic [4:0] cut_mask, cut_12;
  logic [9:0] switches_12;
  logic eq_controls;
  logic [PW_BUS-1:0] par_src, cfg_hold, par_12;
  logic              cfg_req, cfg_ack, cfg_sent;
  (* altera_attribute = "-name SYNCHRONIZER_IDENTIFICATION FORCED" *)
  logic [1:0]        req_sync, ack_sync, cfg50_reset_sr;
  logic              cfg50_n;
  (* altera_attribute = "-name SYNCHRONIZER_IDENTIFICATION FORCED" *)
  logic [9:0]        sw_meta, sw_sync;
  logic [9:0]        sw_candidate, sw_stable;
  logic [$clog2(SW_WAIT_CYCLES+1)-1:0] sw_count;
  logic              clk_12M, pll_locked;
  logic              rst50_n;
  (* altera_attribute = "-name SYNCHRONIZER_IDENTIFICATION FORCED" *)
  logic [1:0]        rst50_sr;
  logic              rst12_src_n;
  (* altera_attribute = "-name SYNCHRONIZER_IDENTIFICATION FORCED" *)
  logic [1:0]        rst12_sr;
  logic              rst12_n;
  logic              btn_down_tick, btn_up_tick, btn_step_tick;
  (* altera_attribute = "-name SYNCHRONIZER_IDENTIFICATION FORCED" *)
  logic [1:0]        mode_sr;
  logic              mode_amp;
  logic [15:0]       freq_val;
  logic [15:0]       step_freq;
  logic [1:0]        step_idx;
  logic [1:0]        amp_ctrl;
  logic [3:0]        d0, d1, d2, d3, d4, d5;
  logic [15:0]       q0, q1, q2, q3, q4;
  logic [15:0]       freq_12;
  logic [1:0]        amp_12;
  logic              filter_enable_12;
  logic [1:0]        filter_mode_12;
  logic [2:0]        wsel_12;
  logic              noise_12;
  logic [1:0]        duty_12;
  logic [16:0]       cfg_wait;
  logic              start_cfg;
  logic signed [DATA_WIDTH-1:0] dds_wave_out;
  logic signed [23:0] dds_sample, filtered_sample, dac_sample;
  logic               frame_start;

  PLL_12_288MHZ pll_inst (
    .refclk   (CLOCK_50),
    .rst      (1'b0),
    .outclk_0 (clk_12M),
    .locked   (pll_locked)
  );
  assign AUD_XCK   = clk_12M;
  assign LEDR[3]   = pll_locked;
  assign LEDR[9:4] = SW[9:4];

  always_ff @(posedge CLOCK_50 or negedge KEY[0]) begin
    if (!KEY[0]) begin
      rst50_sr <= 2'b00;
    end else begin
      rst50_sr <= {rst50_sr[0], 1'b1};
    end
  end
  assign rst50_n = rst50_sr[1];

  assign rst12_src_n = KEY[0] & pll_locked;
  always_ff @(posedge clk_12M or negedge rst12_src_n) begin
    if (!rst12_src_n) begin
      rst12_sr <= 2'b00;
    end else begin
      rst12_sr <= {rst12_sr[0], 1'b1};
    end
  end
  assign rst12_n = rst12_sr[1];

  button_debouncer #(.WAIT_CYCLES(SW_WAIT_CYCLES)) db_down (.clk(CLOCK_50), .rst_n(rst50_n), .btn_in(KEY[1]), .btn_tick(btn_down_tick));
  button_debouncer #(.WAIT_CYCLES(SW_WAIT_CYCLES)) db_up   (.clk(CLOCK_50), .rst_n(rst50_n), .btn_in(KEY[2]), .btn_tick(btn_up_tick));
  button_debouncer #(.WAIT_CYCLES(SW_WAIT_CYCLES)) db_step (.clk(CLOCK_50), .rst_n(rst50_n), .btn_in(KEY[3]), .btn_tick(btn_step_tick));

  always_ff @(posedge CLOCK_50 or negedge rst50_n) begin
    if (!rst50_n) mode_sr <= '0;
    else mode_sr <= {mode_sr[0], SW[4]};
  end
  assign mode_amp = ~mode_sr[1];

  always_comb begin
    case (step_idx)
      2'd0:    step_freq = 16'd1;
      2'd1:    step_freq = 16'd10;
      2'd2:    step_freq = 16'd100;
      default: step_freq = 16'd1000;
    endcase
  end

  always_ff @(posedge CLOCK_50) begin
    if (!rst50_n) begin
      freq_val <= DEF_FREQ;
      amp_ctrl <= 2'b11;
      step_idx <= 2'd0;
    end else if (!eq_controls) begin
      if (btn_step_tick) begin
        step_idx <= step_idx + 2'd1;
      end
      if (btn_up_tick && !btn_down_tick) begin
        if (!mode_amp) begin

          if (freq_val <= MAX_FREQ - step_freq) begin
            freq_val <= freq_val + step_freq;
          end else begin
            freq_val <= MAX_FREQ;
          end
        end else begin
          if (amp_ctrl != 2'b11) begin
            amp_ctrl <= amp_ctrl + 2'b01;
          end
        end
      end else if (btn_down_tick && !btn_up_tick) begin
        if (!mode_amp) begin

          if (freq_val >= MIN_FREQ + step_freq) begin
            freq_val <= freq_val - step_freq;
          end else begin
            freq_val <= MIN_FREQ;
          end
        end else begin
          if (amp_ctrl != 2'b00) begin
            amp_ctrl <= amp_ctrl - 2'b01;
          end
        end
      end
    end
  end

  assign q0 =  freq_val % 16'd10;
  assign q1 = (freq_val / 16'd10)    % 16'd10;
  assign q2 = (freq_val / 16'd100)   % 16'd10;
  assign q3 = (freq_val / 16'd1000)  % 16'd10;
  assign q4 = (freq_val / 16'd10000) % 16'd10;
  assign {d0, d1, d2, d3, d4} = {q0[3:0], q1[3:0], q2[3:0], q3[3:0], q4[3:0]};
  assign d5 = mode_amp ? {2'b00, amp_ctrl} + 4'd1 : {2'b00, step_idx};
  hex_decoder #(.COMMON_ANODE(1'b1)) h0 (.bin(d0), .hex(HEX0));
  hex_decoder #(.COMMON_ANODE(1'b1)) h1 (.bin(d1), .hex(HEX1));
  hex_decoder #(.COMMON_ANODE(1'b1)) h2 (.bin(d2), .hex(HEX2));
  hex_decoder #(.COMMON_ANODE(1'b1)) h3 (.bin(d3), .hex(HEX3));
  hex_decoder #(.COMMON_ANODE(1'b1)) h4 (.bin(d4), .hex(HEX4));
  hex_decoder #(.COMMON_ANODE(1'b1)) h5 (.bin(d5), .hex(HEX5));

  always_ff @(posedge CLOCK_50 or negedge rst50_n) begin
    if (!rst50_n) begin
      sw_meta <= SW_DEFAULT;
      sw_sync <= SW_DEFAULT;
    end else begin
      sw_meta <= SW;
      sw_sync <= sw_meta;
    end
  end
  always_ff @(posedge CLOCK_50 or negedge rst50_n) begin
    if (!rst50_n) begin
      sw_candidate <= SW_DEFAULT;
      sw_stable    <= SW_DEFAULT;
      sw_count     <= '0;
    end else if (sw_sync != sw_candidate) begin
      sw_candidate <= sw_sync;
      sw_count     <= '0;
    end else if (sw_count == SW_WAIT_CYCLES-1) begin
      sw_stable    <= sw_candidate;
    end else begin
      sw_count     <= sw_count + 1'b1;
    end
  end

  always_ff @(posedge CLOCK_50 or negedge rst12_src_n) begin
    if (!rst12_src_n) begin
      cfg50_reset_sr <= '0;
    end else begin
      cfg50_reset_sr <= {cfg50_reset_sr[0], 1'b1};
    end
  end
  assign cfg50_n = cfg50_reset_sr[1];
  // In EQ mode an enabled switch applies +6 dB by default. KEY1/KEY2
  // remember cut/boost independently for each selected switch across bypass.
  assign eq_controls = LAB3_EQ_EN && sw_stable[9];
  always_ff @(posedge CLOCK_50 or negedge rst50_n) begin
    if (!rst50_n)
      cut_mask <= '0;
    else if (eq_controls) begin
      if (btn_step_tick)
        cut_mask <= '0;
      else if (btn_down_tick && !btn_up_tick)
        cut_mask <= cut_mask | sw_stable[4:0];
      else if (btn_up_tick && !btn_down_tick)
        cut_mask <= cut_mask & ~sw_stable[4:0];
    end
  end
  assign par_src = {freq_val, amp_ctrl, cut_mask, sw_stable};
  always_ff @(posedge CLOCK_50 or negedge cfg50_n) begin
    if (!cfg50_n) begin
      ack_sync <= '0;
    end else begin
      ack_sync <= {ack_sync[0], cfg_ack};
    end
  end
  always_ff @(posedge CLOCK_50 or negedge cfg50_n) begin
    if (!cfg50_n) begin
      cfg_hold <= CFG_DEFAULT;
      cfg_req <= 1'b0;
      cfg_sent <= 1'b0;
    end else if (rst50_n && (cfg_req == ack_sync[1]) &&
                (!cfg_sent || par_src != cfg_hold)) begin
      cfg_hold <= par_src;
      cfg_req <= ~cfg_req;
      cfg_sent <= 1'b1;
    end
  end
  always_ff @(posedge clk_12M or negedge rst12_n) begin
    if (!rst12_n) begin
      req_sync <= '0;
    end else begin
      req_sync <= {req_sync[0], cfg_req};
    end
  end

  always_ff @(posedge clk_12M or negedge rst12_n) begin
    if (!rst12_n) begin
      cfg_ack <= 1'b0;
      par_12 <= CFG_DEFAULT;
    end else if (req_sync[1] != cfg_ack) begin
      par_12 <= cfg_hold;
      cfg_ack <= req_sync[1];
    end
  end
  assign {freq_12, amp_12, cut_12, switches_12} = par_12;
  assign filter_enable_12 = switches_12[9];
  assign noise_12 = switches_12[8];
  assign wsel_12 = switches_12[7:5];
  assign filter_mode_12 = switches_12[3:2];
  assign duty_12 = switches_12[1:0];

  logic [31:0] tuning_word;
  always_ff @(posedge clk_12M or negedge rst12_n) begin
    if (!rst12_n) begin
      tuning_word <= '0;
    end else begin
      tuning_word <= freq_12 * TW_1HZ;
    end
  end

  always_ff @(posedge clk_12M or negedge rst12_n) begin
    if (!rst12_n) begin
      cfg_wait  <= '0;
      start_cfg <= 1'b0;
    end else if (!cfg_wait[16]) begin
      cfg_wait  <= cfg_wait + 17'd1;
    end else begin
      start_cfg <= 1'b1;
    end
  end
  codec_setup #(
    .I2C_DIV(16)
  ) i2c_config (
    .clk       (clk_12M),
    .rst_n     (rst12_n),
    .start_cfg (start_cfg),

    .cfg_done  (LEDR[0]),
    .cfg_error (LEDR[1]),
    .cfg_busy  (LEDR[2]),
    .i2c_sda   (FPGA_I2C_SDAT),
    .i2c_scl   (FPGA_I2C_SCLK)
  );

  generator_wave #(
    .PHASE_WIDTH (PHASE_WIDTH),
    .DATA_WIDTH  (DATA_WIDTH)
  ) dds_core (
    .i_clk         (clk_12M),
    .i_rst_n       (rst12_n),
    .i_noise_en    (noise_12),
    .i_tuning_word (tuning_word),
    .i_amp_ctrl    (amp_12),
    .i_duty_ctrl   (LAB3_EQ_EN ? 2'b01 : duty_12),
    .i_wave_sel    (wsel_12),
    .o_wave_out    (dds_wave_out)
  );

  logic signed [23:0] line_sample, line_noisy;
  logic        [23:0] line_noise_raw;
  logic signed [23:0] line_noise;
  logic signed [24:0] line_sum;
  logic               use_line;
  assign AUD_ADCLRCK = AUD_DACLRCK;
  i2s_rx_24bit i2s_receiver (
    .clk          (clk_12M),
    .rst_n        (rst12_n),
    .bclk         (AUD_BCLK),
    .lrclk        (AUD_DACLRCK),
    .adcdat       (AUD_ADCDAT),
    .sample       (line_sample),
    .sample_valid ()
  );

  lfsr_noise_gen #(
    .SEED(32'h1F2E_3D4C),
    .OUT_WIDTH(24)
  ) line_noise_gen (
    .i_clk       (clk_12M),
    .i_rst_n     (rst12_n),
    .i_en        (noise_12 && use_line),
    .o_noise_out (line_noise_raw)
  );
  always_comb begin
    case (amp_12)
      2'b00:   line_noise = $signed(line_noise_raw) >>> 4;
      2'b01:   line_noise = $signed(line_noise_raw) >>> 3;
      2'b10:   line_noise = ($signed(line_noise_raw) >>> 3) + ($signed(line_noise_raw) >>> 4);
      default: line_noise = $signed(line_noise_raw) >>> 2;
    endcase
    line_sum = {line_sample[23], line_sample} + {line_noise[23], line_noise};
    if (!noise_12)                        line_noisy = line_sample;
    else if (line_sum >  25'sd8388607)    line_noisy = 24'sh7FFFFF;
    else if (line_sum < -25'sd8388608)    line_noisy = 24'sh800000;
    else                                  line_noisy = line_sum[23:0];
  end
  assign use_line = (wsel_12 == 3'b111);

  always_ff @(posedge clk_12M or negedge rst12_n) begin
    if (!rst12_n) dds_sample <= '0;
    else          dds_sample <= use_line ? line_noisy : dds_wave_out;
  end
  filter_bank audio_filters (
    .clk(clk_12M), .rst_n(rst12_n), .sample_tick(frame_start),
    .mode(filter_mode_12), .x(dds_sample), .y(filtered_sample)
  );
  generate
  if (LAB3_EQ_EN) begin : gen_lab3_eq
    logic [4:0] gain_by_switch [0:4];
    for (genvar idx = 0; idx < 5; idx++) begin : gen_gain
      assign gain_by_switch[idx] = !switches_12[idx] ? 5'd12 :
                                   (cut_12[idx] ? 5'd6 : 5'd18);
    end
    logic eq_ready;
    logic eq_valid;
    logic [23:0] eq_sample;

    // All switches here arrive through the existing coherent configuration handshake.
    // Run the EQ during bypass too, so turning SW[9] on uses a populated delay line.
    // Accept at frame_start (E0), publish at E254, and let TX latch at the next
    // frame_start (E256). eq_sample holds between results, including the first frame.
    m_lab3_eq audio_equalizer (
      .i_clk_core    (clk_12M),
      .i_rst_n_core  (rst12_n),
      .i_valid       (frame_start),
      .i_sample      (dds_sample),
      .o_ready       (eq_ready),
      .i_gain_bass     (gain_by_switch[3]),
      .i_gain_low_mid  (gain_by_switch[0]),
      .i_gain_mid      (gain_by_switch[2]),
      .i_gain_high_mid (gain_by_switch[4]),
      .i_gain_treble   (gain_by_switch[1]),
      .o_valid       (eq_valid),
      .o_sample      (eq_sample),
      .o_bass        (),
      .o_low_mid     (),
      .o_mid         (),
      .o_high_mid    (),
      .o_treble      ()
    );
    assign dac_sample = filter_enable_12 ? eq_sample : dds_sample;
  end else begin : gen_lab2_dac
    assign dac_sample = filter_enable_12 ? filtered_sample : dds_sample;
  end
  endgenerate

  i2s_tx_24bit i2s_transmitter (
    .clk         (clk_12M),
    .rst_n       (rst12_n),
    .wave_in     (dac_sample),
    .bclk        (AUD_BCLK),
    .lrclk       (AUD_DACLRCK),
    .sdata       (AUD_DACDAT),
    .frame_start (frame_start)
  );
endmodule
