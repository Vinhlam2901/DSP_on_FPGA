module generator_wave #(
  parameter int PHASE_WIDTH = 10,
  parameter int DATA_WIDTH = 24
)(
  input  logic                         i_clk,
  input  logic                         i_rst_n,
  input  logic                         i_noise_en,
  input  logic [31:0]                  i_tuning_word,
  input  logic [1:0]                   i_amp_ctrl,
  input  logic [2:0]                   i_wave_sel,
  input logic [1:0]                    i_duty_ctrl,
  output logic signed [DATA_WIDTH-1:0] o_wave_out
);

  localparam int NUM_SAMPLES = 1 << PHASE_WIDTH;
  localparam int NOISE_SHIFT = 2;
  localparam real PI = 3.141592653589793;

  localparam signed [DATA_WIDTH-1:0] MAX_POS = (1 << (DATA_WIDTH - 1)) - 1;

  localparam signed [DATA_WIDTH-1:0] MAX_NEG = ~(MAX_POS);
  logic                         ovf;
  logic        [31:0]           phase_acc;
  logic        [31:0]           phase_acc_prev;
  logic [DATA_WIDTH-1:0] tri_unsigned;
  logic signed [DATA_WIDTH-1:0] sine_lut [NUM_SAMPLES];
  logic signed [DATA_WIDTH-1:0] ecg_lut [NUM_SAMPLES];
  logic signed [DATA_WIDTH-1:0] raw_sine;
  logic signed [DATA_WIDTH-1:0] raw_triangle;
  logic signed [DATA_WIDTH-1:0] raw_sawtooth;
  logic signed [DATA_WIDTH-1:0] raw_ecg;
  logic signed [DATA_WIDTH-1:0] raw_square;
  logic signed [DATA_WIDTH-1:0] selected_wave;
  logic signed [DATA_WIDTH-1:0] wave_amp_controlled;
  logic        [DATA_WIDTH-1:0] noise_out;
  logic signed [DATA_WIDTH-1:0] noise_signed;
  logic signed [DATA_WIDTH-1:0] noise_scaled;
  logic signed [DATA_WIDTH-1:0] final_out;

	function automatic logic signed [DATA_WIDTH-1:0] amp_scale(
	  input logic signed [DATA_WIDTH-1:0] x,
	  input logic        [1:0]            sel
	);
	  case (sel)
		 2'b00: amp_scale = x >>> 2;
		 2'b01: amp_scale = x >>> 1;
		 2'b10: amp_scale = (x >>> 1) + (x >>> 2);
		 2'b11: amp_scale = x;
	  endcase
	endfunction

  initial begin
	 $readmemh("../00_src/sine_real_1024_24bit.mem", sine_lut);
	 $readmemh("../00_src/ecg_real_1024_24bit.mem", ecg_lut);
  end

  assign raw_sine     = sine_lut[phase_acc[31 -: PHASE_WIDTH]];
  assign raw_ecg      = ecg_lut[phase_acc[31 -: PHASE_WIDTH]];
 always_comb begin
    case (i_duty_ctrl)
        2'b00: raw_square =
            (phase_acc[31:30] == 2'b00) ? MAX_POS : MAX_NEG;

        2'b01: raw_square =
            (phase_acc[31] == 1'b0) ? MAX_POS : MAX_NEG;

        2'b10: raw_square =
            (phase_acc[31:30] != 2'b11) ? MAX_POS : MAX_NEG;

        2'b11: raw_square =
            (phase_acc < 32'hFD70_A3D7) ? MAX_POS : MAX_NEG;

        default: raw_square =
            (phase_acc[31] == 1'b0) ? MAX_POS : MAX_NEG;
    endcase
end

assign raw_sawtooth = $signed(phase_acc[31 -: DATA_WIDTH] ^ {1'b1, {(DATA_WIDTH-1){1'b0}}});

localparam logic [31:0] TRI_PEAK_25  = 32'h4000_0000;
localparam logic [31:0] TRI_PEAK_50  = 32'h8000_0000;
localparam logic [31:0] TRI_PEAK_75  = 32'hC000_0000;
localparam logic [31:0] TRI_PEAK_100 = 32'hFFFF_FF00;
localparam logic [24:0] INV_3X2_30   = 25'd22369621;

logic [31:0] tri_peak_phase;
logic        tri_rising;
logic [31:0] tri_delta;
logic [56:0] tri_mul;
logic [DATA_WIDTH-1:0] tri_ramp;

always_comb begin
    case (i_duty_ctrl)
        2'b00:   tri_peak_phase = TRI_PEAK_25;
        2'b01:   tri_peak_phase = TRI_PEAK_50;
        2'b10:   tri_peak_phase = TRI_PEAK_75;
        default: tri_peak_phase = TRI_PEAK_100;
    endcase

    tri_rising = (phase_acc < tri_peak_phase);
    tri_delta  = tri_rising ? phase_acc : (phase_acc - tri_peak_phase);
    tri_mul    = tri_delta * INV_3X2_30;

    case ({i_duty_ctrl, tri_rising})
        3'b00_1: tri_ramp = tri_delta[29:6];
        3'b00_0: tri_ramp = tri_mul[55:32];
        3'b01_1: tri_ramp = tri_delta[30:7];
        3'b01_0: tri_ramp = tri_delta[30:7];
        3'b10_1: tri_ramp = tri_mul[55:32];
        3'b10_0: tri_ramp = tri_delta[29:6];
        3'b11_1: tri_ramp = tri_delta[31:8];
        default: tri_ramp = {tri_delta[7:0], 16'h0000};
    endcase

    tri_unsigned = tri_rising ? tri_ramp : ({DATA_WIDTH{1'b1}} - tri_ramp);

    raw_triangle = $signed(tri_unsigned ^ {1'b1, {(DATA_WIDTH-1){1'b0}}});
end

  cla_adder_24bit noise_adder (
    .a_i      (wave_amp_controlled[23:0]),
    .b_i      (noise_scaled),
    .cin_i    (1'b0),
    .cout_o   (),
    .result_o(final_out)
  );
  cla_adder_32bit phase_accum (
    .a_i      (phase_acc),
    .b_i      (i_tuning_word),
    .cin_i    (1'b0),
    .cout_o   (),
    .result_o(phase_acc_prev)
  );
 lfsr_noise_gen #(.OUT_WIDTH(DATA_WIDTH)) noise_gen (
    .i_clk       (i_clk),
    .i_rst_n     (i_rst_n),
    .i_en        (i_noise_en),
    .o_noise_out (noise_out)
  );

  assign noise_signed = $signed(noise_out);

  assign ovf = (wave_amp_controlled[23] == noise_scaled[23]) && (final_out[23] != wave_amp_controlled[23]);
  assign o_wave_out = !i_noise_en ? wave_amp_controlled :
                      ovf ? (wave_amp_controlled[23] ? MAX_NEG : MAX_POS) : final_out;

    always_ff @(posedge i_clk or negedge i_rst_n) begin
      if (!i_rst_n) begin
        phase_acc <= '0;
      end else begin
        phase_acc <= phase_acc_prev;
      end
    end

  always_comb begin
    case (i_wave_sel)
	     3'b000:  selected_wave = raw_sine;
        3'b001:  selected_wave = raw_square;
        3'b010:  selected_wave = raw_triangle;
        3'b011:  selected_wave = raw_sawtooth;
        3'b100:  selected_wave = raw_ecg;
        default: selected_wave = raw_sine;
    endcase
  end

	assign wave_amp_controlled = amp_scale(selected_wave, i_amp_ctrl);
	assign noise_scaled        = amp_scale(noise_signed, i_amp_ctrl) >>> NOISE_SHIFT;

endmodule
